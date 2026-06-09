

import tkinter as tk
from tkinter import ttk, messagebox
import json
from pathlib import Path
import analysis_helper as analyzer
import local_path


YALE_BLUE   = "#00356b"   # official Yale blue
YALE_MID    = "#286dc0"   # lighter blue for accents / hover
YALE_LIGHT  = "#63aaff"   # very light blue for the titlebar accent bar
WHITE       = "#ffffff"
OFF_WHITE   = "#f8f9fb"   # window background
GREY_100    = "#f0f2f5"   # input backgrounds, card alt rows
GREY_200    = "#e2e6ec"   # borders
GREY_400    = "#9aa3b0"   # disabled / placeholder text
GREY_600    = "#5a6373"   # secondary text
TEXT        = "#1a2233"   # primary text
TEXT_DIM    = "#6b7585"   # label text
GREEN_BG    = "#f0faf4"
GREEN_TEXT  = "#1a6632"
GREEN_BORD  = "#a8d8b9"
GREEN_DOT   = "#2ea84a"

FONT_TITLE    = ("Georgia", 13, "bold")
FONT_SUBTITLE = ("Helvetica Neue", 9)   # fallback-friendly
FONT_SECTION  = ("Helvetica Neue", 9, "bold")
FONT_LABEL    = ("Helvetica Neue", 9)
FONT_INPUT    = ("Helvetica Neue", 9)
FONT_BTN      = ("Helvetica Neue", 9, "bold")
FONT_BTN_SM   = ("Helvetica Neue", 8, "bold")
FONT_SMALL    = ("Helvetica Neue", 8)
FONT_MONO     = ("Courier", 9)



def _card(parent, title, icon=""):
    """
    Return (outer_frame, header_frame, body_frame) for a labelled card.
    The card has a navy header bar and a white body with a thin border.
    """
    outer = tk.Frame(parent, bg=GREY_200, pady=0)

    # Header bar
    hdr = tk.Frame(outer, bg=YALE_BLUE, padx=12, pady=8)
    hdr.pack(fill="x")
    # Left accent stripe
    tk.Frame(hdr, bg=YALE_LIGHT, width=4).pack(side="left", fill="y",
                                                padx=(0, 8), pady=0)
    if icon:
        tk.Label(hdr, text=icon, bg=YALE_BLUE, fg=WHITE,
                 font=("Helvetica Neue", 10)).pack(side="left", padx=(0, 6))
    tk.Label(hdr, text=title.upper(), bg=YALE_BLUE, fg=WHITE,
             font=FONT_SECTION, letter_spacing=2).pack(side="left")

    # Body
    body = tk.Frame(outer, bg=WHITE, padx=16, pady=12)
    body.pack(fill="both", expand=True, padx=1, pady=(0, 1))

    return outer, hdr, body


def _row_label(parent, text, row):
    tk.Label(parent, text=text, font=FONT_LABEL,
             bg=WHITE, fg=TEXT_DIM, anchor="e", width=10
             ).grid(row=row, column=0, sticky="e", padx=(0, 10), pady=5)


def _input_box(parent, text, row, colspan=1, mono=False):
    """Read-only display field (greyed input look)."""
    frm = tk.Frame(parent, bg=GREY_100,
                   highlightbackground=GREY_200, highlightthickness=1)
    frm.grid(row=row, column=1, columnspan=colspan,
             sticky="ew", padx=(0, 6), pady=5)
    font = FONT_MONO if mono else FONT_INPUT
    lbl = tk.Label(frm, text=text, font=font,
                   bg=GREY_100, fg=GREY_600, anchor="w", padx=8, pady=5)
    lbl.pack(fill="both")
    return lbl


def _combobox(parent, sv, values, row, colspan=1):
    style = ttk.Style()
    style.configure("Yale.TCombobox",
                    fieldbackground=GREY_100,
                    background=GREY_100,
                    foreground=TEXT,
                    selectbackground=YALE_BLUE,
                    selectforeground=WHITE,
                    bordercolor=GREY_200,
                    arrowcolor=YALE_BLUE,
                    relief="flat")
    style.map("Yale.TCombobox",
              fieldbackground=[("readonly", GREY_100)],
              foreground=[("readonly", TEXT)])
    cb = ttk.Combobox(parent, textvariable=sv, values=values,
                      state="readonly", style="Yale.TCombobox",
                      font=FONT_INPUT)
    cb.grid(row=row, column=1, columnspan=colspan,
            sticky="ew", padx=(0, 6), pady=5)
    return cb


def _primary_btn(parent, text, command, **kw):
    """Solid navy button."""
    btn = tk.Button(parent, text=text, command=command,
                    bg=YALE_BLUE, fg=YALE_BLUE, font=TEXT,
                    relief="flat", bd=0, padx=12, pady=5,
                    activebackground=YALE_MID, activeforeground=WHITE,
                    cursor="hand2", **kw)
    btn.bind("<Enter>", lambda e: btn.config(bg=YALE_MID))
    btn.bind("<Leave>", lambda e: btn.config(bg=YALE_BLUE))
    return btn


def _secondary_btn(parent, text, command, **kw):
    """Outlined navy button."""
    btn = tk.Button(parent, text=text, command=command,
                    bg=WHITE, fg=YALE_BLUE, font=FONT_BTN_SM,
                    relief="flat", bd=0, padx=10, pady=4,
                    activebackground=GREY_100, activeforeground=YALE_BLUE,
                    cursor="hand2",
                    highlightbackground=YALE_BLUE, highlightthickness=1,
                    **kw)
    btn.bind("<Enter>", lambda e: btn.config(bg=GREY_100))
    btn.bind("<Leave>", lambda e: btn.config(bg=WHITE))
    return btn


def _ghost_btn(parent, text, command, **kw):
    """Subtle grey ghost button."""
    btn = tk.Button(parent, text=text, command=command,
                    bg=GREY_100, fg=GREY_600, font=FONT_BTN_SM,
                    relief="flat", bd=0, padx=10, pady=4,
                    activebackground=GREY_200, activeforeground=TEXT,
                    cursor="hand2",
                    highlightbackground=GREY_200, highlightthickness=1,
                    **kw)
    btn.bind("<Enter>", lambda e: btn.config(bg=GREY_200, fg=TEXT))
    btn.bind("<Leave>", lambda e: btn.config(bg=GREY_100, fg=GREY_600))
    return btn


def _graph_btn(parent, text, command, **kw):
    
    btn = tk.Label(parent, text=text,
                   bg=GREY_100, fg=GREY_600, font=FONT_BTN,
                   relief="raised", bd=1, padx=20, pady=14,
                   highlightbackground=GREY_200, highlightthickness=1,
                   wraplength=160, **kw)
    btn._enabled = False
    btn._command = command

    def _click(e):
        if btn._enabled:
            btn._command()
    btn.bind("<Button-1>", _click)

    def _activate():
        btn._enabled = True
        btn.config(bg=WHITE, fg=YALE_BLUE,
                   highlightbackground=YALE_BLUE, cursor="hand2")
        btn.bind("<Enter>", lambda e: btn.config(bg=YALE_BLUE, fg=WHITE))
        btn.bind("<Leave>", lambda e: btn.config(bg=WHITE,      fg=YALE_BLUE))
    btn._activate = _activate
    return btn


class _TogglePill:
   
    def __init__(self, parent, label, col):
        self.var = tk.BooleanVar(value=False)

        container = tk.Frame(parent, bg=WHITE)
        container.grid(row=0, column=col, padx=6, pady=4, sticky="n")

        tk.Label(container, text=label.upper(),
                 font=("Helvetica Neue", 8), bg=WHITE,
                 fg=TEXT_DIM).pack()

        self._btn = tk.Label(
            container, text="OFF",
            font=("Helvetica Neue", 8, "bold"),
            bg=GREY_100, fg=GREY_600,
            relief="raised", bd=1, padx=14, pady=3,
            highlightbackground=GREY_200, highlightthickness=1,
            cursor="hand2",
        )
        self._btn.pack(pady=(3, 0))
        self._btn.bind("<Button-1>", lambda e: self._toggle())

    def _toggle(self):
        self.var.set(not self.var.get())
        if self.var.get():
            self._btn.config(bg=YALE_BLUE, fg=WHITE, text="ON",
                             highlightbackground=YALE_BLUE, relief="sunken")
        else:
            self._btn.config(bg=GREY_100, fg=GREY_600, text="OFF",
                             highlightbackground=GREY_200, relief="raised")

    def get(self):
        return self.var.get()


class _StatusPill:
   
    _STATES = {
        None:  (GREY_100,  GREY_600,  "●  NOT RUN"),
        "run": (OFF_WHITE, YALE_MID,  "●  RUNNING…"),
        True:  (GREEN_BG,  GREEN_TEXT,"●  DONE"),
        False: ("#fff0f0",  "#a03030", "●  ERROR"),
    }

    def __init__(self, parent, row, col):
        self._lbl = tk.Label(parent, text="●  NOT RUN",
                             font=("Helvetica Neue", 8, "bold"),
                             bg=GREY_100, fg=GREY_600,
                             padx=10, pady=4, relief="flat")
        self._lbl.grid(row=row, column=col, sticky="w",
                       padx=(0, 6), pady=5)

    def set(self, state, message=""):
        bg, fg, default_text = self._STATES.get(state, self._STATES[None])
        self._lbl.config(bg=bg, fg=fg,
                         text=message.upper() or default_text)


# ──────────────────────────────────────────────────────────────────────────────
class GraphingWindow:
    

    WINDOW_HEADING       = "Analysis & Report"
    GRAPH_OP_LABELS      = ["Thresholds", "Error Bars", "Calipers",
                             "Extra", "Extra"]
    REPORT_OPTION_LABELS = ["All Dims", "Issue Tiles", "Notes",
                             "Figures", "idk yet"]

    def __init__(self, parent=None):
        self._parent           = parent
        self._window           = None
        self._mousewheel_bound = False

    # ── public API ────────────────────────────────────────────────────────────

    def open(self):
        if self._window is not None and self._window.winfo_exists():
            self._window.lift()
            return
        self._build_window()

    # ── internal helpers ──────────────────────────────────────────────────────
    def open_png(self, filepath):
        
        import subprocess, sys as _sys
        filepath = Path(filepath)
        if not filepath.exists():
            messagebox.showerror(
                "File not found",
                f"Cannot open:\n{filepath}\n\nThe file does not exist.",
                parent=self._parent,
            )
            return
        try:
            if _sys.platform == "darwin":        # macOS
                subprocess.Popen(["open", str(filepath)])
            elif _sys.platform == "win32":       # Windows
                subprocess.Popen(["start", "", str(filepath)], shell=True)
            else:                                # Linux
                subprocess.Popen(["xdg-open", str(filepath)])
        except Exception as e:
            messagebox.showerror(
                "Could not open image",
                f"Failed to open:\n{filepath}\n\n{e}",
                parent=self._parent,
            )
        

    def open_docx(self, filepath):
       
        import subprocess, sys as _sys
        filepath = Path(filepath)
        if not filepath.exists():
            messagebox.showerror(
                "File not found",
                f"Cannot open:\n{filepath}\n\nThe file does not exist.",
                parent=self._parent,
            )
            return
        try:
            if _sys.platform == "darwin":        # macOS
                subprocess.Popen(["open", str(filepath)])
            elif _sys.platform == "win32":       # Windows
                subprocess.Popen(["start", "", str(filepath)], shell=True)
            else:                                # Linux
                subprocess.Popen(["xdg-open", str(filepath)])
        except Exception as e:
            messagebox.showerror(
                "Could not open document",
                f"Failed to open:\n{filepath}\n\n{e}",
                parent=self._parent,
            )
    def _load_run_titles(self):
        try:
            path = local_path.get_local_path() + "/run_titles.json"
            with open(path, "r") as f:
                data = json.load(f)
            titles = data.get("runs", [])
            if titles:
                return titles
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        return ["(no titles found in run_titles.json)"]

    def _on_close(self):
        if self._mousewheel_bound and self._window is not None:
            try:
                self._window.unbind("<MouseWheel>")
            except Exception:
                pass
        self._mousewheel_bound = False
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                pass
        self._window = None

    def _build_window(self):
        if self._parent is None:
            raise RuntimeError(
                "GraphingWindow must be given a parent widget. "
                "In standalone mode, pass parent=root explicitly."
            )

        run_titles = self._load_run_titles()

        # ── ttk style ─────────────────────────────────────────────────────────
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Yale.TCombobox",
                        fieldbackground=GREY_100,
                        background=GREY_100,
                        foreground=TEXT,
                        selectbackground=YALE_BLUE,
                        selectforeground=WHITE,
                        bordercolor=GREY_200,
                        arrowcolor=YALE_BLUE)
        style.map("Yale.TCombobox",
                  fieldbackground=[("readonly", GREY_100)],
                  foreground=[("readonly", TEXT)])

        # ── Toplevel ──────────────────────────────────────────────────────────
        win = tk.Toplevel(self._parent)
        win.geometry("820x860")
        win.title("ePIC Tile Scan — Analysis & Report")
        win.resizable(True, True)
        win.configure(bg=OFF_WHITE)
        self._window = win
        win.protocol("WM_DELETE_WINDOW", self._on_close)

        # ── Title bar ─────────────────────────────────────────────────────────
        titlebar = tk.Frame(win, bg=YALE_BLUE)
        titlebar.pack(fill="x")

        # Left accent stripe (light blue, like the Yale shield)
        tk.Frame(titlebar, bg=YALE_LIGHT, width=5).pack(
            side="left", fill="y")

        title_inner = tk.Frame(titlebar, bg=YALE_BLUE,
                               padx=16, pady=12)
        title_inner.pack(side="left", fill="both", expand=True)

        tk.Label(title_inner, text="ePIC Tile Scan  ·  Analysis & Report",
                 font=FONT_TITLE, bg=YALE_BLUE, fg=WHITE,
                 anchor="w").pack(anchor="w")
        tk.Label(title_inner,
                 text="Yale Wright Lab  ·  LFHCAL Scintillator Tile QC",
                 font=FONT_SMALL, bg=YALE_BLUE,
                 fg="rgba(255,255,255,0.55)" if False else YALE_LIGHT,
                 anchor="w").pack(anchor="w", pady=(2, 0))

        # ── Scrollable canvas ─────────────────────────────────────────────────
        outer = tk.Frame(win, bg=OFF_WHITE)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer, bg=OFF_WHITE, borderwidth=0,
                           highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical",
                                 command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=OFF_WHITE, padx=22, pady=18)
        cwin = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _on_frame_configure(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
        def _on_canvas_configure(e):
            canvas.itemconfig(cwin, width=e.width)

        inner.bind("<Configure>", _on_frame_configure)
        canvas.bind("<Configure>", _on_canvas_configure)

        def _on_mousewheel(e):
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        win.bind("<MouseWheel>", _on_mousewheel)
        self._mousewheel_bound = True

        inner.grid_columnconfigure(0, weight=1)

        # shared mutable state
        csv_addy = ['']
        Prepared = [False]

        # ── helper: add a card and return its body frame ──────────────────────
        def add_card(title, icon=""):
            row = inner.grid_size()[1]
            outer_c = tk.Frame(inner, bg=GREY_200)
            outer_c.grid(column=0, row=row, sticky="ew",
                         pady=(0, 14))

            # Navy header
            hdr = tk.Frame(outer_c, bg=YALE_BLUE)
            hdr.pack(fill="x")
            tk.Frame(hdr, bg=YALE_LIGHT, width=5).pack(
                side="left", fill="y")
            hdr_inner = tk.Frame(hdr, bg=YALE_BLUE, padx=12, pady=7)
            hdr_inner.pack(side="left")
            lbl_text = f"{icon}  {title.upper()}" if icon else title.upper()
            tk.Label(hdr_inner, text=lbl_text,
                     font=FONT_SECTION, bg=YALE_BLUE, fg=WHITE,
                     anchor="w").pack()

            # White body with 1px border at bottom/sides
            body = tk.Frame(outer_c, bg=WHITE, padx=18, pady=14)
            body.pack(fill="both", expand=True, padx=1, pady=(0, 1))
            # 4-column grid: label | input(expand) | extra | action
            body.grid_columnconfigure(0, weight=0, minsize=90)
            body.grid_columnconfigure(1, weight=1)
            body.grid_columnconfigure(2, weight=0)
            body.grid_columnconfigure(3, weight=0)
            return body

        def row_label(body, text, row):
            tk.Label(body, text=text, font=FONT_LABEL,
                     bg=WHITE, fg=TEXT_DIM, anchor="e"
                     ).grid(row=row, column=0, sticky="e",
                            padx=(0, 10), pady=5)

        def combobox(body, sv, values, row, colspan=2):
            cb = ttk.Combobox(body, textvariable=sv, values=values,
                              state="readonly", style="Yale.TCombobox",
                              font=FONT_INPUT)
            cb.grid(row=row, column=1, columnspan=colspan,
                    sticky="ew", padx=(0, 6), pady=5)
            return cb

        def _parse_title(s):
            parts = s.split("_")
            if len(parts) >= 2:
                return parts[0], parts[1].split("n")[-1]
            return "", ""

        def divider(body, row):
            tk.Frame(body, bg=GREY_200, height=1
                     ).grid(row=row, column=0, columnspan=4,
                            sticky="ew", pady=6)
        # CARD 1 — EXTRACTION
        c2 = add_card("Extraction", "⚙")

        row_label(c2, "Run title", 0)
        sel_ex = tk.StringVar(value=run_titles[0])
        cb_ex  = combobox(c2, sel_ex, run_titles, 0)

        def on_last_run():
            if run_titles:
                sel_ex.set(run_titles[0])

        _ghost_btn(c2, "Use Last Run", on_last_run
                   ).grid(row=0, column=3, sticky="e", pady=5)

        ex_status = _StatusPill(c2, row=1, col=1)

        def run_extraction():
            ex_status.set("run")
            win.update_idletasks()
            date_ex, run_num_ex = _parse_title(cb_ex.get())
            try:
                suc, fail = analyzer.extract_tester(date_ex, run_num_ex)
                ex_status.set(len(fail) == 0,
                              "Done" if not fail else "Image pair failed")
            except Exception as e:
                print(f"Extraction error: {e}")
                ex_status.set(False, "Error")

        _primary_btn(c2, "Extract!", run_extraction
                     ).grid(row=1, column=3, sticky="e", pady=5)

        # CARD 3 — GRAPHING AND ANALYSIS
        c3 = add_card("Graphing and Analysis", "")

        row_label(c3, "Run title", 0)
        sel_graph = tk.StringVar(value=run_titles[0])
        cb_graph  = combobox(c3, sel_graph, run_titles, 0)

        def get_date_runnum():
            return _parse_title(cb_graph.get())

        graph_btns = []

        def enable_graph_buttons():
            for b in graph_btns:
                b.config(state="normal")
                b._activate()
        prep_status = _StatusPill(c3, row = 0, col = 4)

        def prepare():
            prep_status.set("prepping...")
            date_ex, run_num_ex = get_date_runnum()
            title = f"{date_ex}_run{run_num_ex}"
            csv_addy[0] = str(
                local_path.get_images_path(title) + f"results_{date_ex}_run{run_num_ex}.csv"
            )
            if not Path(csv_addy[0]).is_file():
                try:
                    analyzer.analyze(date_ex, run_num_ex)
                    prep_status.set("Done")
                except Exception as e:
                    print(f"Analysis error: {e}")
                    prep_status.set("Analysis Failed")
            Prepared[0] = True
            enable_graph_buttons()

        _primary_btn(c3, "Prepare", prepare
                     ).grid(row=0, column=3, sticky="e", pady=5)
        divider(c3, 1)

        # Toggle options
        tk.Label(c3, text="GRAPH OPTIONS", font=("Helvetica Neue", 8),
                 bg=WHITE, fg=TEXT_DIM
                 ).grid(row=2, column=0, columnspan=4,
                        sticky="w", pady=(0, 2))

        tog_frame_g = tk.Frame(c3, bg=WHITE)
        tog_frame_g.grid(row=3, column=0, columnspan=4,
                         sticky="ew", pady=(0, 6))
        for col in range(len(self.GRAPH_OP_LABELS)):
            tog_frame_g.grid_columnconfigure(col, weight=1, uniform="tog")

        graph_toggles = [
            _TogglePill(tog_frame_g, lbl, i)
            for i, lbl in enumerate(self.GRAPH_OP_LABELS)
        ]

        divider(c3, 4)
        
        
        def testing_side_modular():
            d, r = get_date_runnum()
            print(f"Graphing — date: {d}, run: {r}")
            thresh = graph_toggles[0].get()
            err = graph_toggles[1].get()
            calip = graph_toggles[2].get()
            save = graph_toggles[3].get()
            extra = graph_toggles[4].get()
            str = f"Graphing Sides with date: {d}, run_num: {r}, thresh: {thresh}, err: {err}, calip: {calip}, save: {save}, extra: {extra}"
            print(str)
            analyzer.modular_graph(d, r, thresh, err, calip, save, extra)

        
        def testing_rad_modular():
            d, r = get_date_runnum()
            print(f"Graphing — date: {d}, run: {r}")
            thresh = graph_toggles[0].get()
            err = graph_toggles[1].get()
            calip = graph_toggles[2].get()
            save = graph_toggles[3].get()
            extra = graph_toggles[4].get()
            str = f"Graphing Radial with date: {d}, run_num: {r}, thresh: {thresh}, err: {err}, calip: {calip}, save: {save}, extra: {extra}"
            print(str)
            analyzer.modular_graph_radial(d, r, thresh, err, calip, save, extra)
        
        btn_frame = tk.Frame(c3, bg=WHITE)
        btn_frame.grid(row=5, column=0, columnspan=4,
                       sticky="ew", pady=(4, 4))

        gb1 = _graph_btn(btn_frame, "Create Long & Short Side Graph", testing_side_modular)
        gb1.pack(side="left", padx=(0, 6))
        graph_btns.append(gb1)

        gb2 = _graph_btn(btn_frame, "Create Radius & Thickness Graph",
                         testing_rad_modular)
        gb2.pack(side="left", padx=(0, 6))
        graph_btns.append(gb2)
    

        def show_graph():
            d, r = get_date_runnum()
            title = f"{d}_run{r}"
            folder_path = Path(local_path.get_images_path(title)) / "output" / "results"
            png_files = [f for f in folder_path.iterdir() if f.suffix.lower() == ".png"]
            if not png_files:
                messagebox.showwarning(
                    "No images found",
                    f"No PNG files found in:\n{folder_path}",
                    parent=self._parent,
                )
                return
            latest_path = max(png_files, key=lambda f: f.stat().st_ctime)
            print(latest_path)
            self.open_png(latest_path)

        show_btn = _graph_btn(btn_frame, "Show Most Recent Graph", show_graph)
        show_btn.pack(side = "right")
        graph_btns.append(show_btn)

        # CARD 4 — REPORT OPTIONS
        c4 = add_card("Report Options", " ")

        tog_frame_r = tk.Frame(c4, bg=WHITE)
        tog_frame_r.grid(row=0, column=0, columnspan=4,
                         sticky="ew", pady=4)
        for col in range(len(self.REPORT_OPTION_LABELS)):
            tog_frame_r.grid_columnconfigure(col, weight=1, uniform="togr")

        report_toggles = [
            _TogglePill(tog_frame_r, lbl, i)
            for i, lbl in enumerate(self.REPORT_OPTION_LABELS)
        ]

        # CARD 5 — REPORT GENERATION
        c5 = add_card("Report Generation", "")

        complete_label = tk.Label(
            c5, text="", font=FONT_MONO,
            bg=WHITE, fg=GREEN_TEXT, anchor="w", wraplength=720)
        complete_label.grid(row=1, column=0, columnspan=4,
                            sticky="ew", pady=(8, 0))

        def gen_report_actually():
            d, r        = get_date_runnum()
            all_dims    = report_toggles[0].get()
            issue_tiles = report_toggles[1].get()
            notes       = report_toggles[2].get()
            figs        = report_toggles[3].get()
            dummy       = report_toggles[4].get()
            analyzer.generate_report(d, r, all_dims, issue_tiles,
                                     notes, figs, dummy)

        def generate_report():
            complete_label.config(text="Generating report…", fg=YALE_MID)
            win.update_idletasks()
            gen_report_actually()
            d, r = get_date_runnum()
            report_path = str(
                Path(local_path.get_local_path()) / "reports"
                / f"{d}_run{r}_report.docx"
            )
            complete_label.config(
                text=f"✓   Saved to: {report_path}",
                fg=GREEN_TEXT)

        btn_row_c5 = tk.Frame(c5, bg=WHITE)
        btn_row_c5.grid(row=0, column=0, columnspan=4,
                        sticky="ew", pady=(0, 2))
        btn_row_c5.grid_columnconfigure(0, weight=1)
        btn_row_c5.grid_columnconfigure(1, weight=1)
 
        gen_btn = _primary_btn(btn_row_c5, "GENERATE REPORT", generate_report)
        gen_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        gen_btn.bind("<Enter>", lambda e: gen_btn.config(bg=YALE_MID))
        gen_btn.bind("<Leave>", lambda e: gen_btn.config(bg=YALE_BLUE))
 
        def open_last_report():
            d, r = get_date_runnum()
            report_path = str(
                Path(local_path.get_local_path()) / "reports"
                / f"{d}_run{r}_report.docx"
            )
            self.open_docx(report_path)
 
        open_btn = _primary_btn(btn_row_c5, "OPEN REPORT", open_last_report)
        open_btn.grid(row=0, column=1, sticky="ew", padx=(4, 0))

        tk.Frame(inner, bg=OFF_WHITE, height=8
                 ).grid(column=0, row=inner.grid_size()[1])


if __name__ == "__main__":
    import sys

    root = tk.Tk()
    root.withdraw()

    gw = GraphingWindow(parent=root)
    gw.open()

    gw._window.protocol("WM_DELETE_WINDOW",
                        lambda: (gw._on_close(), root.destroy()))
    root.mainloop()