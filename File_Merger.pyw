#!/usr/bin/env python3
"""
File Merger - a modern window tool to merge many text/CSV files into one.

- Works with .txt, .csv, or any files you pick.
- Merges in the background so the window never freezes, even with big
  and/or many files.
- Shows a live progress percentage.
- CSV mode: keep the first file's header row and stack the rest.

Just run this file (double-click, or `python File_Merger.pyw`).
No extra libraries needed - uses only Python's built-in tkinter/ttk.

Author:  NH. Unknown (https://github.com/seonurul)
Version: 1.0.0
License: MIT - see the LICENSE file.
Copyright (c) 2026 NH. Unknown
"""

__author__ = "NH. Unknown"
__version__ = "1.0.0"
__license__ = "MIT"

import os
import sys
import threading
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, font as tkfont


APP_TITLE = "File Merger"
CHUNK = 256 * 1024          # 256 KB streaming blocks
PREVIEW_CHARS = 1500        # how much of each file to peek for the preview

# ---- modern palette (light) ----
BG = "#f4f5f7"
CARD = "#ffffff"
INK = "#1f2430"
MUTED = "#6b7280"
ACCENT = "#4f46e5"
ACCENT_HOVER = "#4338ca"
BORDER = "#e5e7eb"
FIELD = "#f9fafb"


class FileMerger(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("840x620")
        self.minsize(740, 560)
        self.configure(bg=BG)

        self.files = []
        self.last_dir = os.path.expanduser("~")

        # --- shared state between the worker thread and the UI poller ---
        self._lock = threading.Lock()
        self._bytes_done = 0
        self._bytes_total = 0
        self._done = False
        self._error = None
        self._out_path = None
        self._merging = False

        self._init_fonts()
        self._init_style()
        self._build_ui()
        self._refresh_status()

    # ---------------- look & feel ----------------
    def _init_fonts(self):
        family = "Segoe UI"
        try:
            available = set(tkfont.families())
            for cand in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Arial"):
                if cand in available:
                    family = cand
                    break
        except Exception:
            pass
        self.f_title = tkfont.Font(family=family, size=18, weight="bold")
        self.f_sub = tkfont.Font(family=family, size=10)
        self.f_label = tkfont.Font(family=family, size=10, weight="bold")
        self.f_body = tkfont.Font(family=family, size=10)
        self.f_btn = tkfont.Font(family=family, size=10)
        self.f_merge = tkfont.Font(family=family, size=12, weight="bold")
        self.f_mono = tkfont.Font(family="Consolas", size=9)

    def _init_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Head.TLabel", background=BG, foreground=INK, font=self.f_title)
        style.configure("Sub.TLabel", background=BG, foreground=MUTED, font=self.f_sub)
        style.configure("Section.TLabel", background=CARD, foreground=MUTED,
                        font=self.f_label)
        style.configure("Status.TLabel", background=BG, foreground=MUTED,
                        font=self.f_sub)
        style.configure("Soft.TButton", font=self.f_btn, foreground=INK,
                        background="#eef0f3", borderwidth=0, focuscolor=CARD,
                        padding=(12, 7))
        style.map("Soft.TButton",
                  background=[("active", "#e2e5ea"), ("pressed", "#d7dbe2")])
        style.configure("Accent.TButton", font=self.f_merge, foreground="#ffffff",
                        background=ACCENT, borderwidth=0, focuscolor=ACCENT,
                        padding=(14, 12))
        style.map("Accent.TButton",
                  background=[("active", ACCENT_HOVER), ("pressed", ACCENT_HOVER),
                              ("disabled", "#b9b7e8")])
        style.configure("Modern.TCheckbutton", background=CARD, foreground=INK,
                        font=self.f_body, focuscolor=CARD)
        style.map("Modern.TCheckbutton", background=[("active", CARD)])
        style.configure("Accent.Horizontal.TProgressbar", background=ACCENT,
                        troughcolor=FIELD, borderwidth=0, thickness=12)

    def _card(self, parent):
        outer = tk.Frame(parent, bg=BORDER)
        inner = tk.Frame(outer, bg=CARD)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        return outer, inner

    # ---------------- layout ----------------
    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=20, pady=(18, 4))
        ttk.Label(top, text=APP_TITLE, style="Head.TLabel").pack(anchor="w")
        ttk.Label(top, style="Sub.TLabel",
                  text="Merge many text or CSV files into one. Add files, set the "
                       "order, merge.").pack(anchor="w", pady=(2, 0))

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=20, pady=12)
        body.columnconfigure(0, weight=1, uniform="col")
        body.columnconfigure(1, weight=1, uniform="col")
        body.rowconfigure(0, weight=1)
        self._build_files_card(body)
        self._build_right_card(body)

        # merge button
        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=20, pady=(0, 4))
        self.merge_btn = ttk.Button(bottom, text="Merge into one file",
                                    style="Accent.TButton", command=self.start_merge)
        self.merge_btn.pack(fill="x")

        # progress bar + percentage
        prog = ttk.Frame(self)
        prog.pack(fill="x", padx=20, pady=(8, 0))
        self.progress = ttk.Progressbar(prog, style="Accent.Horizontal.TProgressbar",
                                        maximum=100, value=0)
        self.progress.pack(side="left", fill="x", expand=True)
        self.pct = ttk.Label(prog, text="0%", style="Status.TLabel", width=5,
                             anchor="e")
        self.pct.pack(side="left", padx=(10, 0))

        self.status = ttk.Label(self, text="", style="Status.TLabel", anchor="w")
        self.status.pack(fill="x", padx=22, pady=(6, 14))

    def _build_files_card(self, parent):
        outer, card = self._card(parent)
        outer.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        pad = tk.Frame(card, bg=CARD)
        pad.pack(fill="both", expand=True, padx=16, pady=14)
        ttk.Label(pad, text="FILES TO MERGE  (top → bottom)",
                  style="Section.TLabel").pack(anchor="w")

        list_wrap = tk.Frame(pad, bg=CARD)
        list_wrap.pack(fill="both", expand=True, pady=(8, 10))
        scroll = tk.Scrollbar(list_wrap, borderwidth=0, highlightthickness=0)
        scroll.pack(side="right", fill="y")
        self.listbox = tk.Listbox(
            list_wrap, selectmode="extended", yscrollcommand=scroll.set,
            activestyle="none", font=self.f_body, bg=FIELD, fg=INK,
            selectbackground=ACCENT, selectforeground="#ffffff", borderwidth=0,
            highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
            relief="flat")
        self.listbox.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.listbox.yview)
        self.listbox.bind("<<ListboxSelect>>", lambda e: self._update_preview())

        r1 = tk.Frame(pad, bg=CARD)
        r1.pack(fill="x")
        ttk.Button(r1, text="Add files", style="Soft.TButton",
                   command=self.add_files).pack(side="left")
        ttk.Button(r1, text="Add folder", style="Soft.TButton",
                   command=self.add_folder).pack(side="left", padx=(8, 0))
        r2 = tk.Frame(pad, bg=CARD)
        r2.pack(fill="x", pady=(8, 0))
        ttk.Button(r2, text="↑ Up", style="Soft.TButton",
                   command=lambda: self.move(-1)).pack(side="left")
        ttk.Button(r2, text="↓ Down", style="Soft.TButton",
                   command=lambda: self.move(1)).pack(side="left", padx=(8, 0))
        ttk.Button(r2, text="Clear", style="Soft.TButton",
                   command=self.clear_all).pack(side="right")
        ttk.Button(r2, text="Remove", style="Soft.TButton",
                   command=self.remove_selected).pack(side="right", padx=(0, 8))

    def _build_right_card(self, parent):
        outer, card = self._card(parent)
        outer.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        pad = tk.Frame(card, bg=CARD)
        pad.pack(fill="both", expand=True, padx=16, pady=14)
        ttk.Label(pad, text="OPTIONS", style="Section.TLabel").pack(anchor="w")

        self.csv_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(pad, text="CSV mode: keep first file's header, stack rows",
                        variable=self.csv_var, style="Modern.TCheckbutton",
                        command=self._on_toggle).pack(anchor="w", pady=(8, 0))

        self.headers_var = tk.BooleanVar(value=False)
        self.cb_headers = ttk.Checkbutton(
            pad, text="Label each part with its file name", variable=self.headers_var,
            style="Modern.TCheckbutton", command=self._update_preview)
        self.cb_headers.pack(anchor="w", pady=(4, 0))

        self.blankline_var = tk.BooleanVar(value=False)
        self.cb_blank = ttk.Checkbutton(
            pad, text="Blank line between files", variable=self.blankline_var,
            style="Modern.TCheckbutton", command=self._update_preview)
        self.cb_blank.pack(anchor="w", pady=(4, 0))

        ttk.Label(pad, text="PREVIEW", style="Section.TLabel").pack(
            anchor="w", pady=(16, 0))
        prev_wrap = tk.Frame(pad, bg=CARD)
        prev_wrap.pack(fill="both", expand=True, pady=(8, 0))
        pscroll = tk.Scrollbar(prev_wrap, borderwidth=0, highlightthickness=0)
        pscroll.pack(side="right", fill="y")
        self.preview = tk.Text(prev_wrap, wrap="none", height=8, state="disabled",
                               yscrollcommand=pscroll.set, font=self.f_mono, bg=FIELD,
                               fg=INK, borderwidth=0, highlightthickness=1,
                               highlightbackground=BORDER, relief="flat", padx=10,
                               pady=8)
        self.preview.pack(side="left", fill="both", expand=True)
        pscroll.config(command=self.preview.yview)

    # ---------------- list actions ----------------
    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Choose files", initialdir=self.last_dir,
            filetypes=[("Text / CSV files", "*.txt *.csv"), ("CSV files", "*.csv"),
                       ("Text files", "*.txt"), ("All files", "*.*")])
        self._add_paths(paths)

    def add_folder(self):
        folder = filedialog.askdirectory(title="Choose a folder",
                                         initialdir=self.last_dir)
        if not folder:
            return
        found = [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                 if os.path.isfile(os.path.join(folder, n))
                 and n.lower().endswith((".txt", ".csv"))]
        if not found:
            messagebox.showinfo("Nothing found", "No .txt or .csv files in that folder.")
            return
        self._add_paths(found)

    def _add_paths(self, paths):
        added = 0
        for p in paths:
            if p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", "  " + os.path.basename(p))
                added += 1
        if paths:
            self.last_dir = os.path.dirname(paths[0])
        if added:
            self._refresh_status()
            self._update_preview()

    def remove_selected(self):
        for index in reversed(self.listbox.curselection()):
            self.listbox.delete(index)
            del self.files[index]
        self._refresh_status()
        self._update_preview()

    def clear_all(self):
        self.listbox.delete(0, "end")
        self.files.clear()
        self._refresh_status()
        self._update_preview()

    def move(self, direction):
        sel = self.listbox.curselection()
        if not sel:
            return
        i = sel[0]
        j = i + direction
        if j < 0 or j >= len(self.files):
            return
        self.files[i], self.files[j] = self.files[j], self.files[i]
        text = self.listbox.get(i)
        self.listbox.delete(i)
        self.listbox.insert(j, text)
        self.listbox.selection_set(j)
        self._update_preview()

    def _on_toggle(self):
        # In CSV mode, labels/blank lines would corrupt the table, so disable them.
        state = "disabled" if self.csv_var.get() else "normal"
        self.cb_headers.config(state=state)
        self.cb_blank.config(state=state)
        self._update_preview()

    # ---------------- merge (threaded + streaming) ----------------
    def start_merge(self):
        if self._merging:
            return
        if not self.files:
            messagebox.showinfo("Nothing to merge", "Add some files first.")
            return

        default_ext = ".csv" if self.csv_var.get() else ".txt"
        output = filedialog.asksaveasfilename(
            title="Save merged file as", initialdir=self.last_dir,
            defaultextension=default_ext, initialfile="merged" + default_ext,
            filetypes=[("CSV file", "*.csv"), ("Text file", "*.txt"),
                       ("All files", "*.*")])
        if not output:
            return

        # Don't let the output be one of the inputs (would corrupt mid-merge).
        norm_out = os.path.abspath(output)
        if any(os.path.abspath(p) == norm_out for p in self.files):
            messagebox.showerror(
                "Pick another name",
                "The output file is also one of the input files. Choose a different "
                "name so your source data isn't overwritten.")
            return

        total = 0
        for p in self.files:
            try:
                total += os.path.getsize(p)
            except OSError:
                pass

        with self._lock:
            self._bytes_done = 0
            self._bytes_total = max(total, 1)
            self._done = False
            self._error = None
            self._out_path = output

        self._merging = True
        self.merge_btn.config(state="disabled", text="Merging…")
        self.progress.config(value=0)
        self.pct.config(text="0%")
        self._refresh_status("Merging…")

        opts = {
            "csv": self.csv_var.get(),
            "headers": self.headers_var.get() and not self.csv_var.get(),
            "blank": self.blankline_var.get() and not self.csv_var.get(),
            "files": list(self.files),
            "output": output,
        }
        t = threading.Thread(target=self._worker, args=(opts,), daemon=True)
        t.start()
        self.after(60, self._poll)

    def _worker(self, opts):
        """Runs on a background thread. Never touches Tk widgets."""
        try:
            with open(opts["output"], "wb") as out:
                for i, path in enumerate(opts["files"]):
                    first = (i == 0)
                    try:
                        src = open(path, "rb")
                    except OSError as e:
                        raise RuntimeError(f"Could not open {os.path.basename(path)}: {e}")
                    with src:
                        if opts["headers"]:
                            line = f"===== {os.path.basename(path)} =====\n"
                            out.write(line.encode("utf-8"))

                        last_byte = b""
                        if opts["csv"] and not first:
                            header = src.readline()  # drop this file's header row
                            self._advance(len(header))

                        while True:
                            chunk = src.read(CHUNK)
                            if not chunk:
                                break
                            out.write(chunk)
                            last_byte = chunk[-1:]
                            self._advance(len(chunk))

                        # make sure the next file starts on a new line
                        if last_byte and last_byte != b"\n":
                            out.write(b"\n")
                        if opts["blank"] and i != len(opts["files"]) - 1:
                            out.write(b"\n")
            with self._lock:
                self._done = True
        except Exception as e:                      # noqa: BLE001
            with self._lock:
                self._error = str(e)
                self._done = True

    def _advance(self, n):
        with self._lock:
            self._bytes_done += n

    def _poll(self):
        with self._lock:
            done = self._done
            error = self._error
            bd, bt = self._bytes_done, self._bytes_total
            out_path = self._out_path
        pct = min(100, int(bd * 100 / bt)) if bt else 0
        self.progress.config(value=pct)
        self.pct.config(text=f"{pct}%")

        if not done:
            self.after(60, self._poll)
            return

        # finished
        self._merging = False
        self.merge_btn.config(state="normal", text="Merge into one file")
        if error:
            self.progress.config(value=0)
            self.pct.config(text="0%")
            self._refresh_status("Merge failed.")
            messagebox.showerror("Error while merging", error)
            return
        self.progress.config(value=100)
        self.pct.config(text="100%")
        self._refresh_status(f"Done — merged {len(self.files)} file(s).")
        if messagebox.askyesno(
                "Merged",
                f"Merged {len(self.files)} file(s) into:\n\n{out_path}\n\nOpen the "
                f"folder?"):
            self._open_folder(out_path)

    # ---------------- preview (lightweight) ----------------
    def _peek(self, path, drop_header):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                if drop_header:
                    f.readline()
                return f.read(PREVIEW_CHARS)
        except OSError:
            return f"(could not read {os.path.basename(path)})"

    def _update_preview(self):
        self.preview.config(state="normal")
        self.preview.delete("1.0", "end")
        if not self.files:
            self.preview.insert("1.0", "Add files to see a preview here.")
            self.preview.config(state="disabled")
            return
        csv = self.csv_var.get()
        headers = self.headers_var.get() and not csv
        blank = self.blankline_var.get() and not csv
        parts = []
        for i, path in enumerate(self.files[:3]):
            text = self._peek(path, drop_header=(csv and i != 0))
            chunk = ""
            if headers:
                chunk += f"===== {os.path.basename(path)} =====\n"
            chunk += text
            if text and not text.endswith("\n"):
                chunk += "\n"
            parts.append(chunk)
        joined = ("\n" if blank else "").join(parts)
        if len(self.files) > 3:
            joined += "\n... (preview shows the first 3 files)"
        self.preview.insert("1.0", joined)
        self.preview.config(state="disabled")

    # ---------------- helpers ----------------
    def _refresh_status(self, msg=None):
        if msg:
            self.status.config(text=msg)
        elif self.files:
            self.status.config(text=f"{len(self.files)} file(s) ready to merge.")
        else:
            self.status.config(text="No files added yet.")

    def _open_folder(self, path):
        folder = os.path.dirname(os.path.abspath(path))
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.run(["open", folder])
            else:
                subprocess.run(["xdg-open", folder])
        except Exception:
            pass


if __name__ == "__main__":
    FileMerger().mainloop()
