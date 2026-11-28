"""
dashboard.py - Role-Based Dashboard & Student Management Blueprint.

Provides:
- Home route redirecting authenticated users to Librarian or Student dashboard
- Librarian overview with KPI cards and complete circulation records
- Student overview with available books, active loans, due dates, and fines
- Registered Students directory and registration handler
"""

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from database import (
    BOOK_CATEGORIES,
    FINE_PER_OVERDUE_DAY,
    LOAN_DURATION_DAYS,
    MAX_ACTIVE_BOOKS,
    MAX_FINE_PER_BOOK,
    ValidationError,
)
from login import librarian_required, login_required


dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    """Redirect root URL to dashboard or login page."""
    if g.get("user") is not None:
        return redirect(url_for("dashboard.home"))
    return redirect(url_for("login.login_page"))


@dashboard_bp.route("/dashboard")
@login_required
def home():
    """Render the role-specific dashboard."""
    user = g.user
    if user["role"] == "Librarian":
        stats = current_app.db.get_librarian_stats()
        recent_records = current_app.db.get_all_issue_records()[:12]
        return render_template(
            "dashboard_librarian.html",
            active_nav="dashboard",
            stats=stats,
            recent_records=recent_records,
            categories=BOOK_CATEGORIES,
            max_active_books=MAX_ACTIVE_BOOKS,
        )

    stats = current_app.db.get_student_stats(user["id"])
    active_loans = current_app.db.get_student_issue_records(user["id"], active_only=True)
    available_books = current_app.db.search_books(availability_filter="Available")[:6]
    return render_template(
        "dashboard_student.html",
        active_nav="dashboard",
        stats=stats,
        active_loans=active_loans,
        available_books=available_books,
        max_active_books=MAX_ACTIVE_BOOKS,
        loan_days=LOAN_DURATION_DAYS,
        fine_per_day=FINE_PER_OVERDUE_DAY,
        max_fine=MAX_FINE_PER_BOOK,
    )


@dashboard_bp.route("/students", methods=["GET"])
@librarian_required
def students_directory():
    """Display registered students and borrowing quota status."""
    query = request.args.get("q", "").strip()
    students = current_app.db.get_all_students(search_query=query)
    return render_template(
        "students.html",
        active_nav="students",
        students=students,
        query=query,
        max_active_books=MAX_ACTIVE_BOOKS,
    )


@dashboard_bp.route("/students/add", methods=["POST"])
@librarian_required
def add_student():
    """Register a new Student account with hashed password."""
    full_name = request.form.get("full_name", "")
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    department = request.form.get("department", "General")
    email = request.form.get("email", "")

    try:
        current_app.db.create_student(
            username=username,
            password=password,
            full_name=full_name,
            email=email,
            department=department,
        )
        flash(f"Student '{full_name.strip()}' registered successfully.", "success")
    except ValidationError as exc:
        flash(str(exc), "error")

    return redirect(request.form.get("next") or url_for("dashboard.students_directory"))
