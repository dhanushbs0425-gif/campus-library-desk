"""
issue_return.py - Book Issue, Return & Student Borrowings Blueprint.

Handles:
- Librarian Issue & Return desk (enforces max 3 books/student, auto 7-day due date)
- Automated overdue fine calculation (₹2/overdue day, capped at ₹50)
- Student Borrowed Books & Fines portal
"""

from datetime import date, timedelta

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
    FINE_PER_OVERDUE_DAY,
    LOAN_DURATION_DAYS,
    MAX_ACTIVE_BOOKS,
    MAX_FINE_PER_BOOK,
    ValidationError,
)
from login import librarian_required, login_required


issue_return_bp = Blueprint("issue_return", __name__)


@issue_return_bp.route("/issue-return", methods=["GET"])
@librarian_required
def issue_return_desk():
    """Render the Librarian Issue & Return management page."""
    status_filter = request.args.get("status", "All")
    query = request.args.get("q", "").strip()
    preselect_book_id = request.args.get("book_id", type=int)

    students = current_app.db.get_all_students()
    available_books = current_app.db.search_books(availability_filter="Available")
    records = current_app.db.get_all_issue_records(
        status_filter=status_filter,
        search_query=query,
    )

    today = date.today()
    due_dt = today + timedelta(days=LOAN_DURATION_DAYS)

    return render_template(
        "issue_return.html",
        active_nav="issue_return",
        students=students,
        available_books=available_books,
        records=records,
        status_filter=status_filter,
        query=query,
        preselect_book_id=preselect_book_id,
        today_str=today.isoformat(),
        due_str=due_dt.isoformat(),
        max_active_books=MAX_ACTIVE_BOOKS,
        loan_days=LOAN_DURATION_DAYS,
        fine_per_day=FINE_PER_OVERDUE_DAY,
        max_fine=MAX_FINE_PER_BOOK,
    )


@issue_return_bp.route("/issue", methods=["POST"])
@librarian_required
def issue_book():
    """Issue an available book to a student."""
    student_id = request.form.get("student_id", type=int)
    book_id = request.form.get("book_id", type=int)

    if not student_id or not book_id:
        flash("Please select both a student and an available book.", "error")
        return redirect(url_for("issue_return.issue_return_desk"))

    try:
        receipt = current_app.db.issue_book(
            book_id=book_id,
            student_id=student_id,
            issued_by_id=g.user["id"],
        )
        flash(
            f"Issued [{receipt['book_code']}] {receipt['book_title']} to "
            f"{receipt['student_name']} (Due: {receipt['due_date']}).",
            "success",
        )
    except ValidationError as exc:
        flash(str(exc), "error")

    return redirect(url_for("issue_return.issue_return_desk"))


@issue_return_bp.route("/return/<int:issue_id>", methods=["POST"])
@librarian_required
def return_book(issue_id: int):
    """Process a book return, compute fine, and restore available copies."""
    try:
        result = current_app.db.return_book(issue_id)
        if result["fine_amount"] > 0:
            flash(
                f"Returned [{result['book_code']}] {result['book_title']} "
                f"({result['overdue_days']} overdue day(s) • Fine: ₹{result['fine_amount']}).",
                "info",
            )
        else:
            flash(
                f"Returned [{result['book_code']}] {result['book_title']} on time (No fine).",
                "success",
            )
    except ValidationError as exc:
        flash(str(exc), "error")

    next_url = request.form.get("next") or url_for("issue_return.issue_return_desk")
    return redirect(next_url)


@issue_return_bp.route("/my-books", methods=["GET"])
@login_required
def my_books():
    """Render the Student's borrowed books, due dates, overdue days, and fines."""
    if g.user["role"] != "Student":
        return redirect(url_for("issue_return.issue_return_desk"))

    view_mode = request.args.get("view", "Active")
    records = current_app.db.get_student_issue_records(
        g.user["id"],
        active_only=(view_mode == "Active"),
    )
    if view_mode == "Returned":
        records = [r for r in records if r["status"] == "Returned"]

    stats = current_app.db.get_student_stats(g.user["id"])

    return render_template(
        "my_books.html",
        active_nav="my_books",
        records=records,
        view_mode=view_mode,
        stats=stats,
        max_active_books=MAX_ACTIVE_BOOKS,
        loan_days=LOAN_DURATION_DAYS,
        fine_per_day=FINE_PER_OVERDUE_DAY,
        max_fine=MAX_FINE_PER_BOOK,
    )
