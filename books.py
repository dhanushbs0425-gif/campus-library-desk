"""
books.py - Book Catalogue UI & Modern Pure-Tkinter Design Helpers.

Provides:
- Consistent color palette, rounded-shape Canvas helpers, RoundedButton, and sorting
- BookCatalogueFrame for searching, filtering, sorting, and managing books
- BookFormDialog modal for validated book creation and updates
"""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, Iterable, Optional, Set

from database import BOOK_CATEGORIES, DatabaseManager, ValidationError


COLORS = {
    "navy": "#0F172A",
    "navy_light": "#1E293B",
    "navy_border": "#334155",
    "bg": "#F1F5F9",
    "card": "#FFFFFF",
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
    "text": "#0F172A",
    "muted": "#64748B",
    "row_alt": "#F8FAFC",
}


def center_window(win: tk.Toplevel, width: int, height: int) -> None:
    """Center a Toplevel dialog relative to the screen."""
    win.update_idletasks()
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    x = max(0, (screen_w - width) // 2)
    y = max(0, (screen_h - height) // 2)
    win.geometry(f"{width}x{height}+{x}+{y}")


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 10,
    **kwargs,
) -> int:
    """Draw a smooth rounded rectangle polygon on a Tkinter Canvas."""
    r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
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


class RoundedButton(tk.Canvas):
    """Custom rounded-corner flat button built on pure Tkinter Canvas."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        variant: str = "primary",
        width: Optional[int] = None,
        height: int = 34,
        radius: int = 9,
        parent_bg: Optional[str] = None,
    ) -> None:
        bg_surface = parent_bg or parent.cget("bg")
        calc_w = width or max(88, len(text) * 8 + 28)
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
            "secondary": ("#F1F5F9", "#E2E8F0", COLORS["text"], "#CBD5E1"),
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
    height = max(32, pady * 2 + 18)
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
        center_window(self, 470, 460)

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["navy"], padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text="✏️  Update Book Details" if self.is_edit else "📚  Add Book to Catalogue",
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

        footer = tk.Frame(body, bg=COLORS["card"])
        footer.pack(fill="x", pady=(8, 0))
        make_button(footer, "Cancel", self.destroy, variant="secondary").pack(side="right", padx=(8, 0))
        make_button(
            footer,
            "Save Changes" if self.is_edit else "Add Book",
            self._submit,
            variant="primary",
        ).pack(side="right")

        self.bind("<Escape>", lambda _: self.destroy())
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
    """Searchable, filterable, sortable book catalogue view."""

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
        self._avail_pills: Dict[str, tk.Button] = {}

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        toolbar_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        toolbar_card.pack(fill="x", pady=(0, 14))

        left_tools = tk.Frame(toolbar_card, bg=COLORS["card"])
        left_tools.pack(side="left", fill="x", expand=True)

        tk.Label(
            left_tools,
            text="🔍",
            font=("Segoe UI Emoji", 11),
            fg=COLORS["muted"],
            bg=COLORS["card"],
        ).pack(side="left", padx=(0, 6))

        self.search_entry = ttk.Entry(left_tools, textvariable=self.search_var, font=("Segoe UI", 10), width=26)
        self.search_entry.pack(side="left", padx=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda _: self.refresh_data())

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

        # Segmented availability pills
        pill_box = tk.Frame(left_tools, bg=COLORS["bg"], padx=3, pady=3)
        pill_box.pack(side="left", padx=(0, 10))
        for opt in ("All", "Available", "Unavailable"):
            pill = tk.Button(
                pill_box,
                text=opt,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                bd=0,
                padx=10,
                pady=4,
                cursor="hand2",
                command=lambda o=opt: self._set_avail_filter(o),
            )
            pill.pack(side="left", padx=1)
            self._avail_pills[opt] = pill

        make_button(left_tools, "Reset", self._clear_search, variant="secondary", padx=10, pady=5).pack(
            side="left"
        )

        if self.role == "Librarian":
            right_tools = tk.Frame(toolbar_card, bg=COLORS["card"])
            right_tools.pack(side="right")

            if self.on_issue_shortcut is not None:
                make_button(
                    right_tools, "Issue Selected", self._issue_selected, variant="success", padx=12, pady=6
                ).pack(side="left", padx=(0, 6))
            make_button(
                right_tools, "+ Add Book", self._open_add_dialog, variant="primary", padx=12, pady=6
            ).pack(side="left", padx=(0, 6))
            make_button(
                right_tools, "Edit", self._open_edit_dialog, variant="secondary", padx=12, pady=6
            ).pack(side="left", padx=(0, 6))
            make_button(
                right_tools, "Delete", self._delete_selected, variant="danger_soft", padx=12, pady=6
            ).pack(side="left")

        table_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        table_card.pack(fill="both", expand=True)

        columns = ("book_code", "title", "author", "category", "total_copies", "available_copies", "status")
        table_container = tk.Frame(table_card, bg=COLORS["card"])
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
        self.tree.bind("<Double-1>", self._on_double_click)

        self.summary_label = tk.Label(
            table_card,
            text="",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.summary_label.pack(fill="x", pady=(10, 0))
        self._update_avail_pills()

    def _set_avail_filter(self, opt: str) -> None:
        self.filter_var.set(opt)
        self._update_avail_pills()
        self.refresh_data()

    def _update_avail_pills(self) -> None:
        active = self.filter_var.get()
        for opt, btn in self._avail_pills.items():
            if opt == active:
                btn.config(bg=COLORS["primary"], fg="#FFFFFF")
            else:
                btn.config(bg=COLORS["bg"], fg=COLORS["secondary"])

    def focus_search(self) -> None:
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)

    def _clear_search(self) -> None:
        self.search_var.set("")
        self.category_var.set("All Categories")
        self._set_avail_filter("All")

    def refresh_data(self) -> None:
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)
        self._row_book_map.clear()

        books = self.db.search_books(
            query=self.search_var.get(),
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

        hint = "Double-click a book to edit" if self.role == "Librarian" else "Double-click a book for details"
        self.summary_label.config(
            text=(
                f"Showing {len(books)} book title(s)  •  {total_avail} available copies  •  "
                f"Click any column header to sort  •  {hint}"
            )
        )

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
            messagebox.showinfo("No Selection", "Please select a book from the table to edit.", parent=self)
            return
        BookFormDialog(self, self.db, on_saved=self._handle_saved, book=book)

    def _delete_selected(self) -> None:
        book = self._get_selected_book()
        if not book:
            messagebox.showinfo("No Selection", "Please select a book from the table to delete.", parent=self)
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
        if not book:
            messagebox.showinfo("No Selection", "Please select an available book to issue.", parent=self)
            return
        if book["available_copies"] <= 0:
            messagebox.showwarning("Unavailable", "Selected book currently has 0 available copies.", parent=self)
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
