"""
main.py - Application Entry Point for Campus Library Desk (Pure Python + Tkinter).

Configures high-DPI support, custom window icon, modern ttk widget styling,
and manages window transitions between the Login screen and Role-Based Dashboards.
"""

import ctypes
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, Optional

from books import COLORS
from dashboard import DashboardAppFrame
from database import DatabaseManager
from login import LoginFrame


def enable_windows_dpi_awareness() -> None:
    """Enable crisp text and widget scaling on high-DPI Windows displays."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def create_app_icon() -> tk.PhotoImage:
    """Create a crisp 32x32 Navy & Blue book emblem icon without external assets."""
    icon = tk.PhotoImage(width=32, height=32)
    icon.put(COLORS["navy"], to=(0, 0, 32, 32))
    icon.put("#2563EB", to=(3, 3, 29, 29))
    icon.put("#FFFFFF", to=(7, 8, 15, 24))
    icon.put("#DBEAFE", to=(17, 8, 25, 24))
    icon.put("#1E3A8A", to=(15, 8, 17, 24))
    return icon


def configure_ttk_styles(root: tk.Tk) -> None:
    """Apply clean modern styling to ttk Treeview, Entry, Combobox, and Scrollbars."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Treeview",
        background=COLORS["card"],
        fieldbackground=COLORS["card"],
        foreground=COLORS["text"],
        rowheight=36,
        font=("Segoe UI", 9),
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background="#F8FAFC",
        foreground=COLORS["secondary"],
        font=("Segoe UI", 9, "bold"),
        padding=(10, 9),
        relief="flat",
    )
    style.map("Treeview.Heading", background=[("active", "#E2E8F0")])
    style.map(
        "Treeview",
        background=[("selected", "#DBEAFE")],
        foreground=[("selected", "#1E3A8A")],
    )

    style.configure(
        "Vertical.TScrollbar",
        background="#CBD5E1",
        troughcolor="#F1F5F9",
        bordercolor="#F1F5F9",
        arrowcolor="#475569",
        relief="flat",
    )
    style.map("Vertical.TScrollbar", background=[("active", "#94A3B8")])

    style.configure("TEntry", padding=(8, 6), fieldbackground="#FFFFFF")
    style.configure("TCombobox", padding=(8, 5), fieldbackground="#FFFFFF")
    style.configure("TSpinbox", padding=(8, 5), fieldbackground="#FFFFFF")


class CampusLibraryApp(tk.Tk):
    """Top-level Tkinter application window."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Campus Library Desk – Smart Library Management System")
        self.configure(bg=COLORS["bg"])
        self.minsize(1080, 690)

        self._app_icon = create_app_icon()
        self.iconphoto(True, self._app_icon)

        configure_ttk_styles(self)
        self._center_main_window(1260, 770)

        self.db = DatabaseManager()
        self.current_frame: Optional[tk.Frame] = None

        self.show_login()

    def _center_main_window(self, width: int, height: int) -> None:
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _swap_frame(self, new_frame: tk.Frame) -> None:
        if self.current_frame is not None:
            self.current_frame.destroy()
        self.current_frame = new_frame
        self.current_frame.pack(fill="both", expand=True)

    def show_login(self) -> None:
        top = self.winfo_toplevel()
        top.unbind("<F5>")
        top.unbind("<Control-f>")
        login_view = LoginFrame(self, self.db, on_login_success=self.show_dashboard)
        self._swap_frame(login_view)

    def show_dashboard(self, user: Dict[str, Any]) -> None:
        dashboard_view = DashboardAppFrame(
            self,
            self.db,
            user=user,
            on_logout=self.show_login,
        )
        self._swap_frame(dashboard_view)


def main() -> None:
    """Launch Campus Library Desk."""
    enable_windows_dpi_awareness()
    app = CampusLibraryApp()
    app.mainloop()


if __name__ == "__main__":
    main()
