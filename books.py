"""
books.py - Book Catalogue Blueprint for Campus Library Desk.

Provides routes for browsing, searching, filtering, adding, updating,
and deleting books in the SQLite catalogue.
"""

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from database import BOOK_CATEGORIES, ValidationError
from login import librarian_required, login_required


books_bp = Blueprint("books", __name__)


@books_bp.route("/books", methods=["GET"])
@login_required
def catalogue():
    """Display the searchable and filterable book catalogue."""
    query = request.args.get("q", "").strip()
    availability = request.args.get("availability", "All")
    category = request.args.get("category", "All")

    books = current_app.db.search_books(query=query, availability_filter=availability)
    if category != "All":
        books = [b for b in books if b["category"].lower() == category.lower()]

    total_available_copies = sum(int(b["available_copies"]) for b in books)

    return render_template(
        "books.html",
        active_nav="books",
        books=books,
        categories=BOOK_CATEGORIES,
        query=query,
        availability=availability,
        selected_category=category,
        total_available_copies=total_available_copies,
    )


@books_bp.route("/books/add", methods=["POST"])
@librarian_required
def add_book():
    """Create a new book in the catalogue."""
    title = request.form.get("title", "")
    author = request.form.get("author", "")
    category = request.form.get("category", "General")
    book_code = request.form.get("book_code", "")
    raw_copies = request.form.get("total_copies", "").strip()

    try:
        copies = int(raw_copies)
    except ValueError:
        flash("Total copies must be a valid whole number.", "error")
        return redirect(url_for("books.catalogue"))

    try:
        current_app.db.add_book(
            title=title,
            author=author,
            total_copies=copies,
            category=category,
            book_code=book_code,
        )
        flash(f"Book '{title.strip()}' added to the catalogue.", "success")
    except ValidationError as exc:
        flash(str(exc), "error")

    return redirect(url_for("books.catalogue"))


@books_bp.route("/books/<int:book_id>/edit", methods=["POST"])
@librarian_required
def edit_book(book_id: int):
    """Update book details and inventory count."""
    title = request.form.get("title", "")
    author = request.form.get("author", "")
    category = request.form.get("category", "General")
    raw_copies = request.form.get("total_copies", "").strip()

    try:
        copies = int(raw_copies)
    except ValueError:
        flash("Total copies must be a valid whole number.", "error")
        return redirect(url_for("books.catalogue"))

    try:
        current_app.db.update_book(
            book_id=book_id,
            title=title,
            author=author,
            total_copies=copies,
            category=category,
        )
        flash("Book details updated successfully.", "success")
    except ValidationError as exc:
        flash(str(exc), "error")

    return redirect(url_for("books.catalogue"))


@books_bp.route("/books/<int:book_id>/delete", methods=["POST"])
@librarian_required
def delete_book(book_id: int):
    """Delete a book if it has no active issues or audit history."""
    try:
        current_app.db.delete_book(book_id)
        flash("Book removed from the catalogue.", "success")
    except ValidationError as exc:
        flash(str(exc), "error")

    return redirect(url_for("books.catalogue"))
