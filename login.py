"""
login.py - Authentication Blueprint & Access Control for Campus Library Desk.

Handles session-based login/logout, role authorization decorators,
and security lockout after 3 consecutive failed login attempts.
"""

from functools import wraps
from typing import Callable

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from database import AuthenticationError, MAX_LOGIN_ATTEMPTS


login_bp = Blueprint("login", __name__)


def login_required(view_func: Callable) -> Callable:
    """Redirect unauthenticated visitors to the login screen."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            return redirect(url_for("login.login_page"))
        return view_func(*args, **kwargs)
    return wrapped


def librarian_required(view_func: Callable) -> Callable:
    """Restrict access to authenticated Librarian accounts."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = g.get("user")
        if user is None:
            return redirect(url_for("login.login_page"))
        if user["role"] != "Librarian":
            flash("Librarian privileges are required to access that section.", "error")
            return redirect(url_for("dashboard.home"))
        return view_func(*args, **kwargs)
    return wrapped


@login_bp.route("/login", methods=["GET", "POST"])
def login_page():
    """Render and process the login page with 3-attempt security lockout."""
    if g.get("user") is not None:
        return redirect(url_for("dashboard.home"))

    failed_attempts = int(session.get("failed_attempts", 0))
    is_blocked = bool(session.get("login_blocked", False))
    error_message = None

    if is_blocked:
        error_message = (
            "Access Blocked: Maximum 3 incorrect login attempts exceeded. "
            "Please restart your browser session or contact the administrator."
        )

    if request.method == "POST":
        if is_blocked:
            return render_template(
                "login.html",
                error_message=error_message,
                failed_attempts=failed_attempts,
                max_attempts=MAX_LOGIN_ATTEMPTS,
                is_blocked=True,
                last_username="",
            ), 403

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        try:
            user = current_app.db.authenticate_user(username, password)
        except AuthenticationError as exc:
            failed_attempts += 1
            session["failed_attempts"] = failed_attempts
            remaining = MAX_LOGIN_ATTEMPTS - failed_attempts

            if remaining <= 0:
                session["login_blocked"] = True
                is_blocked = True
                error_message = (
                    "Access Blocked: Maximum 3 incorrect login attempts exceeded. "
                    "Login has been disabled for this session."
                )
            else:
                error_message = (
                    f"{exc} ({remaining} attempt{'s' if remaining != 1 else ''} remaining)"
                )

            return render_template(
                "login.html",
                error_message=error_message,
                failed_attempts=failed_attempts,
                max_attempts=MAX_LOGIN_ATTEMPTS,
                is_blocked=is_blocked,
                last_username=username,
            ), 401

        # Successful login: reset counters and store user ID in session
        session.pop("failed_attempts", None)
        session.pop("login_blocked", None)
        session["user_id"] = user["id"]
        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("dashboard.home"))

    return render_template(
        "login.html",
        error_message=error_message,
        failed_attempts=failed_attempts,
        max_attempts=MAX_LOGIN_ATTEMPTS,
        is_blocked=is_blocked,
        last_username="",
    )


@login_bp.route("/logout", methods=["GET", "POST"])
def logout():
    """Clear user session and return to the login screen."""
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("login.login_page"))
