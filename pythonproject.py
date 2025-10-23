# main.py
import os
import base64
import io
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import requests
import json
import datetime

# --- Configuration ---
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
assert OPENAI_API_KEY, "Set OPENAI_API_KEY in environment"

HEADERS = {
    "Authorization": f"Bearer {OPENAI_API_KEY}",
    "Content-Type": "application/json"
}
# --- Helper functions ---
def call_openai_chat_extract(dream_text):
    prompt = (
        "Extract the main visual elements, mood, and color palette from the user's dream.\n"
        "Return a JSON object with keys: elements (list of short phrases), mood (one word), colors (comma-separated).\n\n"
        f"Dream: \"{dream_text}\"\n\nJSON:"
    )
    data = {
        "model": "gpt-4o-mini",   # choose available model in your account
        "messages": [{"role":"user","content":prompt}],
        "max_tokens": 200
    }
    r = requests.post("https://api.openai.com/v1/chat/completions", headers=HEADERS, json=data)
    r.raise_for_status()
    resp = r.json()
    text = resp["choices"][0]["message"]["content"].strip()
    # try parse JSON from text
    try:
        j = json.loads(text)
    except Exception:
      # fallback: attempt to find JSON substring
        import re
        m = re.search(r"\{.*\}", text, flags=re.S)
        j = json.loads(m.group(0)) if m else {"elements":[dream_text], "mood":"neutral","colors":"muted"}
    return j

def call_openai_image(prompt_text, size="1024x1024"):
    data = {
        "prompt": prompt_text,
        "size": size,
        "n": 1
    }
   # Using OpenAI Images API (example). Endpoint & response structure may vary by provider.
    r = requests.post("https://api.openai.com/v1/images/generations", headers=HEADERS, json=data)
    r.raise_for_status()
    resp = r.json()
    # The API often returns a base64 or URL. Try both:
    if resp["data"] and "b64_json" in resp["data"][0]:
        b64 = resp["data"][0]["b64_json"]
        img_bytes = base64.b64decode(b64)
        return img_bytes
    elif resp["data"] and "url" in resp["data"][0]:
        url = resp["data"][0]["url"]
        return requests.get(url).content
    else:
        raise RuntimeError("Unexpected image response: " + str(resp))

def call_openai_caption(summary_text):
    prompt = f"Write a short poetic caption (1-2 sentences) for an image: {summary_text}"
    data = {
        "model": "gpt-4o-mini",
        "messages":[{"role":"user","content":prompt}],
        "max_tokens": 60
    }
    r = requests.post("https://api.openai.com/v1/chat/completions", headers=HEADERS, json=data)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()

def save_image(bytes_data):
    os.makedirs("images", exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"images/dream_{ts}.png"
    with open(filename, "wb") as f:
        f.write(bytes_data)
    return filename
# --- Tkinter UI ---
class DreamCatcherApp:
    def _init_(self, root):
        self.root = root
        root.title("DreamCatcher")
        root.geometry("900x700")

        frm = ttk.Frame(root, padding=12)
        frm.pack(fill=tk.BOTH, expand=True)

        self.text = tk.Text(frm, height=6)
        self.text.pack(fill=tk.X, pady=6)

        btn_frame = ttk.Frame(frm)
        btn_frame.pack(fill=tk.X)
        gen_btn = ttk.Button(btn_frame, text="Generate Dream Image", command=self.generate)
        gen_btn.pack(side=tk.LEFT)
        save_btn = ttk.Button(btn_frame, text="Save Dream to Diary", command=self.save_diary)
        save_btn.pack(side=tk.LEFT, padx=8)

        self.canvas = tk.Canvas(frm, width=700, height=450, bg="black")
        self.canvas.pack(pady=10)

        self.caption_label = ttk.Label(frm, text="", wraplength=700, font=("Helvetica", 12, "italic"))
        self.caption_label.pack(pady=6)

        self.current_image_path = None

    def generate(self):
        dream_text = self.text.get("1.0", tk.END).strip()
        if not dream_text:
            messagebox.showinfo("Write a dream!", "Please type your dream first.")
            return
        try:
         # 1) Extract elements
            meta = call_openai_chat_extract(dream_text)
            elements = meta.get("elements", [])
            mood = meta.get("mood", "dreamy")
            colors = meta.get("colors", "soft pastel")

            # 2) Build image prompt
            prompt_parts = []
            if elements:
                prompt_parts.append(", ".join(elements))
            prompt_parts.append(mood)
            prompt_parts.append(f"color palette: {colors}")
            prompt = " | ".join(prompt_parts) + " -- high detail, cinematic, 4k, artful lighting"

            # 3) Request image
            img_bytes = call_openai_image(prompt)

            # 4) Save & display
            path = save_image(img_bytes)
            self.current_image_path = path
            pil = Image.open(io.BytesIO(img_bytes))
            pil.thumbnail((700,450))
            self.tkimg = ImageTk.PhotoImage(pil)
            self.canvas.delete("all")
            self.canvas.create_image(350,225, image=self.tkimg)
     # 5) Caption
            caption = call_openai_caption(", ".join(elements) + " — mood: " + mood)
            self.caption_label.config(text=caption)

        except Exception as e:
            messagebox.showerror("Error", str(e))

    def save_diary(self):
        dream_text = self.text.get("1.0", tk.END).strip()
        if not dream_text:
            messagebox.showinfo("No dream", "Write a dream to save.")
            return
        # Simple json log (could be sqlite)
        os.makedirs("diary", exist_ok=True)
        ts = datetime.datetime.now().isoformat()
        entry = {
            "timestamp": ts,
            "dream": dream_text,
            "image": self.current_image_path,
            "caption": self.caption_label.cget("text")
        }
        fname = f"diary/dream_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(fname, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False, indent=2)
        messagebox.showinfo("Saved", f"Saved to {fname}")

if _name_ == "_main_":
    root = tk.Tk()
    app = DreamCatcherApp(root)
    root.mainloop()