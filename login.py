"""
login.py - Authentication UI for Campus Library Desk (Pure Python + Tkinter).

Provides a modern two-panel desktop login interface with:
- Role-based authentication (Student & Librarian) via SQLite
- Rounded primary Sign In button and focus-ring feedback
- Password visibility toggle
- Security lockout blocking login after 3 incorrect attempts
"""

import tkinter as tk
from typing import Any, Callable, Dict

from books import COLORS, RoundedButton
from database import AuthenticationError, DatabaseManager, MAX_LOGIN_ATTEMPTS


class LoginFrame(tk.Frame):
    """Full-window two-column login screen with 3-attempt lockout protection."""

    def __init__(
        self,
        parent: tk.Misc,
        db: DatabaseManager,
        on_login_success: Callable[[Dict[str, Any]], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.db = db
        self.on_login_success = on_login_success

        self.failed_attempts = 0
        self.is_blocked = False
        self.show_password = False

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=43, minsize=400)
        self.grid_columnconfigure(1, weight=57, minsize=480)

        # --------------------------------------------------------------
        # Left Panel: Dark Navy Branding & System Overview
        # --------------------------------------------------------------
        left_panel = tk.Frame(self, bg=COLORS["navy"], padx=46, pady=44)
        left_panel.grid(row=0, column=0, sticky="nsew")
        left_panel.grid_rowconfigure(4, weight=1)

        logo_canvas = tk.Canvas(
            left_panel, width=64, height=64, bg=COLORS["navy"], highlightthickness=0
        )
        logo_canvas.grid(row=0, column=0, sticky="w", pady=(8, 20))
        logo_canvas.create_oval(2, 2, 62, 62, fill="#1D4ED8", outline="#60A5FA", width=2)
        logo_canvas.create_polygon(
            17, 22, 32, 25, 32, 44, 17, 41,
            fill="#FFFFFF", outline="#E2E8F0", width=1,
        )
        logo_canvas.create_polygon(
            47, 22, 32, 25, 32, 44, 47, 41,
            fill="#DBEAFE", outline="#E2E8F0", width=1,
        )

        tk.Label(
            left_panel,
            text="Campus Library Desk",
            font=("Segoe UI", 24, "bold"),
            fg="#FFFFFF",
            bg=COLORS["navy"],
            anchor="w",
        ).grid(row=1, column=0, sticky="w")

        tk.Label(
            left_panel,
            text="Smart Library Management System",
            font=("Segoe UI", 11),
            fg="#93C5FD",
            bg=COLORS["navy"],
            anchor="w",
        ).grid(row=2, column=0, sticky="w", pady=(4, 28))

        highlights_frame = tk.Frame(left_panel, bg=COLORS["navy"])
        highlights_frame.grid(row=3, column=0, sticky="ew")

        features = [
            ("📚", "Unified Book Catalogue", "Instant search across titles, authors, categories & IDs"),
            ("🔄", "Automated Issue & Return", "7-day loan window & up to 3 active books per student"),
            ("💰", "Smart Fine Engine", "₹2/day overdue calculation capped at ₹50 per book"),
            ("🔐", "Role-Based Portal", "Dedicated workspaces for Students and Librarians"),
        ]
        for idx, (icon, title, desc) in enumerate(features):
            card_row = tk.Frame(
                highlights_frame,
                bg=COLORS["navy_light"],
                highlightbackground=COLORS["navy_border"],
                highlightthickness=1,
                padx=14,
                pady=10,
            )
            card_row.grid(row=idx, column=0, sticky="ew", pady=(0, 10))
            tk.Label(
                card_row, text=icon, font=("Segoe UI Emoji", 13), bg=COLORS["navy_light"], fg="#FFFFFF"
            ).pack(side="left", anchor="n", padx=(0, 12))
            txt_f = tk.Frame(card_row, bg=COLORS["navy_light"])
            txt_f.pack(side="left", fill="x")
            tk.Label(
                txt_f, text=title, font=("Segoe UI", 10, "bold"), fg="#FFFFFF", bg=COLORS["navy_light"], anchor="w"
            ).pack(anchor="w")
            tk.Label(
                txt_f, text=desc, font=("Segoe UI", 9), fg="#CBD5E1", bg=COLORS["navy_light"], anchor="w"
            ).pack(anchor="w")

        footer_badge = tk.Frame(
            left_panel,
            bg=COLORS["navy_light"],
            highlightbackground=COLORS["navy_border"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        footer_badge.grid(row=5, column=0, sticky="ew", pady=(14, 0))

        tk.Label(
            footer_badge,
            text="PYTHON DESKTOP • SQLITE STORAGE",
            font=("Segoe UI", 8, "bold"),
            fg="#60A5FA",
            bg=COLORS["navy_light"],
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            footer_badge,
            text="Secured with salted PBKDF2-HMAC-SHA256 authentication and persistent local storage.",
            font=("Segoe UI", 9),
            fg="#CBD5E1",
            bg=COLORS["navy_light"],
            wraplength=310,
            justify="left",
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))

        # --------------------------------------------------------------
        # Right Panel: Elevated White Sign-In Card
        # --------------------------------------------------------------
        right_panel = tk.Frame(self, bg=COLORS["bg"])
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.grid_rowconfigure(0, weight=1)
        right_panel.grid_rowconfigure(2, weight=1)
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_columnconfigure(2, weight=1)

        card = tk.Frame(
            right_panel,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=42,
            pady=38,
            width=430,
        )
        card.grid(row=1, column=1, padx=32, pady=24, sticky="ew")

        tk.Label(
            card,
            text="Welcome Back",
            font=("Segoe UI", 22, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            card,
            text="Sign in with your Student or Librarian credentials.",
            font=("Segoe UI", 10),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        ).pack(fill="x", pady=(4, 22))

        self.alert_frame = tk.Frame(
            card,
            bg=COLORS["danger_bg"],
            highlightbackground="#FECACA",
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        self.alert_label = tk.Label(
            self.alert_frame,
            text="",
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["danger_hover"],
            bg=COLORS["danger_bg"],
            wraplength=330,
            justify="left",
            anchor="w",
        )
        self.alert_label.pack(fill="x")

        # Username
        tk.Label(
            card,
            text="Username",
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
            anchor="w",
        ).pack(fill="x", pady=(6, 5))

        user_box = tk.Frame(
            card, bg=COLORS["card"], highlightbackground=COLORS["input_border"], highlightthickness=1
        )
        user_box.pack(fill="x", pady=(0, 15))
        self.username_entry = tk.Entry(
            user_box,
            textvariable=self.username_var,
            font=("Segoe UI", 11),
            bg=COLORS["card"],
            fg=COLORS["text"],
            relief="flat",
            bd=0,
        )
        self.username_entry.pack(fill="x", padx=12, pady=10)
        self.username_entry.bind(
            "<FocusIn>",
            lambda _: user_box.config(highlightbackground=COLORS["primary"], highlightthickness=2),
        )
        self.username_entry.bind(
            "<FocusOut>",
            lambda _: user_box.config(highlightbackground=COLORS["input_border"], highlightthickness=1),
        )
        self.username_entry.bind("<Return>", lambda _: self.password_entry.focus_set())

        # Password
        tk.Label(
            card,
            text="Password",
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["card"],
            anchor="w",
        ).pack(fill="x", pady=(0, 5))

        pw_box = tk.Frame(
            card, bg=COLORS["card"], highlightbackground=COLORS["input_border"], highlightthickness=1
        )
        pw_box.pack(fill="x", pady=(0, 10))
        self.password_entry = tk.Entry(
            pw_box,
            textvariable=self.password_var,
            font=("Segoe UI", 11),
            bg=COLORS["card"],
            fg=COLORS["text"],
            relief="flat",
            bd=0,
            show="•",
        )
        self.password_entry.pack(side="left", fill="x", expand=True, padx=(12, 4), pady=10)
        self.password_entry.bind(
            "<FocusIn>",
            lambda _: pw_box.config(highlightbackground=COLORS["primary"], highlightthickness=2),
        )
        self.password_entry.bind(
            "<FocusOut>",
            lambda _: pw_box.config(highlightbackground=COLORS["input_border"], highlightthickness=1),
        )
        self.password_entry.bind("<Return>", lambda _: self._handle_login())

        self.toggle_btn = tk.Button(
            pw_box,
            text="Show",
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["primary"],
            bg=COLORS["card"],
            activebackground=COLORS["primary_soft"],
            activeforeground=COLORS["primary_hover"],
            relief="flat",
            bd=0,
            padx=12,
            cursor="hand2",
            command=self._toggle_password,
        )
        self.toggle_btn.pack(side="right", padx=(0, 4))

        self.attempts_label = tk.Label(
            card,
            text=f"Security policy: Access blocks after {MAX_LOGIN_ATTEMPTS} consecutive failed attempts.",
            font=("Segoe UI", 9),
            fg=COLORS["muted"],
            bg=COLORS["card"],
            anchor="w",
        )
        self.attempts_label.pack(fill="x", pady=(2, 20))

        self.login_btn = RoundedButton(
            card,
            text="Sign In to Library Desk",
            command=self._handle_login,
            variant="primary",
            width=346,
            height=44,
            radius=10,
            parent_bg=COLORS["card"],
        )
        self.login_btn.pack(fill="x")

        self.username_entry.focus_set()

    def _toggle_password(self) -> None:
        self.show_password = not self.show_password
        self.password_entry.config(show="" if self.show_password else "•")
        self.toggle_btn.config(text="Hide" if self.show_password else "Show")

    def _display_error(self, message: str) -> None:
        self.alert_label.config(text=message)
        self.alert_frame.pack_forget()
        children = self.alert_frame.master.winfo_children()
        self.alert_frame.pack(fill="x", pady=(0, 14), before=children[3])

    def _handle_login(self) -> None:
        if self.is_blocked:
            return

        username = self.username_var.get().strip()
        password = self.password_var.get()

        try:
            user = self.db.authenticate_user(username, password)
        except AuthenticationError as exc:
            self.failed_attempts += 1
            remaining = MAX_LOGIN_ATTEMPTS - self.failed_attempts

            if remaining <= 0:
                self.is_blocked = True
                self._display_error(
                    "Access Blocked: Maximum 3 incorrect login attempts exceeded. "
                    "Please restart the application to try again."
                )
                self.attempts_label.config(
                    text="Login disabled for security (3/3 failed attempts).",
                    fg=COLORS["danger_hover"],
                )
                self.username_entry.config(state="disabled")
                self.password_entry.config(state="disabled")
                self.toggle_btn.config(state="disabled")
                self.login_btn.set_disabled(True)
            else:
                self._display_error(f"{exc} ({remaining} attempt{'s' if remaining != 1 else ''} remaining)")
                self.attempts_label.config(
                    text=f"Failed attempts: {self.failed_attempts} / {MAX_LOGIN_ATTEMPTS}",
                    fg=COLORS["danger_hover"],
                )
                self.password_var.set("")
                self.password_entry.focus_set()
            return

        self.failed_attempts = 0
        self.on_login_success(user)
