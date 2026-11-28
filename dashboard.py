"""
dashboard.py - High-Level Role-Based Workspaces & Dashboards.

Provides:
- Sidebar navigation shell with crisp vector Canvas icons, toast bar & shortcuts
- Interactive rounded KPI cards with hover border glow & vector icon badges
- Librarian & Student Overview dashboards + Registered Students directory
"""

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, Optional

from books import (
    BookCatalogueFrame,
    BookFormDialog,
    COLORS,
    ModernEntry,
    RoundedCard,
    center_window,
    draw_rounded_rect,
    draw_vector_icon,
    enable_treeview_sorting,
    make_button,
)
from database import (
    DatabaseManager,
    FINE_PER_OVERDUE_DAY,
    LOAN_DURATION_DAYS,
    MAX_ACTIVE_BOOKS,
    MAX_FINE_PER_BOOK,
    ValidationError,
)
from issue_return import IssueReturnFrame, StudentBorrowingsFrame, _format_status_badge


class AddStudentDialog(tk.Toplevel):
    """Modal dialog allowing a Librarian to register a new Student account."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        on_created: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.on_created = on_created

        self.title("Register New Student")
        self.configure(bg=COLORS["card"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.username_var = tk.StringVar()
        self.full_name_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.email_var = tk.StringVar()
        self.dept_var = tk.StringVar(value="MCA")

        self._build_ui()
        center_window(self, 455, 485)

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["navy"], padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Register Student Account",
            font=("Segoe UI", 13, "bold"),
            fg="#FFFFFF",
            bg=COLORS["navy"],
        ).pack(anchor="w")

        body = tk.Frame(self, bg=COLORS["card"], padx=24, pady=18)
        body.pack(fill="both", expand=True)

        fields = [
            ("Full Name *", self.full_name_var, False),
            ("Username *", self.username_var, False),
            ("Password * (min 6 chars)", self.password_var, True),
            ("Department / Course", self.dept_var, False),
            ("Email Address", self.email_var, False),
        ]
        first_entry: Optional[ttk.Entry] = None
        for label_text, var, is_pw in fields:
            tk.Label(
                body, text=label_text, font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
            ).pack(anchor="w", pady=(0, 3))
            entry = ttk.Entry(body, textvariable=var, font=("Segoe UI", 10), show="•" if is_pw else "")
            entry.pack(fill="x", pady=(0, 10))
            if first_entry is None:
                first_entry = entry

        footer_wrap = tk.Frame(self, bg=COLORS["row_alt"], padx=24, pady=14)
        footer_wrap.pack(side="bottom", fill="x")
        tk.Frame(self, bg=COLORS["border"], height=1).pack(side="bottom", fill="x")

        make_button(footer_wrap, "Cancel", self.destroy, variant="secondary").pack(side="right", padx=(8, 0))
        make_button(footer_wrap, "Register Student", self._submit, variant="primary").pack(side="right")

        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self._submit())
        if first_entry:
            first_entry.focus_set()

    def _submit(self) -> None:
        try:
            self.db.create_student(
                username=self.username_var.get(),
                password=self.password_var.get(),
                full_name=self.full_name_var.get(),
                email=self.email_var.get(),
                department=self.dept_var.get(),
            )
        except ValidationError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return

        self.on_created(f"Registered student '{self.full_name_var.get().strip()}' successfully.")
        self.destroy()


class StudentsDirectoryFrame(tk.Frame):
    """Librarian view for viewing registered students and adding new students."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        on_data_changed: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.on_data_changed = on_data_changed
        self.search_var = tk.StringVar()

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        toolbar_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=18, pady=14)
        toolbar_card.pack(fill="x", pady=(0, 12))

        self.search_box = ModernEntry(
            toolbar_card.body,
            textvariable=self.search_var,
            placeholder="Search by name, username, department... (Ctrl+F)",
            icon="search",
            width=34,
            on_change=self.refresh_data,
        )
        self.search_box.pack(side="left", padx=(0, 10))

        make_button(toolbar_card.body, "Reset", self._clear, variant="secondary", padx=10, pady=5).pack(
            side="left"
        )
        make_button(
            toolbar_card.body, "+ Register Student", self._open_add_student, variant="primary", padx=14, pady=6
        ).pack(side="right")

        table_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=18, pady=14)
        table_card.pack(fill="both", expand=True)

        columns = ("id", "username", "full_name", "department", "email", "active_books", "overdue_books")
        wrap = tk.Frame(table_card.body, bg=COLORS["card"])
        wrap.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(wrap, columns=columns, show="headings", selectmode="browse")
        y_scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=y_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        col_defs = {
            "id": ("ID", 55, "center"),
            "username": ("Username", 120, "w"),
            "full_name": ("Student Name", 190, "w"),
            "department": ("Department", 160, "w"),
            "email": ("Email", 210, "w"),
            "active_books": ("Active Loans", 110, "center"),
            "overdue_books": ("Overdue", 90, "center"),
        }
        col_labels = {}
        for col, (label, width, anchor) in col_defs.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, minwidth=55)
            col_labels[col] = label

        enable_treeview_sorting(
            self.tree,
            col_labels,
            numeric_cols=("id", "active_books", "overdue_books"),
        )

        self.tree.tag_configure("even", background="#FFFFFF", foreground=COLORS["text"])
        self.tree.tag_configure("odd", background=COLORS["row_alt"], foreground=COLORS["text"])
        self.tree.tag_configure("overdue", background="#FEF2F2", foreground=COLORS["danger"])

        self.summary_label = tk.Label(
            table_card.body, text="", font=("Segoe UI", 9), fg=COLORS["muted"], bg=COLORS["card"], anchor="w"
        )
        self.summary_label.pack(fill="x", pady=(10, 0))

    def focus_search(self) -> None:
        self.search_box.entry.focus_set()
        self.search_box.entry.select_range(0, tk.END)

    def _clear(self) -> None:
        self.search_box.clear()
        self.refresh_data()

    def _open_add_student(self) -> None:
        AddStudentDialog(self, self.db, on_created=self._on_student_added)

    def _on_student_added(self, toast_msg: str) -> None:
        self.refresh_data()
        if self.on_data_changed:
            self.on_data_changed(toast_msg)

    def refresh_data(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        students = self.db.get_all_students(self.search_box.get_value())
        for idx, stu in enumerate(students):
            tag = "overdue" if stu["overdue_books"] > 0 else ("even" if idx % 2 == 0 else "odd")
            self.tree.insert(
                "",
                "end",
                values=(
                    stu["id"],
                    stu["username"],
                    stu["full_name"],
                    stu["department"],
                    stu["email"] or "—",
                    f"{stu['active_books']} / {MAX_ACTIVE_BOOKS}",
                    stu["overdue_books"],
                ),
                tags=(tag,),
            )
        self.summary_label.config(
            text=f"Total registered students: {len(students)}  •  Click any column header to sort"
        )


class DashboardAppFrame(tk.Frame):
    """Main authenticated shell containing the dark navy sidebar, toast bar, and views."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        user: Dict[str, Any],
        on_logout: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.user = user
        self.on_logout = on_logout
        self.is_librarian = user["role"] == "Librarian"

        self.active_tab_key = "overview"
        self.nav_items_widgets: Dict[str, Dict[str, Any]] = {}
        self.views: Dict[str, tk.Frame] = {}
        self._toast_after_id: Optional[str] = None

        self._build_shell()
        self._bind_shortcuts()
        self._switch_view("overview")

    def _bind_shortcuts(self) -> None:
        top = self.winfo_toplevel()
        top.bind("<F5>", lambda _: self.refresh_all_views("Data refreshed."))
        top.bind("<Control-f>", self._handle_ctrl_f)

    def _handle_ctrl_f(self, _event: tk.Event) -> None:
        current = self.views.get(self.active_tab_key)
        if current and hasattr(current, "focus_search"):
            current.focus_search()

    def _build_shell(self) -> None:
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0, minsize=258)
        self.grid_columnconfigure(1, weight=1)

        # --------------------------------------------------------------
        # Dark Navy Sidebar
        # --------------------------------------------------------------
        sidebar = tk.Frame(self, bg=COLORS["navy"], width=258)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand_frame = tk.Frame(sidebar, bg=COLORS["navy"], padx=20, pady=20)
        brand_frame.pack(fill="x")

        emblem = tk.Canvas(brand_frame, width=40, height=40, bg=COLORS["navy"], highlightthickness=0)
        emblem.pack(side="left", padx=(0, 11))
        draw_rounded_rect(emblem, 1, 1, 39, 39, radius=11, fill="#2563EB", outline="#60A5FA", width=1)
        draw_vector_icon(emblem, "book", "#FFFFFF", size=20, offset_x=10, offset_y=10)

        brand_text = tk.Frame(brand_frame, bg=COLORS["navy"])
        brand_text.pack(side="left")
        tk.Label(
            brand_text,
            text="Campus Library",
            font=("Segoe UI", 12, "bold"),
            fg="#FFFFFF",
            bg=COLORS["navy"],
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            brand_text,
            text="Smart Desk",
            font=("Segoe UI", 8),
            fg="#93C5FD",
            bg=COLORS["navy"],
            anchor="w",
        ).pack(anchor="w")

        profile_card = RoundedCard(
            sidebar,
            parent_bg=COLORS["navy"],
            card_bg=COLORS["navy_light"],
            border_color=COLORS["navy_border"],
            radius=12,
            padx=12,
            pady=10,
            shadow=False,
        )
        profile_card.pack(fill="x", padx=16, pady=(0, 20))

        initials = "".join(part[0].upper() for part in self.user["full_name"].split()[:2]) or "U"
        avatar = tk.Canvas(profile_card.body, width=38, height=38, bg=COLORS["navy_light"], highlightthickness=0)
        avatar.pack(side="left", padx=(0, 10))
        avatar_fill = "#059669" if self.is_librarian else "#2563EB"
        avatar.create_oval(2, 2, 36, 36, fill=avatar_fill, outline="")
        avatar.create_text(19, 19, text=initials, fill="#FFFFFF", font=("Segoe UI", 11, "bold"))

        p_info = tk.Frame(profile_card.body, bg=COLORS["navy_light"])
        p_info.pack(side="left", fill="x", expand=True)
        tk.Label(
            p_info,
            text=self.user["full_name"],
            font=("Segoe UI", 10, "bold"),
            fg="#FFFFFF",
            bg=COLORS["navy_light"],
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            p_info,
            text=f"●  {self.user['role'].upper()}",
            font=("Segoe UI", 8, "bold"),
            fg="#6EE7B7" if self.is_librarian else "#93C5FD",
            bg=COLORS["navy_light"],
            anchor="w",
        ).pack(anchor="w")

        tk.Label(
            sidebar,
            text="NAVIGATION",
            font=("Segoe UI", 8, "bold"),
            fg="#64748B",
            bg=COLORS["navy"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(0, 8))

        if self.is_librarian:
            nav_items = [
                ("overview", "dashboard", "Dashboard Overview"),
                ("catalogue", "book", "Book Catalogue"),
                ("issue_return", "swap", "Issue & Return"),
                ("students", "users", "Registered Students"),
            ]
        else:
            nav_items = [
                ("overview", "dashboard", "My Dashboard"),
                ("catalogue", "book", "Available Books"),
                ("borrowed", "clock", "My Borrowed Books"),
            ]

        for key, icon_kind, label in nav_items:
            row_f = tk.Frame(sidebar, bg=COLORS["navy"], cursor="hand2", padx=12, pady=8)
            row_f.pack(fill="x", padx=14, pady=2)

            accent = tk.Frame(row_f, bg=COLORS["navy"], width=4, height=22)
            accent.pack(side="left", padx=(0, 10))

            ic = tk.Canvas(row_f, width=20, height=20, bg=COLORS["navy"], highlightthickness=0)
            ic.pack(side="left", padx=(0, 10))
            draw_vector_icon(ic, icon_kind, "#94A3B8", size=17, offset_x=1, offset_y=1)

            lbl = tk.Label(
                row_f,
                text=label,
                font=("Segoe UI", 10, "bold"),
                fg="#CBD5E1",
                bg=COLORS["navy"],
                anchor="w",
            )
            lbl.pack(side="left", fill="x", expand=True)

            def _bind_nav(w: tk.Widget, k: str = key) -> None:
                w.bind("<Button-1>", lambda _: self._switch_view(k))
                w.bind("<Enter>", lambda _: self._hover_nav(k, True))
                w.bind("<Leave>", lambda _: self._hover_nav(k, False))

            for widget in (row_f, accent, ic, lbl):
                _bind_nav(widget)

            self.nav_items_widgets[key] = {
                "row": row_f,
                "accent": accent,
                "icon": ic,
                "icon_kind": icon_kind,
                "label": lbl,
            }

        bottom_box = tk.Frame(sidebar, bg=COLORS["navy"], padx=16, pady=18)
        bottom_box.pack(side="bottom", fill="x")

        tk.Label(
            bottom_box,
            text="Shortcuts: F5 Refresh  •  Ctrl+F Search",
            font=("Segoe UI", 8),
            fg="#64748B",
            bg=COLORS["navy"],
            anchor="center",
        ).pack(fill="x", pady=(0, 10))

        logout_btn = tk.Button(
            bottom_box,
            text="Sign Out",
            font=("Segoe UI", 10, "bold"),
            fg="#FCA5A5",
            bg=COLORS["navy_light"],
            activebackground=COLORS["danger"],
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            pady=10,
            cursor="hand2",
            command=self._confirm_logout,
        )
        logout_btn.pack(fill="x")
        logout_btn.bind("<Enter>", lambda _: logout_btn.config(bg=COLORS["danger"], fg="#FFFFFF"))
        logout_btn.bind("<Leave>", lambda _: logout_btn.config(bg=COLORS["navy_light"], fg="#FCA5A5"))

        # --------------------------------------------------------------
        # Right Main Content Column
        # --------------------------------------------------------------
        main_col = tk.Frame(self, bg=COLORS["bg"])
        main_col.grid(row=0, column=1, sticky="nsew")
        main_col.grid_rowconfigure(2, weight=1)
        main_col.grid_columnconfigure(0, weight=1)

        top_bar = tk.Frame(
            main_col,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=26,
            pady=14,
        )
        top_bar.grid(row=0, column=0, sticky="ew")

        title_col = tk.Frame(top_bar, bg=COLORS["card"])
        title_col.pack(side="left")
        self.page_title_label = tk.Label(
            title_col,
            text="Dashboard",
            font=("Segoe UI", 16, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.page_title_label.pack(anchor="w")
        self.page_subtitle_label = tk.Label(
            title_col,
            text="",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.page_subtitle_label.pack(anchor="w")

        right_header = tk.Frame(top_bar, bg=COLORS["card"])
        right_header.pack(side="right")

        tk.Label(
            right_header,
            text="●  SQLite Ready",
            font=("Segoe UI", 8, "bold"),
            fg=COLORS["success"],
            bg=COLORS["success_bg"],
            padx=10,
            pady=6,
        ).pack(side="left", padx=(0, 8))

        tk.Label(
            right_header,
            text=date.today().strftime("%d %b %Y"),
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["secondary"],
            bg=COLORS["bg"],
            padx=12,
            pady=6,
        ).pack(side="left", padx=(0, 10))

        make_button(
            right_header,
            "↻ Refresh",
            lambda: self.refresh_all_views("All views synchronized."),
            variant="secondary",
            padx=12,
            pady=6,
        ).pack(side="left")

        # In-app Toast Notification Banner
        self.toast_frame = tk.Frame(main_col, bg="#065F46", padx=20, pady=10)
        self.toast_label = tk.Label(
            self.toast_frame,
            text="",
            font=("Segoe UI", 9, "bold"),
            fg="#FFFFFF",
            bg="#065F46",
            anchor="w",
        )
        self.toast_label.pack(side="left", fill="x", expand=True)
        tk.Button(
            self.toast_frame,
            text="✕",
            font=("Segoe UI", 9, "bold"),
            fg="#D1FAE5",
            bg="#065F46",
            activebackground="#047857",
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            cursor="hand2",
            command=self._hide_toast,
        ).pack(side="right")

        self.content_area = tk.Frame(main_col, bg=COLORS["bg"], padx=24, pady=18)
        self.content_area.grid(row=2, column=0, sticky="nsew")
        self.content_area.grid_rowconfigure(0, weight=1)
        self.content_area.grid_columnconfigure(0, weight=1)

        self._init_views()

    def _hover_nav(self, key: str, entering: bool) -> None:
        if key == self.active_tab_key:
            return
        parts = self.nav_items_widgets[key]
        bg = COLORS["navy_light"] if entering else COLORS["navy"]
        fg = "#FFFFFF" if entering else "#CBD5E1"
        parts["row"].config(bg=bg)
        parts["accent"].config(bg=bg)
        parts["icon"].config(bg=bg)
        parts["label"].config(bg=bg, fg=fg)

    def show_toast(self, message: str) -> None:
        if not message:
            return
        if self._toast_after_id is not None:
            self.after_cancel(self._toast_after_id)
        self.toast_label.config(text=f"✔  {message}")
        self.toast_frame.grid(row=1, column=0, sticky="ew", padx=24, pady=(12, 0))
        self._toast_after_id = self.after(4000, self._hide_toast)

    def _hide_toast(self) -> None:
        self._toast_after_id = None
        self.toast_frame.grid_forget()

    def _init_views(self) -> None:
        if self.is_librarian:
            self.views["overview"] = LibrarianOverviewFrame(
                self.content_area,
                self.db,
                on_navigate=self._switch_view,
                on_data_changed=self.refresh_all_views,
            )
            self.views["catalogue"] = BookCatalogueFrame(
                self.content_area,
                self.db,
                role="Librarian",
                on_issue_shortcut=self._jump_to_issue_book,
                on_data_changed=self.refresh_all_views,
            )
            self.views["issue_return"] = IssueReturnFrame(
                self.content_area,
                self.db,
                librarian_user=self.user,
                on_data_changed=self.refresh_all_views,
            )
            self.views["students"] = StudentsDirectoryFrame(
                self.content_area,
                self.db,
                on_data_changed=self.refresh_all_views,
            )
        else:
            self.views["overview"] = StudentOverviewFrame(
                self.content_area,
                self.db,
                student_user=self.user,
                on_navigate=self._switch_view,
            )
            self.views["catalogue"] = BookCatalogueFrame(
                self.content_area,
                self.db,
                role="Student",
            )
            self.views["borrowed"] = StudentBorrowingsFrame(
                self.content_area,
                self.db,
                student_user=self.user,
            )

        for frame in self.views.values():
            frame.grid(row=0, column=0, sticky="nsew")

    def _switch_view(self, key: str) -> None:
        if key not in self.views:
            return
        self.active_tab_key = key

        for nav_key, parts in self.nav_items_widgets.items():
            is_active = nav_key == key
            bg = COLORS["navy_hover"] if is_active else COLORS["navy"]
            fg = "#FFFFFF" if is_active else "#CBD5E1"
            icon_color = "#60A5FA" if is_active else "#94A3B8"
            accent_color = "#3B82F6" if is_active else COLORS["navy"]

            parts["row"].config(bg=bg)
            parts["accent"].config(bg=accent_color)
            parts["icon"].config(bg=bg)
            parts["icon"].delete("all")
            draw_vector_icon(parts["icon"], parts["icon_kind"], icon_color, size=17, offset_x=1, offset_y=1)
            parts["label"].config(bg=bg, fg=fg)

        meta = {
            "overview": (
                "Librarian Dashboard" if self.is_librarian else "Student Dashboard",
                "Real-time library metrics, active circulation, and overdue monitoring"
                if self.is_librarian
                else f"Welcome back, {self.user['full_name']} ({self.user['department']})",
            ),
            "catalogue": (
                "Book Catalogue Management" if self.is_librarian else "Library Book Catalogue",
                "Search, filter by category, and manage library inventory"
                if self.is_librarian
                else "Browse and search all books available in the campus library",
            ),
            "issue_return": (
                "Book Issue & Return Desk",
                f"Max {MAX_ACTIVE_BOOKS} books per student  •  {LOAN_DURATION_DAYS}-day loan  •  ₹{FINE_PER_OVERDUE_DAY}/day fine (max ₹{MAX_FINE_PER_BOOK})",
            ),
            "students": (
                "Registered Students",
                "View student borrowing quotas, overdue flags, and register new accounts",
            ),
            "borrowed": (
                "My Borrowed Books",
                "Track active loans, issue & due dates, overdue days, and fines",
            ),
        }
        title, subtitle = meta.get(key, ("Campus Library Desk", ""))
        self.page_title_label.config(text=title)
        self.page_subtitle_label.config(text=subtitle)

        view = self.views[key]
        if hasattr(view, "refresh_data"):
            view.refresh_data()
        view.tkraise()

    def _jump_to_issue_book(self, book_id: int) -> None:
        self._switch_view("issue_return")
        issue_view = self.views.get("issue_return")
        if isinstance(issue_view, IssueReturnFrame):
            issue_view.preselect_book(book_id)

    def refresh_all_views(self, toast_message: str = "") -> None:
        for view in self.views.values():
            if hasattr(view, "refresh_data"):
                view.refresh_data()
        if toast_message:
            self.show_toast(toast_message)

    def _confirm_logout(self) -> None:
        if messagebox.askyesno("Sign Out", "Are you sure you want to sign out?", parent=self):
            self.on_logout()


def _create_kpi_card(
    parent: tk.Misc,
    column: int,
    accent_color: str,
    soft_bg: str,
    icon_kind: str,
    title: str,
    on_click: Optional[Callable[[], None]] = None,
) -> Dict[str, tk.Label]:
    card = RoundedCard(
        parent,
        parent_bg=COLORS["bg"],
        card_bg=COLORS["card"],
        border_color=COLORS["border"],
        radius=14,
        padx=18,
        pady=14,
        accent_color=accent_color,
        shadow=True,
    )
    card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 12, 0))
    if on_click:
        card.config(cursor="hand2")

    top_row = tk.Frame(card.body, bg=COLORS["card"])
    top_row.pack(fill="x")
    tk.Label(
        top_row, text=title.upper(), font=("Segoe UI", 8, "bold"), fg=COLORS["muted"], bg=COLORS["card"]
    ).pack(side="left")

    ic = tk.Canvas(top_row, width=32, height=32, bg=COLORS["card"], highlightthickness=0)
    ic.pack(side="right")
    draw_rounded_rect(ic, 1, 1, 31, 31, radius=9, fill=soft_bg, outline="")
    draw_vector_icon(ic, icon_kind, accent_color, size=17, offset_x=7, offset_y=7)

    value_lbl = tk.Label(
        card.body, text="0", font=("Segoe UI", 24, "bold"), fg=COLORS["text"], bg=COLORS["card"], anchor="w"
    )
    value_lbl.pack(fill="x", pady=(6, 4))

    sub_lbl = tk.Label(
        card.body, text="", font=("Segoe UI", 9), fg=COLORS["muted"], bg=COLORS["card"], anchor="w"
    )
    sub_lbl.pack(fill="x")

    if on_click is not None:
        def _bind_recursive(widget: tk.Widget) -> None:
            widget.bind("<Button-1>", lambda _: on_click())
            widget.bind("<Enter>", lambda _: card.set_border(accent_color, width=2))
            widget.bind("<Leave>", lambda _: card.set_border(COLORS["border"], width=1))
            for child in widget.winfo_children():
                _bind_recursive(child)

        _bind_recursive(card)

    return {"value": value_lbl, "sub": sub_lbl}


class LibrarianOverviewFrame(tk.Frame):
    """Librarian home dashboard with 4 rounded KPI cards, quick actions, and recent records."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        on_navigate: Callable[[str], None],
        on_data_changed: Callable[[str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.on_navigate = on_navigate
        self.on_data_changed = on_data_changed
        self.kpis: Dict[str, Dict[str, tk.Label]] = {}

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        kpi_row = tk.Frame(self, bg=COLORS["bg"])
        kpi_row.pack(fill="x", pady=(0, 14))
        for col in range(4):
            kpi_row.grid_columnconfigure(col, weight=1, uniform="kpi")

        self.kpis["books"] = _create_kpi_card(
            kpi_row, 0, COLORS["primary"], COLORS["primary_soft"], "book", "Total Books",
            on_click=lambda: self.on_navigate("catalogue"),
        )
        self.kpis["available"] = _create_kpi_card(
            kpi_row, 1, COLORS["success"], COLORS["success_bg"], "check", "Available Copies",
            on_click=lambda: self.on_navigate("catalogue"),
        )
        self.kpis["issued"] = _create_kpi_card(
            kpi_row, 2, COLORS["warning"], COLORS["warning_bg"], "swap", "Currently Issued",
            on_click=lambda: self.on_navigate("issue_return"),
        )
        self.kpis["students"] = _create_kpi_card(
            kpi_row, 3, COLORS["purple"], COLORS["purple_bg"], "users", "Registered Students",
            on_click=lambda: self.on_navigate("students"),
        )

        actions_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=20, pady=13)
        actions_card.pack(fill="x", pady=(0, 14))

        tk.Label(
            actions_card.body,
            text="Quick Actions",
            font=("Segoe UI", 11, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(side="left", padx=(0, 20))

        make_button(actions_card.body, "+ Add Book", self._quick_add_book, variant="primary").pack(
            side="left", padx=(0, 10)
        )
        make_button(
            actions_card.body, "Issue / Return Book", lambda: self.on_navigate("issue_return"), variant="success"
        ).pack(side="left", padx=(0, 10))
        make_button(
            actions_card.body, "+ Register Student", self._quick_add_student, variant="secondary"
        ).pack(side="left", padx=(0, 10))
        make_button(
            actions_card.body, "Browse Catalogue", lambda: self.on_navigate("catalogue"), variant="secondary"
        ).pack(side="left")

        recent_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=18, pady=14)
        recent_card.pack(fill="both", expand=True)

        top_row = tk.Frame(recent_card.body, bg=COLORS["card"])
        top_row.pack(fill="x", pady=(0, 10))

        tk.Label(
            top_row,
            text="Complete Issue & Return Records (Recent)",
            font=("Segoe UI", 11, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(side="left")

        make_button(
            top_row,
            "Open Issue & Return Desk →",
            lambda: self.on_navigate("issue_return"),
            variant="secondary",
            padx=12,
            pady=4,
        ).pack(side="right")

        wrap = tk.Frame(recent_card.body, bg=COLORS["card"])
        wrap.pack(fill="both", expand=True)

        cols = ("issue_id", "book_code", "book_title", "student", "issue_date", "due_date", "fine", "status")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        y_scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=y_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        defs = {
            "issue_id": ("Issue #", 70, "center"),
            "book_code": ("Book ID", 85, "center"),
            "book_title": ("Book Title", 250, "w"),
            "student": ("Student", 160, "w"),
            "issue_date": ("Issue Date", 100, "center"),
            "due_date": ("Due Date", 100, "center"),
            "fine": ("Fine (₹)", 80, "center"),
            "status": ("Status", 100, "center"),
        }
        col_labels = {}
        for col, (label, width, anchor) in defs.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, minwidth=60)
            col_labels[col] = label

        enable_treeview_sorting(self.tree, col_labels, numeric_cols=("issue_id", "fine"))

        self.tree.tag_configure("issued", background="#FFFFFF", foreground=COLORS["text"])
        self.tree.tag_configure("overdue", background="#FEF2F2", foreground=COLORS["danger"])
        self.tree.tag_configure("returned", background=COLORS["row_alt"], foreground=COLORS["success"])

    def _quick_add_book(self) -> None:
        BookFormDialog(self, self.db, on_saved=self.on_data_changed)

    def _quick_add_student(self) -> None:
        AddStudentDialog(self, self.db, on_created=self.on_data_changed)

    def refresh_data(self) -> None:
        stats = self.db.get_librarian_stats()
        self.kpis["books"]["value"].config(text=str(stats["total_titles"]))
        self.kpis["books"]["sub"].config(text=f"{stats['total_copies']} total copies in inventory")

        self.kpis["available"]["value"].config(text=str(stats["available_copies"]))
        self.kpis["available"]["sub"].config(text="Ready to be issued to students")

        self.kpis["issued"]["value"].config(text=str(stats["currently_issued"]))
        self.kpis["issued"]["sub"].config(
            text=f"{stats['overdue_count']} overdue book(s)" if stats["overdue_count"] else "All active loans on time",
            fg=COLORS["danger"] if stats["overdue_count"] else COLORS["success"],
        )

        self.kpis["students"]["value"].config(text=str(stats["registered_students"]))
        self.kpis["students"]["sub"].config(text=f"₹{stats['collected_fines']} total fines collected")

        for iid in self.tree.get_children():
            self.tree.delete(iid)

        records = self.db.get_all_issue_records()[:15]
        for rec in records:
            tag = "overdue" if rec["is_overdue"] else ("returned" if rec["status"] == "Returned" else "issued")
            self.tree.insert(
                "",
                "end",
                values=(
                    f"#{rec['issue_id']}",
                    rec["book_code"],
                    rec["book_title"],
                    rec["student_name"],
                    rec["issue_date"],
                    rec["due_date"],
                    f"₹{rec['current_fine']}",
                    _format_status_badge(rec["display_status"]),
                ),
                tags=(tag,),
            )


class StudentOverviewFrame(tk.Frame):
    """Student home dashboard showing availability stats, borrowed books, and fines."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        student_user: Dict[str, Any],
        on_navigate: Callable[[str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.student_user = student_user
        self.on_navigate = on_navigate
        self.kpis: Dict[str, Dict[str, tk.Label]] = {}

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        kpi_row = tk.Frame(self, bg=COLORS["bg"])
        kpi_row.pack(fill="x", pady=(0, 14))
        for col in range(4):
            kpi_row.grid_columnconfigure(col, weight=1, uniform="stu_kpi")

        self.kpis["available"] = _create_kpi_card(
            kpi_row, 0, COLORS["success"], COLORS["success_bg"], "book", "Available Books",
            on_click=lambda: self.on_navigate("catalogue"),
        )
        self.kpis["borrowed"] = _create_kpi_card(
            kpi_row, 1, COLORS["primary"], COLORS["primary_soft"], "check", "Currently Borrowed",
            on_click=lambda: self.on_navigate("borrowed"),
        )
        self.kpis["overdue"] = _create_kpi_card(
            kpi_row, 2, COLORS["warning"], COLORS["warning_bg"], "clock", "Overdue Books",
            on_click=lambda: self.on_navigate("borrowed"),
        )
        self.kpis["fines"] = _create_kpi_card(
            kpi_row, 3, COLORS["danger"], COLORS["danger_bg"], "alert", "Pending Fines",
            on_click=lambda: self.on_navigate("borrowed"),
        )

        info_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=20, pady=13)
        info_card.pack(fill="x", pady=(0, 14))

        tk.Label(
            info_card.body,
            text=(
                f"Borrowing Rules: Max {MAX_ACTIVE_BOOKS} books at a time  •  "
                f"{LOAN_DURATION_DAYS}-day loan duration  •  "
                f"₹{FINE_PER_OVERDUE_DAY}/day overdue fine (max ₹{MAX_FINE_PER_BOOK}/book)"
            ),
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(side="left")

        make_button(
            info_card.body, "Browse Available Books →", lambda: self.on_navigate("catalogue"), variant="primary"
        ).pack(side="right")

        borrowed_card = RoundedCard(self, parent_bg=COLORS["bg"], padx=18, pady=14)
        borrowed_card.pack(fill="both", expand=True)

        head = tk.Frame(borrowed_card.body, bg=COLORS["card"])
        head.pack(fill="x", pady=(0, 10))
        tk.Label(
            head,
            text="My Currently Borrowed Books",
            font=("Segoe UI", 11, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(side="left")

        make_button(
            head,
            "View Full History →",
            lambda: self.on_navigate("borrowed"),
            variant="secondary",
            padx=12,
            pady=4,
        ).pack(side="right")

        wrap = tk.Frame(borrowed_card.body, bg=COLORS["card"])
        wrap.pack(fill="both", expand=True)

        cols = ("issue_id", "book_code", "title", "author", "issue_date", "due_date", "overdue", "fine", "status")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        y_scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=y_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        defs = {
            "issue_id": ("Issue #", 70, "center"),
            "book_code": ("Book ID", 85, "center"),
            "title": ("Book Title", 240, "w"),
            "author": ("Author", 160, "w"),
            "issue_date": ("Issue Date", 100, "center"),
            "due_date": ("Due Date", 100, "center"),
            "overdue": ("Overdue Days", 95, "center"),
            "fine": ("Fine (₹)", 80, "center"),
            "status": ("Status", 100, "center"),
        }
        col_labels = {}
        for col, (label, width, anchor) in defs.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, minwidth=60)
            col_labels[col] = label

        enable_treeview_sorting(self.tree, col_labels, numeric_cols=("issue_id", "overdue", "fine"))

        self.tree.tag_configure("issued", background="#FFFFFF", foreground=COLORS["text"])
        self.tree.tag_configure("overdue", background="#FEF2F2", foreground=COLORS["danger"])

    def refresh_data(self) -> None:
        stats = self.db.get_student_stats(self.student_user["id"])

        self.kpis["available"]["value"].config(text=str(stats["available_titles"]))
        self.kpis["available"]["sub"].config(text=f"{stats['available_copies']} total copies ready")

        self.kpis["borrowed"]["value"].config(text=f"{stats['borrowed_count']} / {MAX_ACTIVE_BOOKS}")
        self.kpis["borrowed"]["sub"].config(text=f"{stats['remaining_quota']} slot(s) remaining")

        self.kpis["overdue"]["value"].config(text=str(stats["overdue_count"]))
        self.kpis["overdue"]["sub"].config(
            text="Please return overdue books promptly" if stats["overdue_count"] else "No overdue books",
            fg=COLORS["danger"] if stats["overdue_count"] else COLORS["success"],
        )

        self.kpis["fines"]["value"].config(text=f"₹{stats['pending_fines']}")
        self.kpis["fines"]["sub"].config(text=f"Past settled fines: ₹{stats['historical_fines']}")

        for iid in self.tree.get_children():
            self.tree.delete(iid)

        active_records = self.db.get_student_issue_records(self.student_user["id"], active_only=True)
        for rec in active_records:
            tag = "overdue" if rec["is_overdue"] else "issued"
            self.tree.insert(
                "",
                "end",
                values=(
                    f"#{rec['issue_id']}",
                    rec["book_code"],
                    rec["book_title"],
                    rec["book_author"],
                    rec["issue_date"],
                    rec["due_date"],
                    rec["overdue_days"],
                    f"₹{rec['current_fine']}",
                    _format_status_badge(rec["display_status"]),
                ),
                tags=(tag,),
            )
