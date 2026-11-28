"""
main.py - Localhost Web Server & Application Factory for Campus Library Desk.

Initializes the Flask application, connects the SQLite DatabaseManager,
registers modular blueprints (login, dashboard, books, issue_return),
and serves the application on http://127.0.0.1:5000.
"""

from datetime import date
import os
import secrets
from typing import Optional

from flask import Flask, g, session

from books import books_bp
from dashboard import dashboard_bp
from database import DEFAULT_DB_PATH, DatabaseManager
from issue_return import issue_return_bp
from login import login_bp


def create_app(db_path: Optional[str] = None) -> Flask:
    """Create and configure the Campus Library Desk Flask application."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    app = Flask(
        __name__,
        template_folder=os.path.join(base_dir, "templates"),
        static_folder=os.path.join(base_dir, "static"),
    )

    app.config["SECRET_KEY"] = os.environ.get("CAMPUS_LIBRARY_SECRET") or secrets.token_hex(32)
    app.db = DatabaseManager(db_path=db_path or DEFAULT_DB_PATH)

    @app.before_request
    def load_logged_in_user() -> None:
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
        else:
            user = app.db.get_user_by_id(int(user_id))
            if user is None:
                session.clear()
            g.user = user

    @app.context_processor
    def inject_global_template_vars():
        user = g.get("user")
        initials = ""
        if user and user.get("full_name"):
            initials = "".join(p[0].upper() for p in user["full_name"].split()[:2])
        return {
            "current_user": user,
            "user_initials": initials or "U",
            "today_formatted": date.today().strftime("%d %b %Y"),
        }

    app.register_blueprint(login_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(books_bp)
    app.register_blueprint(issue_return_bp)

    return app


if __name__ == "__main__":
    application = create_app()
    port = int(os.environ.get("PORT", 5000))
    print(f"Campus Library Desk running at http://127.0.0.1:{port}")
    application.run(host="127.0.0.1", port=port, debug=False)
