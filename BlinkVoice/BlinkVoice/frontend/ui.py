import logging
import time
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont
import cv2
from PIL import Image, ImageTk

from backend.config import (
    DEFAULT_PATIENT_ID,
    AUTO_SCAN_INTERVAL_SEC,
    LONG_BLINK_DURATION_SEC,
)

logger = logging.getLogger("BlinkVoice.UI")


class BlinkVoiceUI:
    """
    Tkinter interface for BlinkVoice.

    Layout
    ------
    [ Sidebar ]  [ Stage: phrases / letter board ]  [ Camera & controls ]
    [               Speech bar (what is being said)                    ]

    The sidebar holds the brand, patient picker, mode navigation, live
    status and a gesture cheat-sheet. The stage shows the scanning grid with
    an auto-scan timer bar. The right panel shows the webcam feed, blink
    sensitivity and manual test controls.
    """

    # ---- Palette ----------------------------------------------------------
    BG = "#0a0f1c"
    SIDEBAR = "#0d1424"
    SURFACE = "#131c31"
    CARD = "#1a2540"
    BORDER = "#26345a"
    TEXT = "#e8eefc"
    MUTED = "#8a99b8"
    TEAL = "#2dd4bf"
    TEAL_DARK = "#0f766e"
    ON_TEAL = "#04201d"
    AMBER = "#fbbf24"
    CORAL = "#f43f5e"
    GREEN = "#34d399"
    VIOLET = "#a78bfa"
    SKY = "#38bdf8"

    CATEGORY_COLORS = {
        "emergency": "#f43f5e",
        "basic needs": "#fbbf24",
        "status": "#34d399",
        "response": "#a78bfa",
        "comfort": "#38bdf8",
    }

    def __init__(self, root, db_handler, blink_detector, tts_module):
        self.root = root
        self.db = db_handler
        self.detector = blink_detector
        self.tts = tts_module

        self.root.title("BlinkVoice  |  Assistive Communication")
        self.root.geometry("1320x800")
        self.root.minsize(1180, 720)
        self.root.configure(bg=self.BG)

        # System state
        self.active_patient_id = DEFAULT_PATIENT_ID
        self.patients = []
        self.messages = []
        self.current_mode = "GRID"  # 'GRID' or 'SPELLER'

        # Scanning navigation state
        self.selected_index = 0
        self.auto_scan_enabled = True
        self.last_auto_scan_time = time.time()

        # Speller state
        self.speller_text = ""
        self.alert_active = False
        self.grid_buttons = []
        self.speller_buttons = []

        self.speller_keys = [
            'A', 'B', 'C', 'D', 'E', 'F',
            'G', 'H', 'I', 'J', 'K', 'L',
            'M', 'N', 'O', 'P', 'Q', 'R',
            'S', 'T', 'U', 'V', 'W', 'X',
            'Y', 'Z', 'SPACE', 'BACK', 'SPEAK', 'CLEAR'
        ]

        self._setup_styles()
        self._load_data()

        # Build order matters for pack(): bottom bar, sidebar, right panel, stage
        self._build_speech_bar()
        self._build_sidebar()
        self._build_right_panel()
        self._build_stage()

        self._bind_shortcuts()

    # -------------------------------------------------------------------------
    # STYLING HELPERS
    # -------------------------------------------------------------------------

    def _pick_font_family(self):
        available = set(tkfont.families(self.root))
        for name in ("Segoe UI", "SF Pro Display", "Helvetica Neue",
                     "Ubuntu", "DejaVu Sans", "Arial"):
            if name in available:
                return name
        return "TkDefaultFont"

    def _setup_styles(self):
        """Configure ttk theme and font family."""
        self.FONT = self._pick_font_family()

        self.style = ttk.Style()
        self.style.theme_use('clam')

        self.style.configure(
            "Voice.TCombobox",
            fieldbackground=self.CARD, background=self.CARD,
            foreground=self.TEXT, arrowcolor=self.TEAL,
            bordercolor=self.BORDER, lightcolor=self.CARD, darkcolor=self.CARD,
            padding=6,
        )
        self.style.map(
            "Voice.TCombobox",
            fieldbackground=[("readonly", self.CARD)],
            foreground=[("readonly", self.TEXT)],
            selectbackground=[("readonly", self.CARD)],
            selectforeground=[("readonly", self.TEXT)],
        )
        self.style.configure(
            "Voice.Horizontal.TScale",
            background=self.SURFACE, troughcolor=self.CARD,
            bordercolor=self.SURFACE, lightcolor=self.TEAL, darkcolor=self.TEAL,
        )

        # Dropdown list colours
        self.root.option_add("*TCombobox*Listbox.background", self.CARD)
        self.root.option_add("*TCombobox*Listbox.foreground", self.TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", self.TEAL)
        self.root.option_add("*TCombobox*Listbox.selectForeground", self.ON_TEAL)

    def _f(self, size, weight="normal"):
        return (self.FONT, size, weight)

    def _pill(self, parent, text, command, bg, fg, hover=None, font=None, padx=14, pady=8):
        """Flat clickable label that looks the same on Windows, macOS and Linux."""
        hover = hover or bg
        lbl = tk.Label(parent, text=text, bg=bg, fg=fg, font=font or self._f(10, "bold"),
                       padx=padx, pady=pady, cursor="hand2")
        lbl.bind("<Button-1>", lambda e: command())
        lbl.bind("<Enter>", lambda e: lbl.configure(bg=hover))
        lbl.bind("<Leave>", lambda e: lbl.configure(bg=bg))
        return lbl

    def _load_data(self):
        """Load patients, messages and calibration from the DB handler."""
        self.patients = self.db.get_patients_list()
        self.messages = self.db.get_message_library()

        calib = self.db.get_calibration_profile(self.active_patient_id)
        if calib:
            self.detector.set_ear_threshold(calib.get('EAR_threshold', 0.21))

    def _category_color(self, category):
        return self.CATEGORY_COLORS.get((category or "").lower(), self.MUTED)

    # -------------------------------------------------------------------------
    # LAYOUT: SPEECH BAR (bottom)
    # -------------------------------------------------------------------------

    def _build_speech_bar(self):
        self.bottom = tk.Frame(self.root, bg=self.BG, padx=16, pady=12)
        self.bottom.pack(fill="x", side="bottom")

        # SOS banner (hidden until a long blink)
        self.alert_banner = tk.Frame(self.bottom, bg=self.CORAL, pady=8)
        self.alert_lbl = tk.Label(
            self.alert_banner,
            text="SOS SENT   -   Caregiver has been alerted",
            font=self._f(14, "bold"), fg="#ffffff", bg=self.CORAL,
        )
        self.alert_lbl.pack()

        self.speech_card = tk.Frame(self.bottom, bg=self.SURFACE, padx=20, pady=14,
                                    highlightthickness=1, highlightbackground=self.BORDER)
        self.speech_card.pack(fill="x")

        top = tk.Frame(self.speech_card, bg=self.SURFACE)
        top.pack(fill="x")
        tk.Label(top, text="VOICE OUTPUT", font=self._f(9, "bold"),
                 fg=self.TEAL, bg=self.SURFACE).pack(side="left")
        self.speech_state_lbl = tk.Label(top, text="IDLE", font=self._f(9, "bold"),
                                         fg=self.MUTED, bg=self.SURFACE)
        self.speech_state_lbl.pack(side="right")

        self.display_lbl = tk.Label(
            self.speech_card, text="Waiting for a blink...",
            font=self._f(22, "bold"), fg=self.MUTED, bg=self.SURFACE,
            anchor="w", justify="left",
        )
        self.display_lbl.pack(fill="x", pady=(6, 0))
        self.speech_card.bind(
            "<Configure>",
            lambda e: self.display_lbl.configure(wraplength=max(200, e.width - 60))
        )

    def _set_output(self, text, state):
        """Update the speech bar. state: idle | typing | spoken | sos"""
        palette = {
            "idle": (self.MUTED, "IDLE", self.MUTED),
            "typing": (self.AMBER, "COMPOSING", self.AMBER),
            "spoken": (self.GREEN, "SPOKEN", self.GREEN),
            "sos": (self.CORAL, "EMERGENCY", self.CORAL),
        }
        fg, label, label_fg = palette[state]
        self.display_lbl.configure(text=text, fg=fg)
        self.speech_state_lbl.configure(text=label, fg=label_fg)

    # -------------------------------------------------------------------------
    # LAYOUT: SIDEBAR (left)
    # -------------------------------------------------------------------------

    def _build_sidebar(self):
        side = tk.Frame(self.root, bg=self.SIDEBAR, width=262, padx=18, pady=18)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        # Brand
        brand = tk.Frame(side, bg=self.SIDEBAR)
        brand.pack(fill="x")

        logo = tk.Canvas(brand, width=46, height=46, bg=self.SIDEBAR, highlightthickness=0)
        logo.pack(side="left")
        logo.create_oval(3, 12, 43, 34, outline=self.TEAL, width=3)
        logo.create_oval(16, 14, 30, 32, fill=self.TEAL, outline="")
        logo.create_oval(21, 18, 25, 22, fill=self.SIDEBAR, outline="")

        name_box = tk.Frame(brand, bg=self.SIDEBAR)
        name_box.pack(side="left", padx=(10, 0))
        name_row = tk.Frame(name_box, bg=self.SIDEBAR)
        name_row.pack(anchor="w")
        tk.Label(name_row, text="Blink", font=self._f(19, "bold"),
                 fg=self.TEXT, bg=self.SIDEBAR).pack(side="left")
        tk.Label(name_row, text="Voice", font=self._f(19, "bold"),
                 fg=self.TEAL, bg=self.SIDEBAR).pack(side="left")
        tk.Label(name_box, text="Speak with a blink", font=self._f(9),
                 fg=self.MUTED, bg=self.SIDEBAR).pack(anchor="w")

        self._sidebar_divider(side)

        # Patient picker
        tk.Label(side, text="PATIENT", font=self._f(8, "bold"),
                 fg=self.MUTED, bg=self.SIDEBAR).pack(anchor="w")
        patient_names = (
            [f"{p['patient_id']}: {p['name']}" for p in self.patients]
            if self.patients else ["1: Default Patient"]
        )
        self.patient_var = tk.StringVar(value=patient_names[0])
        self.patient_dropdown = ttk.Combobox(
            side, textvariable=self.patient_var, values=patient_names,
            state="readonly", style="Voice.TCombobox", font=self._f(10),
        )
        self.patient_dropdown.pack(fill="x", pady=(6, 0))
        self.patient_dropdown.bind("<<ComboboxSelected>>", self._on_patient_change)

        self._sidebar_divider(side)

        # Mode navigation
        tk.Label(side, text="MODE", font=self._f(8, "bold"),
                 fg=self.MUTED, bg=self.SIDEBAR).pack(anchor="w", pady=(0, 6))
        self.nav_items = {}
        self.nav_items["GRID"] = self._nav_item(side, "Quick Phrases", "GRID")
        self.nav_items["SPELLER"] = self._nav_item(side, "Letter Board", "SPELLER")
        self._refresh_nav()

        self._sidebar_divider(side)

        # Live status
        tk.Label(side, text="STATUS", font=self._f(8, "bold"),
                 fg=self.MUTED, bg=self.SIDEBAR).pack(anchor="w", pady=(0, 6))
        cam_ok = bool(getattr(self.detector, "is_camera_open", True))
        self.cam_status_lbl = self._status_row(
            side, "Camera", "Live" if cam_ok else "Manual mode",
            self.GREEN if cam_ok else self.AMBER)
        self.db_status_lbl = self._status_row(
            side, "Database", "Connected" if self.db.is_connected else "Offline mode",
            self.GREEN if self.db.is_connected else self.AMBER)

        # Gesture cheat-sheet pinned to bottom
        guide = tk.Frame(side, bg=self.SURFACE, padx=12, pady=10,
                         highlightthickness=1, highlightbackground=self.BORDER)
        guide.pack(side="bottom", fill="x")
        tk.Label(guide, text="GESTURES", font=self._f(8, "bold"),
                 fg=self.TEAL, bg=self.SURFACE).pack(anchor="w", pady=(0, 4))
        for title, desc in (
            ("1 blink", "next option"),
            ("2 blinks", "select / confirm"),
            (f"Hold {LONG_BLINK_DURATION_SEC:.1f}s", "SOS alert"),
        ):
            row = tk.Frame(guide, bg=self.SURFACE)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=title, font=self._f(9, "bold"), fg=self.TEXT,
                     bg=self.SURFACE, width=9, anchor="w").pack(side="left")
            tk.Label(row, text=desc, font=self._f(9), fg=self.MUTED,
                     bg=self.SURFACE, anchor="w").pack(side="left")

    def _sidebar_divider(self, parent):
        tk.Frame(parent, bg=self.BORDER, height=1).pack(fill="x", pady=16)

    def _nav_item(self, parent, text, mode):
        row = tk.Frame(parent, bg=self.SIDEBAR, cursor="hand2")
        row.pack(fill="x", pady=2)
        bar = tk.Frame(row, bg=self.SIDEBAR, width=4)
        bar.pack(side="left", fill="y")
        lbl = tk.Label(row, text=text, font=self._f(11, "bold"), fg=self.MUTED,
                       bg=self.SIDEBAR, anchor="w", padx=12, pady=9)
        lbl.pack(side="left", fill="x", expand=True)
        for w in (row, bar, lbl):
            w.bind("<Button-1>", lambda e, m=mode: self.switch_mode(m))
        return {"row": row, "bar": bar, "lbl": lbl}

    def _refresh_nav(self):
        for mode, item in self.nav_items.items():
            active = (mode == self.current_mode)
            bg = self.SURFACE if active else self.SIDEBAR
            item["row"].configure(bg=bg)
            item["lbl"].configure(bg=bg, fg=self.TEXT if active else self.MUTED)
            item["bar"].configure(bg=self.TEAL if active else bg)

    def _status_row(self, parent, name, value, color):
        row = tk.Frame(parent, bg=self.SIDEBAR)
        row.pack(fill="x", pady=3)
        dot = tk.Canvas(row, width=12, height=12, bg=self.SIDEBAR, highlightthickness=0)
        dot.pack(side="left")
        dot.create_oval(2, 2, 10, 10, fill=color, outline="")
        tk.Label(row, text=name, font=self._f(10), fg=self.MUTED,
                 bg=self.SIDEBAR).pack(side="left", padx=(6, 0))
        val = tk.Label(row, text=value, font=self._f(10, "bold"), fg=color, bg=self.SIDEBAR)
        val.pack(side="right")
        return val

    # -------------------------------------------------------------------------
    # LAYOUT: RIGHT PANEL (camera + controls)
    # -------------------------------------------------------------------------

    def _build_right_panel(self):
        panel = tk.Frame(self.root, bg=self.BG, width=372, padx=0, pady=16)
        panel.pack(side="right", fill="y", padx=(0, 16))
        panel.pack_propagate(False)

        # Camera card
        cam_card = tk.Frame(panel, bg=self.SURFACE, padx=12, pady=12,
                            highlightthickness=1, highlightbackground=self.BORDER)
        cam_card.pack(fill="x")
        head = tk.Frame(cam_card, bg=self.SURFACE)
        head.pack(fill="x", pady=(0, 8))
        tk.Label(head, text="EYE TRACKER", font=self._f(9, "bold"),
                 fg=self.TEAL, bg=self.SURFACE).pack(side="left")
        tk.Label(head, text="EAR live view", font=self._f(9),
                 fg=self.MUTED, bg=self.SURFACE).pack(side="right")

        cam_holder = tk.Frame(cam_card, bg="#000000", width=324, height=243)
        cam_holder.pack()
        cam_holder.pack_propagate(False)
        self.cam_display = tk.Label(cam_holder, bg="#000000")
        self.cam_display.pack(fill="both", expand=True)

        # Sensitivity card
        sens = tk.Frame(panel, bg=self.SURFACE, padx=14, pady=12,
                        highlightthickness=1, highlightbackground=self.BORDER)
        sens.pack(fill="x", pady=(12, 0))
        sens_head = tk.Frame(sens, bg=self.SURFACE)
        sens_head.pack(fill="x")
        tk.Label(sens_head, text="BLINK SENSITIVITY", font=self._f(9, "bold"),
                 fg=self.TEAL, bg=self.SURFACE).pack(side="left")
        self.ear_val_lbl = tk.Label(sens_head, text=f"{self.detector.ear_threshold:.2f}",
                                    font=self._f(13, "bold"), fg=self.AMBER, bg=self.SURFACE)
        self.ear_val_lbl.pack(side="right")

        self.ear_slider = ttk.Scale(
            sens, from_=0.10, to=0.35, value=self.detector.ear_threshold,
            command=self._on_ear_slider_change, style="Voice.Horizontal.TScale",
        )
        self.ear_slider.pack(fill="x", pady=(10, 2))
        scale_row = tk.Frame(sens, bg=self.SURFACE)
        scale_row.pack(fill="x")
        tk.Label(scale_row, text="more sensitive", font=self._f(8),
                 fg=self.MUTED, bg=self.SURFACE).pack(side="left")
        tk.Label(scale_row, text="less sensitive", font=self._f(8),
                 fg=self.MUTED, bg=self.SURFACE).pack(side="right")

        # Auto-scan switch
        scan_row = tk.Frame(sens, bg=self.SURFACE)
        scan_row.pack(fill="x", pady=(12, 0))
        tk.Label(scan_row, text="Auto-scan highlight", font=self._f(10),
                 fg=self.TEXT, bg=self.SURFACE).pack(side="left")
        self.auto_scan_var = tk.BooleanVar(value=True)
        self.scan_switch = tk.Label(scan_row, text="ON", font=self._f(9, "bold"),
                                    width=5, pady=3, cursor="hand2")
        self.scan_switch.pack(side="right")
        self.scan_switch.bind("<Button-1>", self._flip_auto_scan)
        self._paint_scan_switch()

        # Manual test controls
        test = tk.Frame(panel, bg=self.SURFACE, padx=14, pady=12,
                        highlightthickness=1, highlightbackground=self.BORDER)
        test.pack(fill="x", pady=(12, 0))
        tk.Label(test, text="TEST CONTROLS", font=self._f(9, "bold"),
                 fg=self.TEAL, bg=self.SURFACE).pack(anchor="w", pady=(0, 8))
        row = tk.Frame(test, bg=self.SURFACE)
        row.pack(fill="x")
        for col, (txt, gesture, bg, hv) in enumerate((
            ("Next\nSpace", "SINGLE_BLINK", self.CARD, self.BORDER),
            ("Select\nD", "DOUBLE_BLINK", self.TEAL_DARK, "#14958a"),
            ("SOS\nE", "LONG_BLINK", "#9f1239", self.CORAL),
        )):
            b = self._pill(row, txt, lambda g=gesture: self.handle_blink_event(g),
                           bg=bg, fg=self.TEXT, hover=hv, font=self._f(9, "bold"), pady=7)
            b.grid(row=0, column=col, sticky="nsew", padx=3)
            row.grid_columnconfigure(col, weight=1)

    def _paint_scan_switch(self):
        on = self.auto_scan_var.get()
        self.scan_switch.configure(
            text="ON" if on else "OFF",
            bg=self.TEAL if on else self.CARD,
            fg=self.ON_TEAL if on else self.MUTED,
        )

    def _flip_auto_scan(self, event=None):
        self.auto_scan_var.set(not self.auto_scan_var.get())
        self._toggle_auto_scan()

    # -------------------------------------------------------------------------
    # LAYOUT: STAGE (centre)
    # -------------------------------------------------------------------------

    def _build_stage(self):
        stage = tk.Frame(self.root, bg=self.BG, padx=18, pady=16)
        stage.pack(side="left", fill="both", expand=True)

        head = tk.Frame(stage, bg=self.BG)
        head.pack(fill="x")
        self.stage_title = tk.Label(head, text="Quick Phrases", font=self._f(20, "bold"),
                                    fg=self.TEXT, bg=self.BG)
        self.stage_title.pack(side="left")
        tk.Label(head, text="Tab to switch mode", font=self._f(9),
                 fg=self.MUTED, bg=self.BG).pack(side="right", pady=(8, 0))

        self.stage_sub = tk.Label(stage, text="Blink to move the highlight, double-blink to speak.",
                                  font=self._f(10), fg=self.MUTED, bg=self.BG, anchor="w")
        self.stage_sub.pack(fill="x", pady=(2, 8))

        # Auto-scan timer bar
        self.scan_bar = tk.Canvas(stage, height=6, bg=self.CARD, highlightthickness=0)
        self.scan_bar.pack(fill="x", pady=(0, 12))
        self.scan_fill = self.scan_bar.create_rectangle(0, 0, 0, 6, fill=self.TEAL, outline="")

        self.content_container = tk.Frame(stage, bg=self.BG)
        self.content_container.pack(fill="both", expand=True)

        self._render_grid_view()

    def _make_card(self, parent, base_bg, row, col, padx, pady):
        """Create a focusable card frame placed in the grid."""
        card = tk.Frame(parent, bg=base_bg, highlightthickness=3,
                        highlightbackground=base_bg, highlightcolor=base_bg)
        card.grid(row=row, column=col, padx=padx, pady=pady, sticky="nsew")
        parent.grid_rowconfigure(row, weight=1, uniform="vrow")
        parent.grid_columnconfigure(col, weight=1, uniform="vcol")
        return card

    def _render_grid_view(self):
        """Quick phrase cards (2 x 4)."""
        for widget in self.content_container.winfo_children():
            widget.destroy()

        self.grid_buttons = []
        grid = tk.Frame(self.content_container, bg=self.BG)
        grid.pack(fill="both", expand=True)

        cols = 2
        for idx, msg in enumerate(self.messages[:8]):
            r, c = divmod(idx, cols)
            cat = msg.get('category', 'General')
            cat_color = self._category_color(cat)

            card = self._make_card(grid, self.CARD, r, c, 6, 6)

            top = tk.Frame(card, bg=self.CARD)
            top.pack(fill="x", padx=14, pady=(10, 0))
            lbl_cat = tk.Label(top, text=cat.upper(), font=self._f(8, "bold"),
                               fg=cat_color, bg=self.CARD)
            lbl_cat.pack(side="left")
            lbl_num = tk.Label(top, text=str(idx + 1), font=self._f(10, "bold"),
                               fg=self.MUTED, bg=self.CARD)
            lbl_num.pack(side="right")

            lbl_text = tk.Label(card, text=msg['text'], font=self._f(17, "bold"),
                                fg=self.TEXT, bg=self.CARD, wraplength=260, justify="center")
            lbl_text.pack(expand=True, padx=14, pady=(4, 14))
            card.bind("<Configure>",
                      lambda e, l=lbl_text: l.configure(wraplength=max(120, e.width - 40)))

            self.grid_buttons.append({
                'frame': card,
                'text_lbl': lbl_text,
                'data': msg,
                'base_bg': self.CARD,
                'parts': [
                    (top, None, None), (lbl_text, self.TEXT, self.ON_TEAL),
                    (lbl_cat, cat_color, self.ON_TEAL), (lbl_num, self.MUTED, self.ON_TEAL),
                ],
            })

        self._update_highlight()

    def _render_speller_view(self):
        """Letter board (6 x 5)."""
        for widget in self.content_container.winfo_children():
            widget.destroy()

        self.speller_buttons = []
        board = tk.Frame(self.content_container, bg=self.BG)
        board.pack(fill="both", expand=True)

        cols = 6
        for idx, key in enumerate(self.speller_keys):
            r, c = divmod(idx, cols)

            base_bg = self.CARD
            key_fg = self.TEXT
            if key in ('SPEAK', 'SPACE'):
                base_bg = self.TEAL_DARK
            elif key in ('BACK', 'CLEAR'):
                base_bg = "#7f1d3a"

            card = self._make_card(board, base_bg, r, c, 4, 4)
            lbl = tk.Label(card, text=key, font=self._f(15 if len(key) == 1 else 11, "bold"),
                           fg=key_fg, bg=base_bg)
            lbl.pack(expand=True)

            self.speller_buttons.append({
                'frame': card,
                'key': key,
                'default_bg': base_bg,
                'base_bg': base_bg,
                'parts': [(lbl, key_fg, self.ON_TEAL)],
            })

        self._update_highlight()

    # -------------------------------------------------------------------------
    # NAVIGATION & SELECTION LOGIC
    # -------------------------------------------------------------------------

    def switch_mode(self, mode):
        """Switch between Quick Phrases and Letter Board."""
        self.current_mode = mode
        self.selected_index = 0
        self._refresh_nav()

        if mode == "GRID":
            self.stage_title.configure(text="Quick Phrases")
            self.stage_sub.configure(text="Blink to move the highlight, double-blink to speak.")
            self._render_grid_view()
        else:
            self.stage_title.configure(text="Letter Board")
            self.stage_sub.configure(text="Blink to move, double-blink to type. Choose SPEAK to say it aloud.")
            self._render_speller_view()
            if self.speller_text:
                self._set_output(self.speller_text, "typing")

    def _paint_item(self, item, focused):
        base = item['base_bg']
        bg = self.TEAL if focused else base
        edge = self.TEAL if focused else base
        item['frame'].configure(bg=bg, highlightbackground=edge, highlightcolor=edge)
        for widget, fg, focus_fg in item['parts']:
            if fg is None:  # plain container: background only
                widget.configure(bg=bg)
            else:
                widget.configure(bg=bg, fg=focus_fg if focused else fg)

    def _update_highlight(self):
        """Repaint the active mode so only the selected item is focused."""
        items = self.grid_buttons if self.current_mode == "GRID" else self.speller_buttons
        for idx, item in enumerate(items):
            self._paint_item(item, idx == self.selected_index)

    def advance_selection(self):
        """Move highlight to the next item."""
        items = self.grid_buttons if self.current_mode == "GRID" else self.speller_buttons
        if items:
            self.selected_index = (self.selected_index + 1) % len(items)
        self._update_highlight()

    def confirm_selection(self):
        """Confirm and trigger the highlighted phrase or letter."""
        if self.current_mode == "GRID":
            if 0 <= self.selected_index < len(self.grid_buttons):
                msg_data = self.grid_buttons[self.selected_index]['data']
                text = msg_data['text']

                self._set_output(text, "spoken")
                self.tts.speak(text)

                self.db.log_communication(
                    patient_id=self.active_patient_id,
                    message_id=msg_data['message_id'],
                    output_mode='TTS_and_Screen'
                )
        else:
            if 0 <= self.selected_index < len(self.speller_buttons):
                key = self.speller_buttons[self.selected_index]['key']

                if key == 'SPACE':
                    self.speller_text += " "
                elif key == 'BACK':
                    self.speller_text = self.speller_text[:-1]
                elif key == 'CLEAR':
                    self.speller_text = ""
                elif key == 'SPEAK':
                    if self.speller_text.strip():
                        text = self.speller_text.strip()
                        self._set_output(text, "spoken")
                        self.tts.speak(text)
                        self.db.log_communication(
                            patient_id=self.active_patient_id,
                            output_mode='TTS_Speller',
                            custom_text=text
                        )
                else:
                    self.speller_text += key

                if key != 'SPEAK':
                    if self.speller_text:
                        self._set_output(self.speller_text, "typing")
                    else:
                        self._set_output("Start typing...", "idle")

    def trigger_emergency(self):
        """Emergency alert (long blink)."""
        self._set_output("EMERGENCY / HELP NEEDED!", "sos")

        self.alert_banner.pack(fill="x", pady=(0, 8), before=self.speech_card)
        self.alert_active = True

        self.tts.speak("Emergency help needed immediately!")

        self.db.raise_emergency_alert(patient_id=self.active_patient_id)
        self.db.log_communication(
            patient_id=self.active_patient_id,
            message_id=7,  # Emergency message ID
            output_mode='LONG_BLINK_EMERGENCY'
        )

        self.root.after(6000, self._dismiss_alert_banner)

    def _dismiss_alert_banner(self):
        self.alert_banner.pack_forget()
        self.alert_active = False

    def handle_blink_event(self, gesture):
        """Dispatch gestures from the camera detector or the test controls."""
        if gesture == "SINGLE_BLINK":
            self.advance_selection()
        elif gesture == "DOUBLE_BLINK":
            self.confirm_selection()
        elif gesture == "LONG_BLINK":
            self.trigger_emergency()

    # -------------------------------------------------------------------------
    # CALLBACKS & SHORTCUTS
    # -------------------------------------------------------------------------

    def _on_patient_change(self, event):
        """Handle patient dropdown change."""
        selected_str = self.patient_var.get()
        try:
            patient_id = int(selected_str.split(":")[0])
            self.active_patient_id = patient_id
            calib = self.db.get_calibration_profile(patient_id)
            if calib:
                thresh = calib.get('EAR_threshold', 0.21)
                self.detector.set_ear_threshold(thresh)
                self.ear_slider.set(thresh)
                self.ear_val_lbl.configure(text=f"{thresh:.2f}")
            logger.info(f"Switched active patient to ID: {patient_id}")
        except Exception as e:
            logger.error(f"Error changing active patient: {e}")
        # Return keyboard focus to the window so Space/D/E shortcuts keep working
        self.root.focus_set()

    def _on_ear_slider_change(self, val):
        """Handle manual EAR threshold adjustment."""
        thresh = round(float(val), 2)
        self.ear_val_lbl.configure(text=f"{thresh:.2f}")
        self.detector.set_ear_threshold(thresh)
        self.db.update_calibration_profile(self.active_patient_id, thresh, 0.30)

    def _toggle_auto_scan(self):
        self.auto_scan_enabled = self.auto_scan_var.get()
        self.last_auto_scan_time = time.time()
        self._paint_scan_switch()

    def _bind_shortcuts(self):
        """Keyboard shortcuts for testing without a webcam."""
        self.root.bind("<space>", lambda e: self.handle_blink_event("SINGLE_BLINK"))
        self.root.bind("<d>", lambda e: self.handle_blink_event("DOUBLE_BLINK"))
        self.root.bind("<D>", lambda e: self.handle_blink_event("DOUBLE_BLINK"))
        self.root.bind("<e>", lambda e: self.handle_blink_event("LONG_BLINK"))
        self.root.bind("<E>", lambda e: self.handle_blink_event("LONG_BLINK"))
        self.root.bind("<Tab>", lambda e: (self.switch_mode("SPELLER" if self.current_mode == "GRID" else "GRID"), "break")[1])

    # -------------------------------------------------------------------------
    # MAIN LOOP
    # -------------------------------------------------------------------------

    def _update_scan_bar(self, elapsed):
        width = self.scan_bar.winfo_width()
        if self.auto_scan_enabled and AUTO_SCAN_INTERVAL_SEC > 0:
            frac = min(1.0, elapsed / AUTO_SCAN_INTERVAL_SEC)
        else:
            frac = 0.0
        self.scan_bar.coords(self.scan_fill, 0, 0, int(width * frac), 6)

    def update_loop(self):
        """Process a webcam frame, dispatch gestures, drive auto-scan."""
        frame, gesture = self.detector.process_frame()

        if frame is not None:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb_frame)
            img = img.resize((324, 243), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image=img)

            self.cam_display.configure(image=photo)
            self.cam_display.image = photo  # keep a reference

        if gesture:
            self.handle_blink_event(gesture)

        current_time = time.time()
        elapsed = current_time - self.last_auto_scan_time
        if self.auto_scan_enabled and elapsed >= AUTO_SCAN_INTERVAL_SEC:
            self.advance_selection()
            self.last_auto_scan_time = current_time
            elapsed = 0.0
        self._update_scan_bar(elapsed)

        self.root.after(33, self.update_loop)
