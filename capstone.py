# I think your project idea is sufficient, but can definitely be amplified to a much more "final project"-worthy concept. You could offer two different functionalities:

# A real-world shopping list that uses storefront APIs to find the cheapest version of an item across a subset of stores (maybe 3 to start?). You'd probably need to use the fuzzywuzzy library (yes, seriously) to do fuzzy text-matching -- i.e., text-matching with a threshold of 'closeness'. This is how modern search engines take something like "whole bread" as the search query and return "whole-wheat bread", "whole-grain bread", etc. as the closest/most relevant results. Once you have a list of the cheapest match from each store, you can allow the user to either select which store's item they want or let the app auto-decide which store -- I'd give options for both. Use SQLite to store their shopping list so it can be recovered when the program is closed/opened, you could also use an additional table to cache the resulting items in case they want to change one, but this might be a bit extra work.

# Once you have that system working, you could add a video game resource list that does the same kind of thing, but I'd honestly suggest using the Google Gemini API (they have a free API key option). This would let you make it so users can define a game without needing to hardcode it in, and you wouldn't have to do fuzzy matching yourself. You can write a preprompt akin to:
# 'For the video game {ABC}, find locations where users can find the item "{XYZ}" (or the closest-named item) in the latest version of the game unless the version is specified by the game title. Return a JSON (or CSV if you prefer)-formatted string with the item name, location, acquisition difficulty, and quantity (as either a number if possible or a quantifier e.g., "most", "many", "few", "none", etc.) with no additional commentary before or after the string.'
# Parse this string, give the user the list of locations and number/quantifier, let them pick, and save it into their list. This would be incredibly useful for souls-like games, MMOs, PoE, etc. and you honestly could probably get a lot of traction publishing this app (separated from the grocery list) on various subreddits, just make sure you store your API key in a .env file or GitHub Secret and make users enter their own key on first launch. Let me know if you need any assistance with this
# model="gemini-3.5-flash-lite"
import tkinter as tk
from tkinter import simpledialog, messagebox
import os
from google import genai
from google.genai import errors
from pydantic import BaseModel, Field, ValidationError
import textwrap
from typing import Literal
from dotenv import load_dotenv, set_key
from pathlib import Path

ENV_FILE = Path.home() / ".resource_manager.env"
load_dotenv(ENV_FILE)

prompt_temp = textwrap.dedent("""\
            Where can users find the resource: {resource}. in the video game: {game}.
            

            - Use the latest version of the game unless the title specifies one.
            - Prefer gathering/drop locations first, then NPC vendors.
            - Exclude player-sourced methods (auction houses, guilds, trading).
            - List up to 5 results.
            - If you are not sure where it is found, return an empty list.       
            - If the requested name is not an exact in-game item, match it to the
                closest real item in that game, but only if the names are clearly close.
                Otherwise set matched_item to null and return an empty list.
            """)

class Resource(BaseModel):
    Name: str = Field(description="Exact in-game name of the item, using the corrected name if the request was misspelled.")
    Vendor: str | None = Field(description="Name of NPC seller. Null if the item is gathered or dropped")
    Location: str = Field(description="One specific zone or city. Never should be 'major cities'")
    Quantity: Literal["Abundant", "Moderate", "Scarce", "Infinite", "Finite"] = Field(description="Abundant, Moderate, and Scarce for gatherables. Infinite/Finite for bought items.")

class Batch(BaseModel):
    matched_item: str | None = Field(
        description="The exact in-game item name the request best matches. Null if no real item is a reasonable match."
    )
    exact_match: bool = Field(
        description="True if the requested name was already an exact in-game item name."
    )
    resources: list[Resource] = Field(description="All locations where the requested item can be found, max of 10")   

class Application:

    def startup(self):
        if self.client is not None:
            return self.client
        
        for attempt in range(3):
            key = None
            if attempt == 0:
                key = os.environ.get("GEMINI_API_KEY")
                
            key = key or simpledialog.askstring("Your API Key", "Please enter your Gemini API Key:", show="*", parent=self.root)

            if not key: break
            client = self.keyAuth(key)
            if client:
                self.client = client
                ENV_FILE.touch(exist_ok=True)
                set_key(str(ENV_FILE), "GEMINI_API_KEY", key)
                return client
            messagebox.showerror("Invalid API Key", "The provided key was rejected, Please Try Again.")

        messagebox.showerror("API Key Required", "You need a valid API key for this program.")
        root.destroy()
        return 0

    def keyAuth(self, key):
        try:
            attempt = genai.Client(api_key=key)
            next(iter(attempt.models.list()))
            return attempt
        except errors.APIError:
            return None
        except Exception as e:
            messagebox.showerror("Connection Problem", f"Couldn't reach Gemini:\n{e}")
            return None

    def __init__(self, root):
        self.root = root
        self.client=None
        root.title("Main")
        root.geometry("700x420")

        

        self.searchButton = tk.Button(root, text="Search", command=self.on_searchButton)
        self.searchButton.place(x=210, y=28, width=98, height=154)

        self.resourceEntry = tk.Entry(root)
        self.resourceEntry.place(x=28, y=71, width=168, height=28)

        self.vGameEntry = tk.Entry(root)
        self.vGameEntry.place(x=28, y=154, width=168, height=28)

        self.resourceLabel = tk.Label(root, text="Resource", bg="#bababa")
        self.resourceLabel.place(x=28, y=29, width=90, height=26)

        self.vGameLabel = tk.Label(root, text="Video Game", bg="#bababa")
        self.vGameLabel.place(x=28, y=114, width=90, height=26)

        self.resultsList = tk.Listbox(root)
        self.resultsList.insert("end", "Cinderbloom - Uldum - Abundant")
        self.resultsList.place(x=28, y=252, width=294, height=98)

        self.searchResults = tk.Label(root, text="Search Results", bg="#b5b5b5")
        self.searchResults.place(x=77, y=196, width=182, height=28)

        self.groceryListList = tk.Listbox(root)
        self.groceryListList.insert("end", "Cinderbloom - Uldum - Abundant")
        self.groceryListList.place(x=336, y=56, width=308, height=336)

        self.addToList = tk.Button(root, text="Add to List", command=self.on_addToList)
        self.addToList.place(x=182, y=364, width=126, height=28)

        self.removeFromList = tk.Button(root, text="Remove From List", command=self.on_removeFromList)
        self.removeFromList.place(x=42, y=364, width=126, height=28)

        self.status = tk.Label(root, text="", bg="#b5b5b5")
        self.status.place(x=28, y=236, width=294, height=16)

        self.root.after(100, self.startup)
        
    def on_searchButton(self):

        resource = self.resourceEntry.get().strip()
        game = self.vGameEntry.get().strip()

        if not resource or not game:
            messagebox.showwarning("Missing Info","Enter both a desired resource and the game.")
            return

        client = self.startup()
        if client is None:
            return

        prompt = prompt_temp.format(game=game, resource=resource)

        try:
            interaction = client.interactions.create(
            model="gemini-4-hydrogen",
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": Batch.model_json_schema()
            },
        )
            results = Batch.model_validate_json(interaction.output_text)
        except errors.APIError as e:
            messagebox.showerror("API Error", f"Gemini rejected the request:\n{e}")
            return
        except ValidationError:
            messagebox.showerror("Bad Response", "Gemini's response did not fit the expected format. Try Again")
            return
        except Exception as e:
            messagebox.showerror("Something went wrong",str(e))
            return

        if results.matched_item is None or not results.resources:
            self.status.config(text=f'No match found for "{resource}".')
            self.current_results = []
            self.refresh_results_box()
            return

        if results.exact_match:
            self.status.config(text="")
        else:
            self.status.config(text=f'Results for "{results.matched_item}".(You searched"{resource}".)')
        
        for r in results.resources:
            seller = f"{r.Vendor}, " if r.Vendor else ""
            print(f"{r.Name} - {seller}{r.Location} - {r.Quantity}")

        print(results.matched_item, results.exact_match)
        print(prompt)
    def on_addToList(self): pass
    def on_removeFromList(self): pass

if __name__ == "__main__":
    root = tk.Tk()
    app = Application(root)
    root.mainloop()
