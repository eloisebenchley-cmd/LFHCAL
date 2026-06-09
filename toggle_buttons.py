

import tkinter as tk
from tkinter import ttk


# ── Colours ───────────────────────────────────────────────────────────────
_OFF_BG   = "#e0e0e0"
_OFF_FG   = "#222222"
_ON_BG    = "#4caf50"
_ON_FG    = "#ffffff"
_FONT     = "Helvetica 9 bold"


class ToggleButton:
    

    def __init__(self, parent, label="Option", on_change=None):
        self._label     = label
        self._on_change = on_change
        self.state      = tk.BooleanVar(value=False)

        # tk.Label respects bg/fg on all platforms; bind click manually.
        self.button = tk.Label(
            parent,
            text    = self._display_text(False),
            font    = _FONT,
            bg      = _OFF_BG,
            fg      = _OFF_FG,
            relief  = "raised",
            bd      = 2,
            padx    = 8,
            pady    = 3,
            cursor  = "hand2",
        )
        self.button.bind("<Button-1>", lambda e: self._toggle())

    # ── public API ────────────────────────────────────────────────────────

    def get(self) -> bool:
        """Return the current boolean value."""
        return self.state.get()

    def set(self, value: bool):
        """Set the state programmatically and update the button appearance."""
        self.state.set(value)
        self._refresh()

    # ── grid / pack / place pass-throughs ─────────────────────────────────

    def grid(self, **kwargs):
        self.button.grid(**kwargs)
        return self

    def pack(self, **kwargs):
        self.button.pack(**kwargs)
        return self

    def place(self, **kwargs):
        self.button.place(**kwargs)
        return self

    # ── internals ─────────────────────────────────────────────────────────

    def _toggle(self):
        self.state.set(not self.state.get())
        self._refresh()
        if self._on_change:
            self._on_change(self.state.get())

    def _refresh(self):
        on = self.state.get()
        self.button.config(
            text    = self._display_text(on),
            bg      = _ON_BG    if on else _OFF_BG,
            fg      = _ON_FG    if on else _OFF_FG,
            relief  = "sunken"  if on else "raised",
        )

    def _display_text(self, on: bool) -> str:
        # Shows label + ON/OFF indicator
        return f"{self._label}  ✔" if on else f"{self._label}  ✗"



def make_toggle_button(parent, label="Option", row=0, column=0,
                       padx=4, pady=4, sticky="ew",
                       on_change=None) -> tuple:
    
    tb = ToggleButton(parent, label=label, on_change=on_change)
    tb.grid(row=row, column=column, padx=padx, pady=pady, sticky=sticky)
    return tb, tb.state

