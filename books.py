"""
books.py - High-Level Pure-Tkinter Design System & Book Catalogue UI.

Provides:
- Refined Slate/Navy color palette and crisp Canvas vector icons
- RoundedCard (elevated rounded containers with subtle drop shadow)
- RoundedButton, ModernEntry (focus ring + placeholder), SegmentedControl
- BookCatalogueFrame with live search, category/availability pills, sortable
  Treeview, and an interactive Book Quick-Inspector bar
- BookFormDialog modal for adding/editing books
"""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, Iterable, Optional, Sequence, Set

from database import BOOK_CATEGORIES, DatabaseManager, ValidationError


COLORS = {
    "navy": "#0F172A",
    "navy_deep": "#090F1D",
    "navy_light": "#1E293B",
    "navy_hover": "#283548",
    "navy_border": "#334155",
    "bg": "#F1F5F9",
    "card": "#FFFFFF",
    "card_shadow": "#E2E8F0",
    "border": "#E2E8F0",
    "input_border": "#CBD5E1",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "primary_soft": "#EFF6FF",
    "secondary": "#475569",
    "secondary_hover": "#334155",
    "success": "#059669",
    "success_hover": "#047857",
    "success_bg": "#ECFDF5",
    "warning": "#D97706",
    "warning_bg": "#FFFBEB",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "danger_bg": "#FEF2F2",
    "purple": "#7C3AED",
    "purple_bg": "#F5F3FF",
    "text": "#0F172A",
    "muted": "#64748B",
    "row_alt": "#F8FAFC",
}


def center_window(win: tk.Toplevel, width: int, height: int) -> None:
    """Center a Toplevel dialog, expanding if natural widget height exceeds height."""
    win.update_idletasks()
    final_w = max(width, win.winfo_reqwidth())
    final_h = max(height, win.winfo_reqheight() + 6)
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    x = max(0, (screen_w - final_w) // 2)
    y = max(0, (screen_h - final_h) // 2)
    win.geometry(f"{final_w}x{final_h}+{x}+{y}")


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 12,
    **kwargs,
) -> int:
    """Draw a smooth rounded rectangle polygon on a Tkinter Canvas."""
    r = min(radius, max(1.0, (x2 - x1) / 2), max(1.0, (y2 - y1) / 2))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def draw_vector_icon(
    canvas: tk.Canvas,
    kind: str,
    fg: str,
    size: int = 20,
    offset_x: int = 0,
    offset_y: int = 0,
) -> None:
    """Draw crisp geometric vector icons on a Canvas without external images."""
    s = size / 20.0
    ox, oy = offset_x, offset_y

    def p(x: float, y: float):
        return ox + x * s, oy + y * s

    if kind == "book":
        canvas.create_rectangle(*p(3, 3), *p(10, 17), outline=fg, width=1.8)
        canvas.create_rectangle(*p(10, 3), *p(17, 17), outline=fg, width=1.8)
        canvas.create_line(*p(5, 7), *p(8, 7), fill=fg, width=1.4)
        canvas.create_line(*p(12, 7), *p(15, 7), fill=fg, width=1.4)
    elif kind == "check":
        canvas.create_oval(*p(2, 2), *p(18, 18), outline=fg, width=1.8)
        canvas.create_line(*p(6, 10), *p(9, 13), *p(14, 7), fill=fg, width=2.0, capstyle="round", joinstyle="round")
    elif kind == "swap":
        canvas.create_line(*p(4, 7), *p(16, 7), fill=fg, width=1.8, capstyle="round")
        canvas.create_line(*p(13, 4), *p(16, 7), *p(13, 10), fill=fg, width=1.8, capstyle="round")
        canvas.create_line(*p(16, 13), *p(4, 13), fill=fg, width=1.8, capstyle="round")
        canvas.create_line(*p(7, 10), *p(4, 13), *p(7, 16), fill=fg, width=1.8, capstyle="round")
    elif kind == "users":
        canvas.create_oval(*p(5, 3), *p(11, 9), outline=fg, width=1.8)
        canvas.create_arc(*p(2, 11), *p(14, 20), start=0, extent=180, style="arc", outline=fg, width=1.8)
        canvas.create_oval(*p(12, 5), *p(16, 9), outline=fg, width=1.6)
        canvas.create_arc(*p(12, 11), *p(18, 19), start=0, extent=140, style="arc", outline=fg, width=1.6)
    elif kind == "clock":
        canvas.create_oval(*p(2, 2), *p(18, 18), outline=fg, width=1.8)
        canvas.create_line(*p(10, 5), *p(10, 10), *p(14, 12), fill=fg, width=1.8, capstyle="round")
    elif kind == "alert":
        canvas.create_polygon(*p(10, 2), *p(18, 17), *p(2, 17), outline=fg, fill="", width=1.8, joinstyle="round")
        canvas.create_line(*p(10, 7), *p(10, 12), fill=fg, width=1.8, capstyle="round")
        canvas.create_oval(*p(9.2, 14), *p(10.8, 15.6), fill=fg, outline="")
    elif kind == "dashboard":
        canvas.create_rectangle(*p(3, 3), *p(9, 10), outline=fg, width=1.7)
        canvas.create_rectangle(*p(11, 3), *p(17, 7), outline=fg, width=1.7)
        canvas.create_rectangle(*p(11, 9), *p(17, 17), outline=fg, width=1.7)
        canvas.create_rectangle(*p(3, 12), *p(9, 17), outline=fg, width=1.7)
    elif kind == "search":
        canvas.create_oval(*p(3, 3), *p(13, 13), outline=fg, width=1.8)
        canvas.create_line(*p(12, 12), *p(17, 17), fill=fg, width=2.0, capstyle="round")
    elif kind == "shield":
        canvas.create_polygon(
            *p(10, 2), *p(17, 5), *p(16, 12), *p(10, 18), *p(4, 12), *p(3, 5),
            outline=fg, fill="", width=1.8, joinstyle="round",
        )
        canvas.create_line(*p(7, 10), *p(9.5, 12.5), *p(13.5, 7.5), fill=fg, width=1.8, capstyle="round")


class RoundedCard(tk.Frame):
    """Elevated container drawing true rounded corners and soft drop shadow behind .body."""

    def __init__(
        self,
        parent: tk.Misc,
        parent_bg: Optional[str] = None,
        card_bg: str = COLORS["card"],
        border_color: str = COLORS["border"],
        radius: int = 14,
        padx: int = 18,
        pady: int = 15,
        accent_color: Optional[str] = None,
        shadow: bool = True,
    ) -> None:
        outer_bg = parent_bg or parent.cget("bg")
        super().__init__(parent, bg=outer_bg)
        self._card_bg = card_bg
        self._border_color = border_color
        self._radius = radius
        self._accent_color = accent_color
        self._shadow = shadow
        self._border_width = 1
        self._last_dims = (0, 0)

        self._canvas = tk.Canvas(self, bg=outer_bg, highlightthickness=0, bd=0)
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)

        self.body = tk.Frame(self, bg=card_bg)
        self.body.pack(fill="both", expand=True, padx=padx, pady=(pady + (4 if accent_color else 0), pady))

        self.bind("<Configure>", self._redraw)

    def set_border(self, color: str, width: int = 1) -> None:
        self._border_color = color
        self._border_width = width
        self._redraw(force=True)

    def _redraw(self, _event: Optional[tk.Event] = None, force: bool = False) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10 or h < 10:
            return
        if not force and (w, h) == self._last_dims:
            return
        self._last_dims = (w, h)
        self._canvas.delete("all")

        # Subtle bottom-right drop shadow
        if self._shadow:
            draw_rounded_rect(
                self._canvas, 3, 4, w - 1, h - 1,
                radius=self._radius, fill=COLORS["card_shadow"], outline="",
            )

        pad_r = 3 if self._shadow else 1
        pad_b = 4 if self._shadow else 1
        draw_rounded_rect(
            self._canvas, 1, 1, w - pad_r, h - pad_b,
            radius=self._radius,
            fill=self._card_bg,
            outline=self._border_color,
            width=self._border_width,
        )

        if self._accent_color:
            # Crisp colored top accent bar inset cleanly inside top corners
            draw_rounded_rect(
                self._canvas,
                14, 2, w - pad_r - 13, 6,
                radius=2,
                fill=self._accent_color,
                outline="",
            )


class RoundedButton(tk.Canvas):
    """Custom rounded-corner button built on pure Tkinter Canvas."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        variant: str = "primary",
        width: Optional[int] = None,
        height: int = 36,
        radius: int = 9,
        parent_bg: Optional[str] = None,
    ) -> None:
        bg_surface = parent_bg or parent.cget("bg")
        calc_w = width or max(88, len(text) * 8 + 30)
        super().__init__(
            parent,
            width=calc_w,
            height=height,
            bg=bg_surface,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._text = text
        self._command = command
        self._height = height
        self._width = calc_w
        self._radius = radius
        self._disabled = False

        palette = {
            "primary": (COLORS["primary"], COLORS["primary_hover"], "#FFFFFF", COLORS["primary"]),
            "secondary": ("#F8FAFC", "#E2E8F0", COLORS["text"], "#CBD5E1"),
            "danger": (COLORS["danger"], COLORS["danger_hover"], "#FFFFFF", COLORS["danger"]),
            "danger_soft": (COLORS["danger_bg"], COLORS["danger"], COLORS["danger"], "#FECACA"),
            "success": (COLORS["success"], COLORS["success_hover"], "#FFFFFF", COLORS["success"]),
        }
        self._bg, self._hover_bg, self._fg, self._outline = palette.get(variant, palette["primary"])
        self._hover_fg = "#FFFFFF" if variant == "danger_soft" else self._fg

        self._shape_id = draw_rounded_rect(
            self, 1, 1, self._width - 1, self._height - 1, radius=self._radius,
            fill=self._bg, outline=self._outline, width=1,
        )
        self._text_id = self.create_text(
            self._width / 2, self._height / 2,
            text=self._text,
            fill=self._fg,
            font=("Segoe UI", 9, "bold"),
        )

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _event: tk.Event) -> None:
        if not self._disabled:
            self.itemconfig(self._shape_id, fill=self._hover_bg)
            self.itemconfig(self._text_id, fill=self._hover_fg)

    def _on_leave(self, _event: tk.Event) -> None:
        if not self._disabled:
            self.itemconfig(self._shape_id, fill=self._bg)
            self.itemconfig(self._text_id, fill=self._fg)

    def _on_click(self, _event: tk.Event) -> None:
        if not self._disabled and self._command:
            self._command()

    def set_disabled(self, disabled: bool) -> None:
        self._disabled = disabled
        if disabled:
            self.itemconfig(self._shape_id, fill="#CBD5E1", outline="#CBD5E1")
            self.itemconfig(self._text_id, fill="#64748B")
            self.config(cursor="arrow")
        else:
            self.itemconfig(self._shape_id, fill=self._bg, outline=self._outline)
            self.itemconfig(self._text_id, fill=self._fg)
            self.config(cursor="hand2")


class ModernEntry(tk.Frame):
    """Modern rounded-feel input box with focus ring, icon, and placeholder text."""

    def __init__(
        self,
        parent: tk.Misc,
        textvariable: tk.StringVar,
        placeholder: str = "",
        show_char: str = "",
        icon: Optional[str] = None,
        width: int = 24,
        on_change: Optional[Callable[[], None]] = None,
        on_return: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["card"],
            highlightbackground=COLORS["input_border"],
            highlightthickness=1,
        )
        self.textvariable = textvariable
        self.placeholder = placeholder
        self.show_char = show_char
        self._showing_placeholder = False
        self._on_change = on_change

        if icon:
            ic = tk.Canvas(self, width=22, height=22, bg=COLORS["card"], highlightthickness=0)
            ic.pack(side="left", padx=(10, 2))
            draw_vector_icon(ic, icon, COLORS["muted"], size=16, offset_x=3, offset_y=3)

        self.entry = tk.Entry(
            self,
            textvariable=self.textvariable,
            font=("Segoe UI", 10),
            bg=COLORS["card"],
            fg=COLORS["text"],
            relief="flat",
            bd=0,
            width=width,
            show=show_char,
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(10 if not icon else 4, 10), pady=8)

        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        if on_change:
            self.entry.bind("<KeyRelease>", lambda _: self._handle_key())
        if on_return:
            self.entry.bind("<Return>", lambda _: on_return())

        self._apply_placeholder()

    def _handle_key(self) -> None:
        if self._on_change and not self._showing_placeholder:
            self._on_change()

    def _apply_placeholder(self) -> None:
        if self.placeholder and not self.textvariable.get():
            self._showing_placeholder = True
            self.entry.config(fg="#94A3B8", show="")
            self.textvariable.set(self.placeholder)

    def _on_focus_in(self, _event: tk.Event) -> None:
        self.config(highlightbackground=COLORS["primary"], highlightthickness=2)
        if self._showing_placeholder:
            self._showing_placeholder = False
            self.textvariable.set("")
            self.entry.config(fg=COLORS["text"], show=self.show_char)

    def _on_focus_out(self, _event: tk.Event) -> None:
        self.config(highlightbackground=COLORS["input_border"], highlightthickness=1)
        self._apply_placeholder()

    def get_value(self) -> str:
        val = self.textvariable.get()
        if self._showing_placeholder and val == self.placeholder:
            return ""
        return val

    def set_value(self, text: str) -> None:
        self._showing_placeholder = False
        self.textvariable.set(text)
        self.entry.config(fg=COLORS["text"], show=self.show_char)
        if not text and self.focus_get() != self.entry:
            self._apply_placeholder()

    def clear(self) -> None:
        self._showing_placeholder = False
        self.textvariable.set("")
        self.entry.config(fg=COLORS["text"], show=self.show_char)
        if self.focus_get() != self.entry:
            self._apply_placeholder()

    def set_mask(self, masked: bool) -> None:
        self.show_char = "•" if masked else ""
        if not self._showing_placeholder:
            self.entry.config(show=self.show_char)

    def set_disabled(self, disabled: bool) -> None:
        self.entry.config(state="disabled" if disabled else "normal")
        self.config(bg="#F8FAFC" if disabled else COLORS["card"])


class SegmentedControl(tk.Frame):
    """Sleek pill-style segmented filter control."""

    def __init__(
        self,
        parent: tk.Misc,
        options: Sequence[str],
        initial: str,
        on_change: Callable[[str], None],
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=3,
            pady=3,
        )
        self.current = initial
        self.on_change = on_change
        self.buttons: Dict[str, tk.Button] = {}

        for opt in options:
            btn = tk.Button(
                self,
                text=opt,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                bd=0,
                padx=11,
                pady=5,
                cursor="hand2",
                command=lambda o=opt: self.select(o),
            )
            btn.pack(side="left", padx=1)
            self.buttons[opt] = btn

        self._refresh_styles()

    def select(self, option: str, trigger: bool = True) -> None:
        self.current = option
        self._refresh_styles()
        if trigger:
            self.on_change(option)

    def _refresh_styles(self) -> None:
        for opt, btn in self.buttons.items():
            if opt == self.current:
                btn.config(bg=COLORS["primary"], fg="#FFFFFF")
            else:
                btn.config(bg=COLORS["bg"], fg=COLORS["secondary"])


def make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    variant: str = "primary",
    padx: int = 14,
    pady: int = 7,
) -> RoundedButton:
    """Create a modern rounded desktop button matching the caller's background."""
    width = max(78, len(text) * 8 + padx * 2)
    height = max(34, pady * 2 + 18)
    return RoundedButton(
        parent,
        text=text,
        command=command,
        variant=variant,
        width=width,
        height=height,
    )


def enable_treeview_sorting(
    tree: ttk.Treeview,
    column_labels: Dict[str, str],
    numeric_cols: Optional[Iterable[str]] = None,
) -> None:
    """Enable click-to-sort on Treeview column headers with ▲/▼ indicators."""
    numeric_set: Set[str] = set(numeric_cols or ())
    sort_state: Dict[str, Any] = {"col": None, "desc": False}

    def _parse_sort_key(col_name: str, raw_val: str):
        text = str(raw_val).strip()
        if col_name in numeric_set:
            cleaned = text.lstrip("#₹").split("/")[0].strip()
            try:
                return (0, float(cleaned))
            except ValueError:
                return (1, text.lower())
        return (0, text.lower())

    def _sort_by(col_name: str) -> None:
        desc = not sort_state["desc"] if sort_state["col"] == col_name else False
        sort_state["col"] = col_name
        sort_state["desc"] = desc

        items = [(_parse_sort_key(col_name, tree.set(iid, col_name)), iid) for iid in tree.get_children("")]
        items.sort(key=lambda pair: pair[0], reverse=desc)

        for idx, (_, iid) in enumerate(items):
            tree.move(iid, "", idx)

        for key, base_label in column_labels.items():
            suffix = ("  ▼" if desc else "  ▲") if key == col_name else ""
            tree.heading(key, text=f"{base_label}{suffix}")

    for col_key in column_labels:
        tree.heading(col_key, command=lambda c=col_key: _sort_by(c))


class BookFormDialog(tk.Toplevel):
    """Modal dialog for adding a new book or editing an existing book."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        on_saved: Callable[[str], None],
        book: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.on_saved = on_saved
        self.book = book
        self.is_edit = book is not None

        self.title("Edit Book" if self.is_edit else "Add New Book")
        self.configure(bg=COLORS["card"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.code_var = tk.StringVar(value=book["book_code"] if book else "")
        self.title_var = tk.StringVar(value=book["title"] if book else "")
        self.author_var = tk.StringVar(value=book["author"] if book else "")
        self.category_var = tk.StringVar(value=book["category"] if book else "Computer Science")
        self.copies_var = tk.StringVar(value=str(book["total_copies"]) if book else "3")

        self._build_ui()
        center_window(self, 470, 475)

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["navy"], padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Update Book Details" if self.is_edit else "Add Book to Catalogue",
            font=("Segoe UI", 13, "bold"),
            fg="#FFFFFF",
            bg=COLORS["navy"],
        ).pack(anchor="w")

        body = tk.Frame(self, bg=COLORS["card"], padx=24, pady=20)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text="Book ID (leave blank to auto-generate)" if not self.is_edit else "Book ID",
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(anchor="w", pady=(0, 4))
        code_entry = ttk.Entry(body, textvariable=self.code_var, font=("Segoe UI", 10))
        code_entry.pack(fill="x", pady=(0, 12))
        if self.is_edit:
            code_entry.config(state="readonly")

        tk.Label(
            body, text="Book Title *", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).pack(anchor="w", pady=(0, 4))
        title_entry = ttk.Entry(body, textvariable=self.title_var, font=("Segoe UI", 10))
        title_entry.pack(fill="x", pady=(0, 12))

        tk.Label(
            body, text="Author *", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).pack(anchor="w", pady=(0, 4))
        ttk.Entry(body, textvariable=self.author_var, font=("Segoe UI", 10)).pack(fill="x", pady=(0, 12))

        row = tk.Frame(body, bg=COLORS["card"])
        row.pack(fill="x", pady=(0, 18))
        row.grid_columnconfigure(0, weight=3)
        row.grid_columnconfigure(1, weight=2)

        left_col = tk.Frame(row, bg=COLORS["card"])
        left_col.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        tk.Label(
            left_col, text="Category", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).pack(anchor="w", pady=(0, 4))
        ttk.Combobox(
            left_col,
            textvariable=self.category_var,
            values=BOOK_CATEGORIES,
            font=("Segoe UI", 10),
        ).pack(fill="x")

        right_col = tk.Frame(row, bg=COLORS["card"])
        right_col.grid(row=0, column=1, sticky="ew")
        tk.Label(
            right_col, text="Total Copies *", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).pack(anchor="w", pady=(0, 4))
        ttk.Spinbox(
            right_col,
            from_=1,
            to=500,
            textvariable=self.copies_var,
            font=("Segoe UI", 10),
        ).pack(fill="x")

        footer_wrap = tk.Frame(self, bg=COLORS["row_alt"], padx=24, pady=14)
        footer_wrap.pack(side="bottom", fill="x")
        tk.Frame(self, bg=COLORS["border"], height=1).pack(side="bottom", fill="x")

        make_button(footer_wrap, "Cancel", self.destroy, variant="secondary").pack(side="right", padx=(8, 0))
        make_button(
            footer_wrap,
            "Save Changes" if self.is_edit else "Add Book",
            self._submit,
            variant="primary",
        ).pack(side="right")

        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self._submit())
        title_entry.focus_set()

    def _submit(self) -> None:
        try:
            copies = int(self.copies_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid Input", "Total copies must be a valid whole number.", parent=self)
            return

        try:
            if self.is_edit and self.book:
                self.db.update_book(
                    book_id=self.book["id"],
                    title=self.title_var.get(),
                    author=self.author_var.get(),
                    total_copies=copies,
                    category=self.category_var.get(),
                )
                msg = f"Updated '{self.title_var.get().strip()}' successfully."
            else:
                self.db.add_book(
                    title=self.title_var.get(),
                    author=self.author_var.get(),
                    total_copies=copies,
                    category=self.category_var.get(),
                    book_code=self.code_var.get(),
                )
                msg = f"Added '{self.title_var.get().strip()}' to catalogue."
        except ValidationError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return

        self.on_saved(msg)
        self.destroy()


class BookCatalogueFrame(tk.Frame):
    """Searchable, filterable, sortable book catalogue with quick inspector."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        role: str,
        on_issue_shortcut: Optional[Callable[[int], None]] = None,
        on_data_changed: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.role = role
        self.on_issue_shortcut = on_issue_shortcut
        self.on_data_changed = on_data_changed

        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value="All")
        self.category_var = tk.StringVar(value="All Categories")
        self._row_book_map: Dict[str, Dict[str, Any]] = {}

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        toolbar_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=18, pady=14)
        toolbar_card.pack(fill="x", pady=(0, 12))

        left_tools = tk.Frame(toolbar_card.body, bg=COLORS["card"])
        left_tools.pack(side="left", fill="x", expand=True)

        self.search_box = ModernEntry(
            left_tools,
            textvariable=self.search_var,
            placeholder="Search ID, title, author... (Ctrl+F)",
            icon="search",
            width=26,
            on_change=self.refresh_data,
        )
        self.search_box.pack(side="left", padx=(0, 10))

        self.category_box = ttk.Combobox(
            left_tools,
            textvariable=self.category_var,
            values=["All Categories"] + BOOK_CATEGORIES,
            state="readonly",
            width=18,
            font=("Segoe UI", 9),
        )
        self.category_box.pack(side="left", padx=(0, 10))
        self.category_box.bind("<<ComboboxSelected>>", lambda _: self.refresh_data())

        self.avail_seg = SegmentedControl(
            left_tools,
            options=("All", "Available", "Unavailable"),
            initial="All",
            on_change=self._on_avail_change,
        )
        self.avail_seg.pack(side="left", padx=(0, 10))

        make_button(left_tools, "Reset", self._clear_search, variant="secondary", padx=10, pady=5).pack(
            side="left"
        )

        if self.role == "Librarian":
            right_tools = tk.Frame(toolbar_card.body, bg=COLORS["card"])
            right_tools.pack(side="right")

            make_button(
                right_tools, "+ Add Book", self._open_add_dialog, variant="primary", padx=14, pady=6
            ).pack(side="left")

        # Main Table Card
        table_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=18, pady=14)
        table_card.pack(fill="both", expand=True, pady=(0, 12))

        columns = ("book_code", "title", "author", "category", "total_copies", "available_copies", "status")
        table_container = tk.Frame(table_card.body, bg=COLORS["card"])
        table_container.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(
            table_container,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        y_scroll = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=y_scroll.set)

        self.tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        headings = {
            "book_code": ("Book ID", 95, "center"),
            "title": ("Title", 290, "w"),
            "author": ("Author", 175, "w"),
            "category": ("Category", 145, "w"),
            "total_copies": ("Total Copies", 95, "center"),
            "available_copies": ("Available Copies", 120, "center"),
            "status": ("Availability Status", 130, "center"),
        }
        col_labels = {}
        for col, (label, width, anchor) in headings.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, minwidth=70)
            col_labels[col] = label

        enable_treeview_sorting(
            self.tree,
            col_labels,
            numeric_cols=("total_copies", "available_copies"),
        )

        self.tree.tag_configure("avail_even", background="#FFFFFF", foreground=COLORS["text"])
        self.tree.tag_configure("avail_odd", background=COLORS["row_alt"], foreground=COLORS["text"])
        self.tree.tag_configure("unavail", background="#FEF2F2", foreground=COLORS["danger"])
        self.tree.bind("<<TreeviewSelect>>", self._on_selection_change)
        self.tree.bind("<Double-1>", self._on_double_click)

        self.summary_label = tk.Label(
            table_card.body,
            text="",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.summary_label.pack(fill="x", pady=(10, 0))

        # Bottom Quick-Inspector Bar
        inspector_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=18, pady=12)
        inspector_card.pack(fill="x")

        self.inspector_title = tk.Label(
            inspector_card.body,
            text="Select a book row above to inspect details" + (" or perform quick actions." if self.role == "Librarian" else "."),
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.inspector_title.pack(side="left", fill="x", expand=True)

        if self.role == "Librarian":
            btn_grp = tk.Frame(inspector_card.body, bg=COLORS["card"])
            btn_grp.pack(side="right")

            self.btn_issue = make_button(
                btn_grp, "Issue Book", self._issue_selected, variant="success", padx=12, pady=5
            )
            if self.on_issue_shortcut is not None:
                self.btn_issue.pack(side="left", padx=(0, 6))
            self.btn_edit = make_button(
                btn_grp, "Edit", self._open_edit_dialog, variant="secondary", padx=12, pady=5
            )
            self.btn_edit.pack(side="left", padx=(0, 6))
            self.btn_delete = make_button(
                btn_grp, "Delete", self._delete_selected, variant="danger_soft", padx=12, pady=5
            )
            self.btn_delete.pack(side="left")

    def _on_avail_change(self, opt: str) -> None:
        self.filter_var.set(opt)
        self.refresh_data()

    def focus_search(self) -> None:
        self.search_box.entry.focus_set()
        self.search_box.entry.select_range(0, tk.END)

    def _clear_search(self) -> None:
        self.search_box.clear()
        self.category_var.set("All Categories")
        self.avail_seg.select("All", trigger=False)
        self.filter_var.set("All")
        self.refresh_data()

    def refresh_data(self) -> None:
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)
        self._row_book_map.clear()

        books = self.db.search_books(
            query=self.search_box.get_value(),
            availability_filter=self.filter_var.get(),
        )
        selected_cat = self.category_var.get()
        if selected_cat != "All Categories":
            books = [b for b in books if b["category"].lower() == selected_cat.lower()]

        total_avail = 0
        for idx, book in enumerate(books):
            total_avail += int(book["available_copies"])
            is_avail = book["available_copies"] > 0
            status_badge = "● Available" if is_avail else "● Unavailable"
            tag = ("avail_even" if idx % 2 == 0 else "avail_odd") if is_avail else "unavail"

            iid = self.tree.insert(
                "",
                "end",
                values=(
                    book["book_code"],
                    book["title"],
                    book["author"],
                    book["category"],
                    book["total_copies"],
                    book["available_copies"],
                    status_badge,
                ),
                tags=(tag,),
            )
            self._row_book_map[iid] = book

        self.summary_label.config(
            text=(
                f"Showing {len(books)} book title(s)  •  {total_avail} available copies  •  "
                f"Click any column header to sort"
            )
        )
        self._update_inspector(None)

    def _on_selection_change(self, _event: tk.Event) -> None:
        self._update_inspector(self._get_selected_book())

    def _update_inspector(self, book: Optional[Dict[str, Any]]) -> None:
        if not book:
            self.inspector_title.config(
                text="Select any book row above to inspect details" + (" or manage inventory." if self.role == "Librarian" else "."),
                fg=COLORS["muted"],
            )
            if self.role == "Librarian":
                self.btn_issue.set_disabled(True)
                self.btn_edit.set_disabled(True)
                self.btn_delete.set_disabled(True)
            return

        avail_txt = f"{book['available_copies']}/{book['total_copies']} available"
        self.inspector_title.config(
            text=f"[{book['book_code']}]  {book['title']}  —  {book['author']}  ({book['category']}  •  {avail_txt})",
            fg=COLORS["text"],
        )
        if self.role == "Librarian":
            self.btn_issue.set_disabled(book["available_copies"] <= 0)
            self.btn_edit.set_disabled(False)
            self.btn_delete.set_disabled(False)

    def _get_selected_book(self) -> Optional[Dict[str, Any]]:
        selected = self.tree.selection()
        if not selected:
            return None
        return self._row_book_map.get(selected[0])

    def _open_add_dialog(self) -> None:
        BookFormDialog(self, self.db, on_saved=self._handle_saved)

    def _open_edit_dialog(self) -> None:
        book = self._get_selected_book()
        if not book:
            return
        BookFormDialog(self, self.db, on_saved=self._handle_saved, book=book)

    def _delete_selected(self) -> None:
        book = self._get_selected_book()
        if not book:
            return
        confirmed = messagebox.askyesno(
            "Confirm Deletion",
            f"Are you sure you want to delete '{book['title']}' ({book['book_code']})?",
            parent=self,
        )
        if not confirmed:
            return
        try:
            self.db.delete_book(book["id"])
        except ValidationError as exc:
            messagebox.showerror("Cannot Delete Book", str(exc), parent=self)
            return
        self._handle_saved(f"Deleted '{book['title']}' from catalogue.")

    def _issue_selected(self) -> None:
        book = self._get_selected_book()
        if not book or book["available_copies"] <= 0:
            return
        if self.on_issue_shortcut:
            self.on_issue_shortcut(book["id"])

    def _on_double_click(self, _event: tk.Event) -> None:
        book = self._get_selected_book()
        if not book:
            return
        if self.role == "Librarian":
            self._open_edit_dialog()
        else:
            messagebox.showinfo(
                "Book Details",
                f"Book ID: {book['book_code']}\n"
                f"Title: {book['title']}\n"
                f"Author: {book['author']}\n"
                f"Category: {book['category']}\n"
                f"Available Copies: {book['available_copies']} of {book['total_copies']}\n"
                f"Status: {book['availability_status']}",
                parent=self,
            )

    def _handle_saved(self, toast_msg: str = "") -> None:
        self.refresh_data()
        if self.on_data_changed:
            self.on_data_changed(toast_msg)
