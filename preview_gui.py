"""Tk launcher for LibreOffice translation previews."""

import configparser
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import preview


CONFIG = Path(__file__).resolve().with_name("preview.ini")


def load_config(path):
    """Create local defaults on first launch without replacing existing preferences."""
    config = configparser.ConfigParser(interpolation=None)
    config["preview"] = {"po_dir": str(preview.REVIEW_DIR), "language": "kk", "include_fuzzy": "True"}
    try:
        with path.open("x", encoding="utf-8") as stream:
            config.write(stream)
    except FileExistsError:
        with path.open(encoding="utf-8-sig") as stream:
            config.read_file(stream)
    return config["preview"]


class PreviewWindow:
    def __init__(self, root):
        self.root = root
        self.events = Queue()
        self.running = False
        root.title("LibreOffice translation preview")
        root.minsize(600, 380)
        root.protocol("WM_DELETE_WINDOW", self.close)
        warning = ""
        try:
            settings = load_config(CONFIG)
            fuzzy = settings.getboolean("include_fuzzy")
            folder = settings["po_dir"]
            language = settings["language"]
        except (OSError, configparser.Error, ValueError) as error:
            folder = str(preview.REVIEW_DIR)
            language = "kk"
            fuzzy = True
            warning = f"Could not load preview.ini: {error}"
        self.folder = tk.StringVar(value=folder)
        self.language = tk.StringVar(value=language)
        self.fuzzy = tk.BooleanVar(value=fuzzy)

        panel = ttk.Frame(root, padding=18)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(4, weight=1)
        ttk.Label(panel, text="PO translation folder").grid(row=0, column=0, sticky="w")
        path = ttk.Entry(panel, textvariable=self.folder, width=65)
        path.grid(row=1, column=0, sticky="ew", pady=5)
        browse = ttk.Button(panel, text="Browse…", command=self.browse)
        browse.grid(row=1, column=1, padx=(8, 0))
        options = ttk.Frame(panel)
        options.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 18))
        ttk.Label(options, text="Language").pack(side="left")
        lang = ttk.Entry(options, textvariable=self.language, width=10)
        lang.pack(side="left", padx=(8, 20))
        fuzzy_box = ttk.Checkbutton(options, text="Include fuzzy translations", variable=self.fuzzy)
        fuzzy_box.pack(side="left")
        start = ttk.Button(options, text="Start preview", command=self.start)
        start.pack(side="right")
        save = ttk.Button(options, text="Save settings", command=self.save_settings)
        save.pack(side="right", padx=8)
        self.controls = (path, browse, lang, fuzzy_box, save, start)
        self.status = ttk.Label(panel, text="Activity")
        self.status.grid(row=3, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.output = ScrolledText(panel, wrap="word", width=72, height=12, state="disabled",
                                   font="TkDefaultFont", padx=10, pady=8)
        self.output.grid(row=4, column=0, columnspan=2, sticky="nsew")
        self.log(warning or "Choose the language folder containing officecfg, sc, sw and the other modules.")

    def browse(self):
        folder = filedialog.askdirectory(parent=self.root, title="Select the PO translation tree",
                                         initialdir=self.folder.get(), mustexist=True)
        if folder:
            self.folder.set(folder)

    def log(self, message):
        self.output.configure(state="normal")
        self.output.insert("end", message + "\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def save_settings(self):
        folder = self.folder.get().strip()
        language = self.language.get().strip()
        fuzzy = self.fuzzy.get()
        if not folder or not Path(folder).is_dir() or not language:
            self.log("Select an existing PO folder and enter a language code.")
            return
        config = configparser.ConfigParser(interpolation=None)
        config["preview"] = {"po_dir": str(Path(folder).absolute()), "language": language,
                             "include_fuzzy": str(fuzzy)}
        try:
            with CONFIG.open("w", encoding="utf-8") as stream:
                config.write(stream)
        except OSError as error:
            self.log(f"Could not save preferences: {error}")
        else:
            self.log("Settings saved to preview.ini.")
        return Path(folder), language, fuzzy

    def start(self):
        if self.running:
            return
        settings = self.save_settings()
        if settings is None:
            return
        self.running = True
        for control in self.controls:
            control.state(["disabled"])
        self.status.configure(text="Preview in progress")
        Thread(target=self.run, args=settings).start()
        self.root.after(100, self.poll)

    def run(self, folder, language, fuzzy):
        # Tk widgets are accessed only by the main thread.
        try:
            preview.run_preview(folder, language, fuzzy, log=self.events.put)
        except Exception as error:
            self.events.put(("Preview failed", str(error)))
        else:
            self.events.put(("Preview finished", "Ready to preview further changes."))

    def poll(self):
        while True:
            try:
                event = self.events.get_nowait()
            except Empty:
                self.root.after(100, self.poll)
                return
            if isinstance(event, tuple):
                status, message = event
                self.status.configure(text=status)
                self.log(message)
                self.running = False
                for control in self.controls:
                    control.state(["!disabled"])
                return
            self.log(event)

    def close(self):
        if self.running:
            messagebox.showinfo("Preview in progress", "Close the LibreOffice preview windows first.",
                                parent=self.root)
        else:
            self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    PreviewWindow(window)
    window.mainloop()
