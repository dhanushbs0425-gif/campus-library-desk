"""
issue_return.py - Book Issue, Return & Fine Management UI (Pure Python + Tkinter).

Provides:
- IssueReturnFrame for Librarians: issue books (7-day due date, max 3 active) with
  visual student quota progress meter, segmented status pills, sortable records,
  and a custom ReturnConfirmDialog calculating ₹2/overdue day (max ₹50).
- StudentBorrowingsFrame for Students: view borrowed books, issue/due dates,
  overdue days, and fine breakdown.
"""

from datetime import date, timedelta
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, List, Optional

from books import (
    COLORS,
    center_window,
    draw_rounded_rect,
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
    calculate_overdue_and_fine,
)


def _format_status_badge(display_status: str) -> str:
    if display_status == "Overdue":
        return "⚠ Overdue"
    if display_status == "Returned":
        return "✔ Returned"
    return "● Issued"


class ReturnConfirmDialog(tk.Toplevel):
    """Styled modal confirming book return with overdue days and fine breakdown."""

    def __init__(
        self,
        parent: tk.Misc,
        record: Dict[str, Any],
        on_confirm: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.record = record
        self.on_confirm = on_confirm

        self.title("Confirm Book Return")
        self.configure(bg=COLORS["card"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._build_ui()
        center_window(self, 460, 410)

    def _build_ui(self) -> None:
        today_str = date.today().isoformat()
        overdue_days, fine_amount = calculate_overdue_and_fine(self.record["due_date"], today_str)

        header = tk.Frame(self, bg=COLORS["navy"], padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text="✔  Confirm Book Return",
            font=("Segoe UI", 13, "bold"),
            fg="#FFFFFF",
            bg=COLORS["navy"],
        ).pack(anchor="w")

        body = tk.Frame(self, bg=COLORS["card"], padx=24, pady=20)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text="Review the calculated overdue days and fine before completing this return:",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        summary = tk.Frame(
            body,
            bg=COLORS["row_alt"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        summary.pack(fill="x", pady=(0, 18))

        rows = [
            ("Issue ID", f"#{self.record['issue_id']}", COLORS["text"]),
            ("Book", f"[{self.record['book_code']}] {self.record['book_title']}", COLORS["text"]),
            ("Student", self.record["student_name"], COLORS["text"]),
            ("Due Date", self.record["due_date"], COLORS["text"]),
            ("Return Date", today_str, COLORS["text"]),
            ("Overdue Days", f"{overdue_days} day(s)", COLORS["danger"] if overdue_days > 0 else COLORS["success"]),
            ("Fine Payable", f"₹{fine_amount}", COLORS["danger"] if fine_amount > 0 else COLORS["success"]),
        ]
        for idx, (lbl, val, val_color) in enumerate(rows):
            r = tk.Frame(summary, bg=COLORS["row_alt"], pady=3)
            r.pack(fill="x")
            tk.Label(
                r, text=f"{lbl}:", font=("Segoe UI", 9, "bold"), fg=COLORS["muted"], bg=COLORS["row_alt"], width=14, anchor="w"
            ).pack(side="left")
            tk.Label(
                r, text=val, font=("Segoe UI", 9, "bold" if idx >= 5 else "normal"), fg=val_color, bg=COLORS["row_alt"], anchor="w"
            ).pack(side="left", fill="x", expand=True)

        footer = tk.Frame(body, bg=COLORS["card"])
        footer.pack(fill="x")
        make_button(footer, "Cancel", self.destroy, variant="secondary").pack(side="right", padx=(8, 0))
        make_button(footer, "Confirm Return", self._confirm, variant="success").pack(side="right")

        self.bind("<Escape>", lambda _: self.destroy())

    def _confirm(self) -> None:
        self.destroy()
        self.on_confirm()


class IssueReturnFrame(tk.Frame):
    """Librarian workspace for issuing books and processing returns."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        librarian_user: Dict[str, Any],
        on_data_changed: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.librarian_user = librarian_user
        self.on_data_changed = on_data_changed

        self.student_var = tk.StringVar()
        self.book_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.status_filter_var = tk.StringVar(value="All")

        self._student_map: Dict[str, Dict[str, Any]] = {}
        self._book_map: Dict[str, Dict[str, Any]] = {}
        self._row_record_map: Dict[str, Dict[str, Any]] = {}
        self._filter_pills: Dict[str, tk.Button] = {}

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        issue_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=20,
            pady=16,
        )
        issue_card.pack(fill="x", pady=(0, 14))

        header_row = tk.Frame(issue_card, bg=COLORS["card"])
        header_row.pack(fill="x", pady=(0, 12))

        tk.Label(
            header_row,
            text="📖  Issue Book to Student",
            font=("Segoe UI", 12, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(side="left")

        tk.Label(
            header_row,
            text=(
                f"Policy: Max {MAX_ACTIVE_BOOKS} active books  •  "
                f"{LOAN_DURATION_DAYS}-day loan  •  "
                f"₹{FINE_PER_OVERDUE_DAY}/day fine (max ₹{MAX_FINE_PER_BOOK})"
            ),
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["primary"],
            bg=COLORS["primary_soft"],
            padx=12,
            pady=4,
        ).pack(side="right")

        form_grid = tk.Frame(issue_card, bg=COLORS["card"])
        form_grid.pack(fill="x")
        form_grid.grid_columnconfigure(0, weight=3)
        form_grid.grid_columnconfigure(1, weight=4)
        form_grid.grid_columnconfigure(2, weight=2)
        form_grid.grid_columnconfigure(3, weight=2)
        form_grid.grid_columnconfigure(4, weight=1)

        tk.Label(
            form_grid, text="Select Student", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).grid(row=0, column=0, sticky="w", padx=(0, 10), pady=(0, 4))
        self.student_combo = ttk.Combobox(
            form_grid, textvariable=self.student_var, state="readonly", font=("Segoe UI", 9)
        )
        self.student_combo.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        self.student_combo.bind("<<ComboboxSelected>>", lambda _: self._update_student_quota_banner())

        tk.Label(
            form_grid, text="Select Available Book", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).grid(row=0, column=1, sticky="w", padx=(0, 10), pady=(0, 4))
        self.book_combo = ttk.Combobox(
            form_grid, textvariable=self.book_var, state="readonly", font=("Segoe UI", 9)
        )
        self.book_combo.grid(row=1, column=1, sticky="ew", padx=(0, 10))

        tk.Label(
            form_grid, text="Issue Date (Auto)", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).grid(row=0, column=2, sticky="w", padx=(0, 10), pady=(0, 4))
        self.issue_date_label = tk.Label(
            form_grid,
            text=date.today().isoformat(),
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["bg"],
            padx=10,
            pady=5,
            anchor="w",
        )
        self.issue_date_label.grid(row=1, column=2, sticky="ew", padx=(0, 10))

        tk.Label(
            form_grid, text="Due Date (+7 Days)", font=("Segoe UI", 9, "bold"), fg=COLORS["text"], bg=COLORS["card"]
        ).grid(row=0, column=3, sticky="w", padx=(0, 10), pady=(0, 4))
        self.due_date_label = tk.Label(
            form_grid,
            text=(date.today() + timedelta(days=LOAN_DURATION_DAYS)).isoformat(),
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["primary"],
            bg=COLORS["primary_soft"],
            padx=10,
            pady=5,
            anchor="w",
        )
        self.due_date_label.grid(row=1, column=3, sticky="ew", padx=(0, 10))

        self.issue_btn = make_button(
            form_grid, "Issue Book", self._handle_issue_book, variant="primary", padx=16, pady=7
        )
        self.issue_btn.grid(row=1, column=4, sticky="ew")

        # Live student quota bar + visual progress meter
        self.quota_row = tk.Frame(issue_card, bg=COLORS["success_bg"], padx=12, pady=7)
        self.quota_row.pack(fill="x", pady=(12, 0))

        self.quota_banner = tk.Label(
            self.quota_row,
            text="",
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["success"],
            bg=COLORS["success_bg"],
            anchor="w",
        )
        self.quota_banner.pack(side="left", fill="x", expand=True)

        self.quota_canvas = tk.Canvas(
            self.quota_row, width=110, height=12, bg=COLORS["success_bg"], highlightthickness=0
        )
        self.quota_canvas.pack(side="right", padx=(10, 0))

        # --------------------------------------------------------------
        # Bottom Card: Records Table & Return Processing
        # --------------------------------------------------------------
        records_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        records_card.pack(fill="both", expand=True)

        toolbar = tk.Frame(records_card, bg=COLORS["card"])
        toolbar.pack(fill="x", pady=(0, 12))

        tk.Label(
            toolbar,
            text="📋  Issue & Return Records",
            font=("Segoe UI", 11, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(side="left", padx=(0, 14))

        self.search_entry = ttk.Entry(toolbar, textvariable=self.search_var, font=("Segoe UI", 9), width=24)
        self.search_entry.pack(side="left", padx=(0, 8))
        self.search_entry.bind("<KeyRelease>", lambda _: self._load_records_table())

        pill_box = tk.Frame(toolbar, bg=COLORS["bg"], padx=3, pady=3)
        pill_box.pack(side="left", padx=(0, 8))
        for status_opt in ("All", "Issued", "Overdue", "Returned"):
            pill = tk.Button(
                pill_box,
                text=status_opt,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                bd=0,
                padx=10,
                pady=4,
                cursor="hand2",
                command=lambda s=status_opt: self._set_status_filter(s),
            )
            pill.pack(side="left", padx=1)
            self._filter_pills[status_opt] = pill

        make_button(toolbar, "Reset", self._clear_filters, variant="secondary", padx=10, pady=5).pack(
            side="left"
        )

        make_button(
            toolbar,
            "✔ Process Return",
            self._handle_return_selected,
            variant="success",
            padx=14,
            pady=6,
        ).pack(side="right")

        table_wrap = tk.Frame(records_card, bg=COLORS["card"])
        table_wrap.pack(fill="both", expand=True)

        columns = (
            "issue_id",
            "book_code",
            "book_title",
            "student_name",
            "issue_date",
            "due_date",
            "return_date",
            "overdue_days",
            "fine",
            "status",
        )
        self.tree = ttk.Treeview(table_wrap, columns=columns, show="headings", selectmode="browse")
        y_scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=y_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        col_defs = {
            "issue_id": ("Issue #", 65, "center"),
            "book_code": ("Book ID", 80, "center"),
            "book_title": ("Book Title", 215, "w"),
            "student_name": ("Student", 145, "w"),
            "issue_date": ("Issue Date", 95, "center"),
            "due_date": ("Due Date", 95, "center"),
            "return_date": ("Return Date", 95, "center"),
            "overdue_days": ("Overdue Days", 95, "center"),
            "fine": ("Fine (₹)", 80, "center"),
            "status": ("Status", 100, "center"),
        }
        col_labels = {}
        for col, (label, width, anchor) in col_defs.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, minwidth=60)
            col_labels[col] = label

        enable_treeview_sorting(
            self.tree,
            col_labels,
            numeric_cols=("issue_id", "overdue_days", "fine"),
        )

        self.tree.tag_configure("issued", background="#FFFFFF", foreground=COLORS["text"])
        self.tree.tag_configure("overdue", background="#FEF2F2", foreground=COLORS["danger"])
        self.tree.tag_configure("returned", background=COLORS["row_alt"], foreground=COLORS["success"])
        self.tree.bind("<Double-1>", lambda _: self._handle_return_selected())

        self.footer_label = tk.Label(
            records_card,
            text="",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.footer_label.pack(fill="x", pady=(8, 0))
        self._update_filter_pills()

    def focus_search(self) -> None:
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)

    def _set_status_filter(self, status_opt: str) -> None:
        self.status_filter_var.set(status_opt)
        self._update_filter_pills()
        self._load_records_table()

    def _update_filter_pills(self) -> None:
        active = self.status_filter_var.get()
        for opt, btn in self._filter_pills.items():
            if opt == active:
                btn.config(bg=COLORS["primary"], fg="#FFFFFF")
            else:
                btn.config(bg=COLORS["bg"], fg=COLORS["secondary"])

    def _update_student_quota_banner(self) -> None:
        student = self._student_map.get(self.student_var.get())
        self.quota_canvas.delete("all")
        if not student:
            self.quota_row.config(bg=COLORS["warning_bg"])
            self.quota_banner.config(
                text="No registered students available.",
                fg=COLORS["warning"],
                bg=COLORS["warning_bg"],
            )
            self.quota_canvas.config(bg=COLORS["warning_bg"])
            return

        active = int(student["active_books"])
        remaining = max(0, MAX_ACTIVE_BOOKS - active)
        overdue = int(student["overdue_books"])

        if remaining == 0:
            bg, fg, bar_color = COLORS["danger_bg"], COLORS["danger"], COLORS["danger"]
            msg = (
                f"⚠  {student['full_name']} has reached the {MAX_ACTIVE_BOOKS}/{MAX_ACTIVE_BOOKS} active book limit. "
                f"Return a book first."
            )
        else:
            bg, fg, bar_color = COLORS["success_bg"], COLORS["success"], COLORS["primary"]
            overdue_note = f"  •  ⚠ {overdue} overdue" if overdue else ""
            msg = (
                f"✔  {student['full_name']}: {active}/{MAX_ACTIVE_BOOKS} active books "
                f"({remaining} slot{'s' if remaining != 1 else ''} remaining){overdue_note}"
            )

        self.quota_row.config(bg=bg)
        self.quota_banner.config(text=msg, fg=fg, bg=bg)
        self.quota_canvas.config(bg=bg)

        draw_rounded_rect(self.quota_canvas, 0, 2, 108, 10, radius=4, fill="#CBD5E1", outline="")
        if active > 0:
            fill_w = max(10, int(108 * min(1.0, active / MAX_ACTIVE_BOOKS)))
            draw_rounded_rect(self.quota_canvas, 0, 2, fill_w, 10, radius=4, fill=bar_color, outline="")

    def preselect_book(self, book_id: int) -> None:
        self.refresh_data()
        for label, book in self._book_map.items():
            if book["id"] == book_id:
                self.book_var.set(label)
                break

    def refresh_data(self) -> None:
        today = date.today()
        self.issue_date_label.config(text=today.isoformat())
        self.due_date_label.config(text=(today + timedelta(days=LOAN_DURATION_DAYS)).isoformat())

        prev_student = self._student_map.get(self.student_var.get())
        prev_student_id = prev_student["id"] if prev_student else None

        students = self.db.get_all_students()
        self._student_map.clear()
        student_labels: List[str] = []
        selected_stu_label = ""
        for stu in students:
            label = f"{stu['full_name']} ({stu['username']}) — {stu['active_books']}/{MAX_ACTIVE_BOOKS} active"
            self._student_map[label] = stu
            student_labels.append(label)
            if prev_student_id is not None and stu["id"] == prev_student_id:
                selected_stu_label = label

        self.student_combo["values"] = student_labels
        if selected_stu_label:
            self.student_var.set(selected_stu_label)
        elif student_labels:
            self.student_var.set(student_labels[0])
        else:
            self.student_var.set("")
        self._update_student_quota_banner()

        avail_books = self.db.search_books(availability_filter="Available")
        self._book_map.clear()
        book_labels: List[str] = []
        for bk in avail_books:
            label = f"[{bk['book_code']}] {bk['title']} ({bk['available_copies']} avail)"
            self._book_map[label] = bk
            book_labels.append(label)
        self.book_combo["values"] = book_labels
        if book_labels and self.book_var.get() not in self._book_map:
            self.book_var.set(book_labels[0])
        elif not book_labels:
            self.book_var.set("")

        self._load_records_table()

    def _load_records_table(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._row_record_map.clear()

        records = self.db.get_all_issue_records(
            status_filter=self.status_filter_var.get(),
            search_query=self.search_var.get(),
        )

        active_count = 0
        overdue_count = 0
        for rec in records:
            if rec["status"] == "Issued":
                active_count += 1
            if rec["is_overdue"]:
                overdue_count += 1
                tag = "overdue"
            elif rec["status"] == "Returned":
                tag = "returned"
            else:
                tag = "issued"

            iid = self.tree.insert(
                "",
                "end",
                values=(
                    f"#{rec['issue_id']}",
                    rec["book_code"],
                    rec["book_title"],
                    rec["student_name"],
                    rec["issue_date"],
                    rec["due_date"],
                    rec["return_date"] or "—",
                    rec["overdue_days"],
                    f"₹{rec['current_fine']}",
                    _format_status_badge(rec["display_status"]),
                ),
                tags=(tag,),
            )
            self._row_record_map[iid] = rec

        self.footer_label.config(
            text=(
                f"Showing {len(records)} record(s)  •  Active: {active_count}  •  "
                f"Overdue: {overdue_count}  •  Click any column header to sort  •  "
                f"Double-click an active row to process return"
            )
        )

    def _clear_filters(self) -> None:
        self.search_var.set("")
        self._set_status_filter("All")

    def _handle_issue_book(self) -> None:
        student = self._student_map.get(self.student_var.get())
        book = self._book_map.get(self.book_var.get())

        if not student:
            messagebox.showwarning("Missing Student", "Please select a registered student.", parent=self)
            return
        if not book:
            messagebox.showwarning("Missing Book", "Please select an available book to issue.", parent=self)
            return

        try:
            receipt = self.db.issue_book(
                book_id=book["id"],
                student_id=student["id"],
                issued_by_id=self.librarian_user["id"],
            )
        except ValidationError as exc:
            messagebox.showerror("Cannot Issue Book", str(exc), parent=self)
            return

        toast = (
            f"Issued [{receipt['book_code']}] {receipt['book_title']} to "
            f"{receipt['student_name']} (Due {receipt['due_date']})."
        )
        self.refresh_data()
        if self.on_data_changed:
            self.on_data_changed(toast)

    def _handle_return_selected(self) -> None:
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo(
                "No Record Selected",
                "Please select an active ('Issued' or 'Overdue') record to return.",
                parent=self,
            )
            return

        rec = self._row_record_map.get(selected[0])
        if not rec:
            return
        if rec["status"] == "Returned":
            messagebox.showinfo(
                "Already Returned",
                f"Issue #{rec['issue_id']} was already returned on {rec['return_date']}.",
                parent=self,
            )
            return

        def _execute_return() -> None:
            try:
                result = self.db.return_book(rec["issue_id"])
            except ValidationError as exc:
                messagebox.showerror("Return Error", str(exc), parent=self)
                return

            toast = (
                f"Returned [{result['book_code']}] {result['book_title']} • "
                f"Fine: ₹{result['fine_amount']} • Copies updated."
            )
            self.refresh_data()
            if self.on_data_changed:
                self.on_data_changed(toast)

        ReturnConfirmDialog(self, rec, on_confirm=_execute_return)


class StudentBorrowingsFrame(tk.Frame):
    """Student view displaying borrowed books, issue/due dates, and fines."""

    def __init__(self, parent: tk.Misc, db: DatabaseManager, student_user: Dict[str, Any]) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.student_user = student_user
        self.filter_var = tk.StringVar(value="Active Loans")
        self._filter_pills: Dict[str, tk.Button] = {}

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        toolbar = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        toolbar.pack(fill="x", pady=(0, 14))

        tk.Label(
            toolbar,
            text="📖  My Borrowed Books & Fine Details",
            font=("Segoe UI", 12, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(side="left")

        pill_box = tk.Frame(toolbar, bg=COLORS["bg"], padx=3, pady=3)
        pill_box.pack(side="right")
        for opt in ("Active Loans", "All History", "Returned"):
            pill = tk.Button(
                pill_box,
                text=opt,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                bd=0,
                padx=12,
                pady=5,
                cursor="hand2",
                command=lambda m=opt: self._set_filter(m),
            )
            pill.pack(side="left", padx=1)
            self._filter_pills[opt] = pill

        table_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        table_card.pack(fill="both", expand=True)

        columns = (
            "issue_id",
            "book_code",
            "book_title",
            "author",
            "issue_date",
            "due_date",
            "return_date",
            "overdue_days",
            "fine",
            "status",
        )
        table_wrap = tk.Frame(table_card, bg=COLORS["card"])
        table_wrap.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(table_wrap, columns=columns, show="headings", selectmode="browse")
        y_scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=y_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        col_defs = {
            "issue_id": ("Issue #", 65, "center"),
            "book_code": ("Book ID", 85, "center"),
            "book_title": ("Book Title", 240, "w"),
            "author": ("Author", 160, "w"),
            "issue_date": ("Issue Date", 95, "center"),
            "due_date": ("Due Date", 95, "center"),
            "return_date": ("Return Date", 95, "center"),
            "overdue_days": ("Overdue Days", 95, "center"),
            "fine": ("Fine (₹)", 80, "center"),
            "status": ("Status", 100, "center"),
        }
        col_labels = {}
        for col, (label, width, anchor) in col_defs.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, minwidth=60)
            col_labels[col] = label

        enable_treeview_sorting(
            self.tree,
            col_labels,
            numeric_cols=("issue_id", "overdue_days", "fine"),
        )

        self.tree.tag_configure("issued", background="#FFFFFF", foreground=COLORS["text"])
        self.tree.tag_configure("overdue", background="#FEF2F2", foreground=COLORS["danger"])
        self.tree.tag_configure("returned", background=COLORS["row_alt"], foreground=COLORS["success"])

        self.summary_label = tk.Label(
            table_card,
            text="",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.summary_label.pack(fill="x", pady=(10, 0))
        self._update_pills()

    def _set_filter(self, mode: str) -> None:
        self.filter_var.set(mode)
        self._update_pills()
        self.refresh_data()

    def _update_pills(self) -> None:
        active = self.filter_var.get()
        for opt, btn in self._filter_pills.items():
            if opt == active:
                btn.config(bg=COLORS["primary"], fg="#FFFFFF")
            else:
                btn.config(bg=COLORS["bg"], fg=COLORS["secondary"])

    def refresh_data(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)

        mode = self.filter_var.get()
        records = self.db.get_student_issue_records(
            self.student_user["id"],
            active_only=(mode == "Active Loans"),
        )
        if mode == "Returned":
            records = [r for r in records if r["status"] == "Returned"]

        for rec in records:
            if rec["is_overdue"]:
                tag = "overdue"
            elif rec["status"] == "Returned":
                tag = "returned"
            else:
                tag = "issued"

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
                    rec["return_date"] or "—",
                    rec["overdue_days"],
                    f"₹{rec['current_fine']}",
                    _format_status_badge(rec["display_status"]),
                ),
                tags=(tag,),
            )

        stats = self.db.get_student_stats(self.student_user["id"])
        self.summary_label.config(
            text=(
                f"Active Loans: {stats['borrowed_count']}/{MAX_ACTIVE_BOOKS}  •  "
                f"Overdue Books: {stats['overdue_count']}  •  "
                f"Current Pending Fine: ₹{stats['pending_fines']}  •  "
                f"Fine Rule: ₹{FINE_PER_OVERDUE_DAY}/overdue day (max ₹{MAX_FINE_PER_BOOK}/book)"
            )
        )
