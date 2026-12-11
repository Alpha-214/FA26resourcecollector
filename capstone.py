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
import json

ENV_FILE = Path.home() / ".resource_manager.env"
load_dotenv(ENV_FILE)

LIST = Path(__file__).with_name("resource_list.json")
def format_row(item):
    vendor = f"{item['Vendor']}, " if item.get("Vendor") else ""
    return f"{item['Name']} - {vendor}{item['Location']} - {item['Quantity']}"

prompt_temp = textwrap.dedent("""\
            Where can users find the resource: {resource}. in the video game: {game}.
            

            - Use the latest version of the game unless the title specifies one.
            - Prefer gathering/drop locations first, then NPC vendors.
            - Exclude player-sourced methods.
            - List up to 6 results.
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
    resources: list[Resource] = Field(description="All locations where the requested item can be found, max of 6")   

class Application:

    def refresh_results(self):
        self.resultsList.delete(0, "end")
        for item in self.current_results:
            self.resultsList.insert("end", format_row(item))
    def refresh_saved_items(self):
        self.groceryListList.delete(0, "end")
        for item in self.saved_items:
            self.groceryListList.insert("end", format_row(item))

    def save_list(self):
        try:
            LIST.write_text(json.dumps(self.saved_items), encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Save Failed", str(e))
    def load_list(self):
        if not LIST.exists():
            return []
        try:
            data = json.loads(LIST.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("Loading Problem", "Couldn't read saved list. Starting new list")
            return []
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
        self.root.destroy()
        return None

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
        self.resultsList.place(x=28, y=252, width=294, height=98)

        self.searchResults = tk.Label(root, text="Search Results", bg="#b5b5b5")
        self.searchResults.place(x=77, y=196, width=182, height=28)

        self.groceryListList = tk.Listbox(root)
        self.groceryListList.place(x=336, y=56, width=308, height=336)

        self.addToList = tk.Button(root, text="Add to List", command=self.on_addToList)
        self.addToList.place(x=182, y=364, width=126, height=28)

        self.removeFromList = tk.Button(root, text="Remove From List", command=self.on_removeFromList)
        self.removeFromList.place(x=42, y=364, width=126, height=28)

        self.status = tk.Label(root, text="", bg="#b5b5b5")
        self.status.place(x=28, y=236, width=294, height=16)

        self.current_results = []
        self.saved_items = self.load_list()

        self.root.after(100, self.startup)
        self.refresh_saved_items()
        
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
            model="gemini-3.5-flash-lite",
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
            self.refresh_results()
            return

        if results.exact_match:
            self.status.config(text="")
        else:
            self.status.config(text=f'Results for "{results.matched_item}".(You searched"{resource}".)')
        
        self.current_results = [r.model_dump() | {"Game": game} for r in results.resources]
        self.refresh_results()

    def on_addToList(self):
        sel = self.resultsList.curselection()
        if not sel:
            messagebox.showinfo("Nothing selected","Please select a result to save it")
            return
        item = self.current_results[sel[0]]
        self.saved_items.append(item)
        self.save_list()
        self.refresh_saved_items()
    def on_removeFromList(self): 
        sel = self.groceryListList.curselection()
        if not sel:
            messagebox.showinfo("Nothing selected","Please select an entry to remove it")
            return

        del self.saved_items[sel[0]]
        self.save_list()
        self.refresh_saved_items()
        pass

if __name__ == "__main__":
    root = tk.Tk()
    app = Application(root)
    root.mainloop()
