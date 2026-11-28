"""
database.py - SQLite Database Layer for Campus Library Desk.

Handles database schema creation, salted password hashing, initial sample data
seeding, and all validated CRUD/transaction operations for users, books, and
book issue/return records.
"""

from contextlib import contextmanager
from datetime import date, datetime, timedelta
import hashlib
import hmac
import os
import secrets
import sqlite3
from typing import Any, Dict, List, Optional, Tuple


# Business policy constants
MAX_ACTIVE_BOOKS = 3
LOAN_DURATION_DAYS = 7
FINE_PER_OVERDUE_DAY = 2
MAX_FINE_PER_BOOK = 50
MAX_LOGIN_ATTEMPTS = 3

BOOK_CATEGORIES = [
    "Computer Science",
    "Software Engineering",
    "Programming",
    "Databases",
    "Systems",
    "Networking",
    "AI & Data Science",
    "Mathematics",
    "General",
]

# Default database file stored in the project directory for persistence
DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "library_desk.db")


class LibraryError(Exception):
    """Base exception for library business logic and database errors."""


class ValidationError(LibraryError):
    """Raised when user input or business rules fail validation."""


class AuthenticationError(LibraryError):
    """Raised when login credentials fail verification."""


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random salt."""
    if not password:
        raise ValidationError("Password cannot be empty.")
    salt_hex = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        120_000,
    )
    return f"{salt_hex}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored 'salt$hash' string."""
    if not password or "$" not in stored_hash:
        return False
    salt_hex, expected_hex = stored_hash.split("$", 1)
    candidate = hash_password(password, salt=salt_hex)
    _, candidate_hex = candidate.split("$", 1)
    return hmac.compare_digest(candidate_hex, expected_hex)


def calculate_overdue_and_fine(
    due_date_str: str,
    reference_date_str: Optional[str] = None,
) -> Tuple[int, int]:
    """
    Calculate overdue days and fine (₹2/day, capped at ₹50) from ISO dates.

    Args:
        due_date_str: Due date in YYYY-MM-DD format.
        reference_date_str: Return date or today's date in YYYY-MM-DD format.

    Returns:
        Tuple of (overdue_days, fine_amount_inr).
    """
    due_dt = date.fromisoformat(due_date_str)
    ref_dt = date.fromisoformat(reference_date_str) if reference_date_str else date.today()
    overdue_days = max(0, (ref_dt - due_dt).days)
    fine_amount = min(MAX_FINE_PER_BOOK, overdue_days * FINE_PER_OVERDUE_DAY)
    return overdue_days, fine_amount


class DatabaseManager:
    """Encapsulates all SQLite connections, schema setup, and library operations."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        self.initialize_database()
        self.seed_initial_data()

    @contextmanager
    def get_connection(self):
        """Provide a transactional SQLite connection with foreign keys enabled."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize_database(self) -> None:
        """Create required tables and indexes if they do not already exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Users table: stores Students and Librarians with hashed passwords
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('Student', 'Librarian')),
                    email TEXT NOT NULL DEFAULT '',
                    department TEXT NOT NULL DEFAULT 'General',
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )

            # Books table: tracks catalogue inventory and availability
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_code TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'General',
                    total_copies INTEGER NOT NULL CHECK (total_copies >= 1),
                    available_copies INTEGER NOT NULL CHECK (
                        available_copies >= 0 AND available_copies <= total_copies
                    ),
                    created_at TEXT NOT NULL
                );
                """
            )

            # Issued Books table: tracks borrowing history, due dates, and fines
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS issued_books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id INTEGER NOT NULL,
                    student_id INTEGER NOT NULL,
                    issued_by INTEGER NOT NULL,
                    issue_date TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    return_date TEXT,
                    fine_amount INTEGER NOT NULL DEFAULT 0 CHECK (fine_amount >= 0),
                    status TEXT NOT NULL CHECK (status IN ('Issued', 'Returned')) DEFAULT 'Issued',
                    FOREIGN KEY (book_id) REFERENCES books (id) ON DELETE RESTRICT,
                    FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE RESTRICT,
                    FOREIGN KEY (issued_by) REFERENCES users (id) ON DELETE RESTRICT
                );
                """
            )

            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_issued_student_status ON issued_books (student_id, status);"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_issued_book_status ON issued_books (book_id, status);"
            )

    def seed_initial_data(self) -> None:
        """Populate demo accounts, sample books, and starter records on first run."""
        now_ts = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Ensure demo accounts exist without overwriting existing user changes
            demo_users = [
                ("admin", "admin123", "Dr. Rajesh Nair", "Librarian", "librarian@campus.edu", "Central Library"),
                ("student", "student123", "Aarav Sharma", "Student", "aarav.sharma@campus.edu", "MCA - Semester III"),
                ("priya", "student123", "Priya Menon", "Student", "priya.menon@campus.edu", "MCA - Semester I"),
            ]
            for username, raw_pw, full_name, role, email, dept in demo_users:
                exists = cursor.execute(
                    "SELECT id FROM users WHERE username = ?", (username,)
                ).fetchone()
                if not exists:
                    cursor.execute(
                        """
                        INSERT INTO users (username, password_hash, full_name, role, email, department, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (username, hash_password(raw_pw), full_name, role, email, dept, now_ts),
                    )

            # Seed sample books only when the catalogue is completely empty
            book_count = cursor.execute("SELECT COUNT(*) FROM books").fetchone()[0]
            if book_count == 0:
                sample_books = [
                    ("BK-101", "Clean Code: A Handbook of Agile Software Craftsmanship", "Robert C. Martin", "Software Engineering", 5, 5),
                    ("BK-102", "Introduction to Algorithms", "Thomas H. Cormen", "Computer Science", 4, 4),
                    ("BK-103", "Database System Concepts", "Abraham Silberschatz", "Databases", 6, 6),
                    ("BK-104", "Operating System Concepts", "Abraham Silberschatz", "Systems", 4, 4),
                    ("BK-105", "Python Crash Course", "Eric Matthes", "Programming", 7, 7),
                    ("BK-106", "Design Patterns: Elements of Reusable Object-Oriented Software", "Erich Gamma", "Software Engineering", 3, 3),
                    ("BK-107", "Computer Networking: A Top-Down Approach", "James F. Kurose", "Networking", 5, 5),
                    ("BK-108", "Artificial Intelligence: A Modern Approach", "Stuart Russell", "AI & Data Science", 3, 3),
                    ("BK-109", "Fluent Python", "Luciano Ramalho", "Programming", 4, 4),
                    ("BK-110", "The Pragmatic Programmer", "David Thomas", "Software Engineering", 4, 4),
                    ("BK-111", "Discrete Mathematics and Its Applications", "Kenneth H. Rosen", "Mathematics", 5, 5),
                    ("BK-112", "Hands-On Machine Learning", "Aurelien Geron", "AI & Data Science", 2, 2),
                ]
                for code, title, author, category, total, avail in sample_books:
                    cursor.execute(
                        """
                        INSERT INTO books (book_code, title, author, category, total_copies, available_copies, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (code, title, author, category, total, avail, now_ts),
                    )

                # Seed realistic starter issue records if none exist
                issue_count = cursor.execute("SELECT COUNT(*) FROM issued_books").fetchone()[0]
                if issue_count == 0:
                    admin_row = cursor.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()
                    student_row = cursor.execute("SELECT id FROM users WHERE username = 'student'").fetchone()
                    priya_row = cursor.execute("SELECT id FROM users WHERE username = 'priya'").fetchone()
                    bk1 = cursor.execute("SELECT id FROM books WHERE book_code = 'BK-101'").fetchone()
                    bk2 = cursor.execute("SELECT id FROM books WHERE book_code = 'BK-103'").fetchone()
                    bk3 = cursor.execute("SELECT id FROM books WHERE book_code = 'BK-105'").fetchone()

                    if admin_row and student_row and priya_row and bk1 and bk2 and bk3:
                        today = date.today()
                        # 1 active loan for 'student' (due in 5 days -> leaves 2 slots open)
                        issue_dt_1 = (today - timedelta(days=2)).isoformat()
                        due_dt_1 = (today + timedelta(days=5)).isoformat()
                        cursor.execute(
                            """
                            INSERT INTO issued_books (book_id, student_id, issued_by, issue_date, due_date, status)
                            VALUES (?, ?, ?, ?, ?, 'Issued')
                            """,
                            (bk1["id"], student_row["id"], admin_row["id"], issue_dt_1, due_dt_1),
                        )
                        cursor.execute(
                            "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
                            (bk1["id"],),
                        )

                        # 1 completed historical return with small fine for 'student'
                        issue_dt_2 = (today - timedelta(days=15)).isoformat()
                        due_dt_2 = (today - timedelta(days=8)).isoformat()
                        ret_dt_2 = (today - timedelta(days=6)).isoformat()
                        cursor.execute(
                            """
                            INSERT INTO issued_books (book_id, student_id, issued_by, issue_date, due_date, return_date, fine_amount, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, 'Returned')
                            """,
                            (bk3["id"], student_row["id"], admin_row["id"], issue_dt_2, due_dt_2, ret_dt_2, 4),
                        )

                        # 1 overdue active loan for 'priya' so Librarian sees an overdue alert immediately
                        issue_dt_3 = (today - timedelta(days=10)).isoformat()
                        due_dt_3 = (today - timedelta(days=3)).isoformat()
                        cursor.execute(
                            """
                            INSERT INTO issued_books (book_id, student_id, issued_by, issue_date, due_date, status)
                            VALUES (?, ?, ?, ?, ?, 'Issued')
                            """,
                            (bk2["id"], priya_row["id"], admin_row["id"], issue_dt_3, due_dt_3),
                        )
                        cursor.execute(
                            "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
                            (bk2["id"],),
                        )

    # ------------------------------------------------------------------
    # Authentication & User Management
    # ------------------------------------------------------------------
    def authenticate_user(self, username: str, password: str) -> Dict[str, Any]:
        """
        Authenticate a user against SQLite.

        Raises AuthenticationError on invalid username or password and increments
        failed_attempts on bad password for an existing user.
        """
        clean_user = (username or "").strip()
        if not clean_user or not password:
            raise AuthenticationError("Please enter both username and password.")

        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ?",
                (clean_user,),
            ).fetchone()

            if row is None:
                raise AuthenticationError("Invalid username or password.")

            if not verify_password(password, row["password_hash"]):
                conn.execute(
                    "UPDATE users SET failed_attempts = failed_attempts + 1 WHERE id = ?",
                    (row["id"],),
                )
                raise AuthenticationError("Invalid username or password.")

            # Reset failed attempts upon successful login
            conn.execute(
                "UPDATE users SET failed_attempts = 0 WHERE id = ?",
                (row["id"],),
            )
            return {
                "id": row["id"],
                "username": row["username"],
                "full_name": row["full_name"],
                "role": row["role"],
                "email": row["email"],
                "department": row["department"],
            }

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve sanitized user profile by ID for active session loading."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT id, username, full_name, role, email, department FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    def create_student(
        self,
        username: str,
        password: str,
        full_name: str,
        email: str = "",
        department: str = "General",
    ) -> int:
        """Register a new Student account with validation and hashed password."""
        clean_user = username.strip()
        clean_name = full_name.strip()
        clean_email = email.strip()
        clean_dept = department.strip() or "General"

        if len(clean_user) < 3:
            raise ValidationError("Username must be at least 3 characters long.")
        if " " in clean_user:
            raise ValidationError("Username cannot contain spaces.")
        if len(password) < 6:
            raise ValidationError("Password must be at least 6 characters long.")
        if not clean_name:
            raise ValidationError("Full name is required.")

        now_ts = datetime.now().isoformat(timespec="seconds")
        pw_hash = hash_password(password)

        try:
            with self.get_connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO users (username, password_hash, full_name, role, email, department, created_at)
                    VALUES (?, ?, ?, 'Student', ?, ?, ?)
                    """,
                    (clean_user, pw_hash, clean_name, clean_email, clean_dept, now_ts),
                )
                return int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise ValidationError(f"Username '{clean_user}' already exists.") from exc

    def get_all_students(self, search_query: str = "") -> List[Dict[str, Any]]:
        """Fetch all registered students along with their active loans and overdue counts."""
        like_term = f"%{search_query.strip()}%"
        today_str = date.today().isoformat()

        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    u.id,
                    u.username,
                    u.full_name,
                    u.email,
                    u.department,
                    u.created_at,
                    COALESCE(SUM(CASE WHEN ib.status = 'Issued' THEN 1 ELSE 0 END), 0) AS active_books,
                    COALESCE(SUM(CASE WHEN ib.status = 'Issued' AND ib.due_date < ? THEN 1 ELSE 0 END), 0) AS overdue_books
                FROM users u
                LEFT JOIN issued_books ib ON u.id = ib.student_id
                WHERE u.role = 'Student'
                  AND (
                      u.username LIKE ?
                      OR u.full_name LIKE ?
                      OR u.department LIKE ?
                      OR u.email LIKE ?
                  )
                GROUP BY u.id
                ORDER BY u.full_name ASC
                """,
                (today_str, like_term, like_term, like_term, like_term),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Book Catalogue Operations
    # ------------------------------------------------------------------
    def _generate_next_book_code(self, conn: sqlite3.Connection) -> str:
        """Generate the next sequential BK-XXX code safely."""
        row = conn.execute("SELECT COALESCE(MAX(id), 0) + 101 AS next_num FROM books").fetchone()
        candidate_num = int(row["next_num"])
        while True:
            code = f"BK-{candidate_num}"
            exists = conn.execute(
                "SELECT 1 FROM books WHERE book_code = ?", (code,)
            ).fetchone()
            if not exists:
                return code
            candidate_num += 1

    def add_book(
        self,
        title: str,
        author: str,
        total_copies: int,
        category: str = "General",
        book_code: Optional[str] = None,
    ) -> int:
        """Add a new book to the catalogue with validation."""
        clean_title = title.strip()
        clean_author = author.strip()
        clean_category = category.strip() or "General"

        if not clean_title:
            raise ValidationError("Book title is required.")
        if not clean_author:
            raise ValidationError("Author name is required.")
        if not isinstance(total_copies, int) or total_copies < 1:
            raise ValidationError("Total copies must be a whole number of at least 1.")

        now_ts = datetime.now().isoformat(timespec="seconds")

        try:
            with self.get_connection() as conn:
                code = (book_code or "").strip().upper() or self._generate_next_book_code(conn)
                cursor = conn.execute(
                    """
                    INSERT INTO books (book_code, title, author, category, total_copies, available_copies, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (code, clean_title, clean_author, clean_category, total_copies, total_copies, now_ts),
                )
                return int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise ValidationError(f"Book ID '{code}' already exists.") from exc

    def update_book(
        self,
        book_id: int,
        title: str,
        author: str,
        total_copies: int,
        category: str = "General",
    ) -> None:
        """Update book metadata and safely adjust available copies."""
        clean_title = title.strip()
        clean_author = author.strip()
        clean_category = category.strip() or "General"

        if not clean_title:
            raise ValidationError("Book title is required.")
        if not clean_author:
            raise ValidationError("Author name is required.")
        if not isinstance(total_copies, int) or total_copies < 1:
            raise ValidationError("Total copies must be at least 1.")

        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
            if row is None:
                raise ValidationError("Selected book was not found.")

            currently_issued = int(row["total_copies"]) - int(row["available_copies"])
            if total_copies < currently_issued:
                raise ValidationError(
                    f"Total copies cannot be less than currently issued copies ({currently_issued})."
                )

            new_available = total_copies - currently_issued
            conn.execute(
                """
                UPDATE books
                SET title = ?, author = ?, category = ?, total_copies = ?, available_copies = ?
                WHERE id = ?
                """,
                (clean_title, clean_author, clean_category, total_copies, new_available, book_id),
            )

    def delete_book(self, book_id: int) -> None:
        """Delete a book if it has no issue history or active loans."""
        with self.get_connection() as conn:
            active = conn.execute(
                "SELECT COUNT(*) FROM issued_books WHERE book_id = ? AND status = 'Issued'",
                (book_id,),
            ).fetchone()[0]
            if active > 0:
                raise ValidationError("Cannot delete a book that is currently issued to students.")

            history = conn.execute(
                "SELECT COUNT(*) FROM issued_books WHERE book_id = ?",
                (book_id,),
            ).fetchone()[0]
            if history > 0:
                raise ValidationError(
                    "Cannot delete a book with existing issue/return audit records."
                )

            cursor = conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
            if cursor.rowcount == 0:
                raise ValidationError("Selected book was not found.")

    def search_books(
        self,
        query: str = "",
        availability_filter: str = "All",
    ) -> List[Dict[str, Any]]:
        """Search books by Book ID, title, author, or category with availability status."""
        clean_q = query.strip()
        like_term = f"%{clean_q}%"

        sql = """
            SELECT
                id,
                book_code,
                title,
                author,
                category,
                total_copies,
                available_copies,
                CASE WHEN available_copies > 0 THEN 'Available' ELSE 'Unavailable' END AS availability_status
            FROM books
            WHERE (
                book_code LIKE ?
                OR CAST(id AS TEXT) LIKE ?
                OR title LIKE ?
                OR author LIKE ?
                OR category LIKE ?
            )
        """
        params: List[Any] = [like_term, like_term, like_term, like_term, like_term]

        if availability_filter == "Available":
            sql += " AND available_copies > 0"
        elif availability_filter == "Unavailable":
            sql += " AND available_copies = 0"

        sql += " ORDER BY id ASC"

        with self.get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_book_by_id(self, book_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a single book record by its primary key ID."""
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    # Book Issue & Return Operations
    # ------------------------------------------------------------------
    def issue_book(
        self,
        book_id: int,
        student_id: int,
        issued_by_id: int,
        issue_date_obj: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Issue a book to a student enforcing:
        - Maximum 3 active books per student
        - Available copies > 0
        - No duplicate active issue of the same book to the same student
        - Automatic issue date and 7-day due date
        """
        issue_dt = issue_date_obj or date.today()
        due_dt = issue_dt + timedelta(days=LOAN_DURATION_DAYS)

        with self.get_connection() as conn:
            student = conn.execute(
                "SELECT id, full_name, role FROM users WHERE id = ?", (student_id,)
            ).fetchone()
            if student is None or student["role"] != "Student":
                raise ValidationError("Please select a valid registered student.")

            book = conn.execute(
                "SELECT id, book_code, title, available_copies FROM books WHERE id = ?",
                (book_id,),
            ).fetchone()
            if book is None:
                raise ValidationError("Selected book does not exist.")
            if int(book["available_copies"]) <= 0:
                raise ValidationError(f"'{book['title']}' has no available copies right now.")

            active_count = conn.execute(
                "SELECT COUNT(*) FROM issued_books WHERE student_id = ? AND status = 'Issued'",
                (student_id,),
            ).fetchone()[0]
            if active_count >= MAX_ACTIVE_BOOKS:
                raise ValidationError(
                    f"{student['full_name']} already has {MAX_ACTIVE_BOOKS} active books (maximum allowed)."
                )

            duplicate = conn.execute(
                """
                SELECT 1 FROM issued_books
                WHERE student_id = ? AND book_id = ? AND status = 'Issued'
                """,
                (student_id, book_id),
            ).fetchone()
            if duplicate is not None:
                raise ValidationError(
                    f"{student['full_name']} already has an active copy of '{book['title']}'."
                )

            cursor = conn.execute(
                """
                INSERT INTO issued_books (book_id, student_id, issued_by, issue_date, due_date, status)
                VALUES (?, ?, ?, ?, ?, 'Issued')
                """,
                (book_id, student_id, issued_by_id, issue_dt.isoformat(), due_dt.isoformat()),
            )
            conn.execute(
                "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
                (book_id,),
            )

            return {
                "issue_id": int(cursor.lastrowid),
                "book_code": book["book_code"],
                "book_title": book["title"],
                "student_name": student["full_name"],
                "issue_date": issue_dt.isoformat(),
                "due_date": due_dt.isoformat(),
            }

    def return_book(
        self,
        issue_id: int,
        return_date_obj: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Return an issued book, calculate overdue days and fine (₹2/day, max ₹50),
        and increment the book's available copies.
        """
        ret_dt = return_date_obj or date.today()
        ret_str = ret_dt.isoformat()

        with self.get_connection() as conn:
            record = conn.execute(
                """
                SELECT ib.*, b.book_code, b.title, u.full_name AS student_name
                FROM issued_books ib
                JOIN books b ON ib.book_id = b.id
                JOIN users u ON ib.student_id = u.id
                WHERE ib.id = ?
                """,
                (issue_id,),
            ).fetchone()

            if record is None:
                raise ValidationError("Issue record not found.")
            if record["status"] == "Returned":
                raise ValidationError("This book has already been returned.")

            overdue_days, fine_amount = calculate_overdue_and_fine(
                record["due_date"], ret_str
            )

            conn.execute(
                """
                UPDATE issued_books
                SET return_date = ?, fine_amount = ?, status = 'Returned'
                WHERE id = ?
                """,
                (ret_str, fine_amount, issue_id),
            )
            conn.execute(
                """
                UPDATE books
                SET available_copies = MIN(total_copies, available_copies + 1)
                WHERE id = ?
                """,
                (record["book_id"],),
            )

            return {
                "issue_id": issue_id,
                "book_code": record["book_code"],
                "book_title": record["title"],
                "student_name": record["student_name"],
                "due_date": record["due_date"],
                "return_date": ret_str,
                "overdue_days": overdue_days,
                "fine_amount": fine_amount,
            }

    def _enrich_issue_rows(self, rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
        """Attach live overdue_days, fine_amount, and overdue flag to issue rows."""
        enriched: List[Dict[str, Any]] = []
        today_str = date.today().isoformat()

        for row in rows:
            item = dict(row)
            if item["status"] == "Issued":
                overdue_days, fine = calculate_overdue_and_fine(item["due_date"], today_str)
                item["overdue_days"] = overdue_days
                item["current_fine"] = fine
                item["is_overdue"] = overdue_days > 0
                item["display_status"] = "Overdue" if overdue_days > 0 else "Issued"
            else:
                overdue_days, _ = calculate_overdue_and_fine(
                    item["due_date"], item["return_date"] or item["due_date"]
                )
                item["overdue_days"] = overdue_days
                item["current_fine"] = int(item["fine_amount"])
                item["is_overdue"] = False
                item["display_status"] = "Returned"
            enriched.append(item)
        return enriched

    def get_all_issue_records(
        self,
        status_filter: str = "All",
        search_query: str = "",
    ) -> List[Dict[str, Any]]:
        """Return complete issue and return records with live overdue/fine calculations."""
        like_term = f"%{search_query.strip()}%"
        today_str = date.today().isoformat()

        sql = """
            SELECT
                ib.id AS issue_id,
                ib.book_id,
                b.book_code,
                b.title AS book_title,
                b.author AS book_author,
                ib.student_id,
                s.username AS student_username,
                s.full_name AS student_name,
                l.full_name AS issued_by_name,
                ib.issue_date,
                ib.due_date,
                ib.return_date,
                ib.fine_amount,
                ib.status
            FROM issued_books ib
            JOIN books b ON ib.book_id = b.id
            JOIN users s ON ib.student_id = s.id
            JOIN users l ON ib.issued_by = l.id
            WHERE (
                b.book_code LIKE ?
                OR b.title LIKE ?
                OR s.full_name LIKE ?
                OR s.username LIKE ?
                OR CAST(ib.id AS TEXT) LIKE ?
            )
        """
        params: List[Any] = [like_term, like_term, like_term, like_term, like_term]

        if status_filter == "Issued":
            sql += " AND ib.status = 'Issued'"
        elif status_filter == "Overdue":
            sql += " AND ib.status = 'Issued' AND ib.due_date < ?"
            params.append(today_str)
        elif status_filter == "Returned":
            sql += " AND ib.status = 'Returned'"

        sql += " ORDER BY CASE WHEN ib.status = 'Issued' THEN 0 ELSE 1 END, ib.id DESC"

        with self.get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return self._enrich_issue_rows(rows)

    def get_student_issue_records(
        self,
        student_id: int,
        active_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """Return issue records for a specific student."""
        sql = """
            SELECT
                ib.id AS issue_id,
                ib.book_id,
                b.book_code,
                b.title AS book_title,
                b.author AS book_author,
                ib.student_id,
                s.username AS student_username,
                s.full_name AS student_name,
                l.full_name AS issued_by_name,
                ib.issue_date,
                ib.due_date,
                ib.return_date,
                ib.fine_amount,
                ib.status
            FROM issued_books ib
            JOIN books b ON ib.book_id = b.id
            JOIN users s ON ib.student_id = s.id
            JOIN users l ON ib.issued_by = l.id
            WHERE ib.student_id = ?
        """
        if active_only:
            sql += " AND ib.status = 'Issued'"
        sql += " ORDER BY CASE WHEN ib.status = 'Issued' THEN 0 ELSE 1 END, ib.id DESC"

        with self.get_connection() as conn:
            rows = conn.execute(sql, (student_id,)).fetchall()
            return self._enrich_issue_rows(rows)

    # ------------------------------------------------------------------
    # Dashboard Analytics
    # ------------------------------------------------------------------
    def get_librarian_stats(self) -> Dict[str, int]:
        """Compute key metrics for the Librarian dashboard."""
        today_str = date.today().isoformat()
        with self.get_connection() as conn:
            book_totals = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_titles,
                    COALESCE(SUM(total_copies), 0) AS total_copies,
                    COALESCE(SUM(available_copies), 0) AS available_copies
                FROM books
                """
            ).fetchone()

            issued_now = conn.execute(
                "SELECT COUNT(*) FROM issued_books WHERE status = 'Issued'"
            ).fetchone()[0]

            overdue_now = conn.execute(
                "SELECT COUNT(*) FROM issued_books WHERE status = 'Issued' AND due_date < ?",
                (today_str,),
            ).fetchone()[0]

            students_count = conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = 'Student'"
            ).fetchone()[0]

            total_collected_fines = conn.execute(
                "SELECT COALESCE(SUM(fine_amount), 0) FROM issued_books WHERE status = 'Returned'"
            ).fetchone()[0]

            return {
                "total_titles": int(book_totals["total_titles"]),
                "total_copies": int(book_totals["total_copies"]),
                "available_copies": int(book_totals["available_copies"]),
                "currently_issued": int(issued_now),
                "overdue_count": int(overdue_now),
                "registered_students": int(students_count),
                "collected_fines": int(total_collected_fines),
            }

    def get_student_stats(self, student_id: int) -> Dict[str, int]:
        """Compute key metrics for the Student dashboard."""
        records = self.get_student_issue_records(student_id, active_only=False)
        active = [r for r in records if r["status"] == "Issued"]
        overdue = [r for r in active if r["is_overdue"]]
        pending_fines = sum(int(r["current_fine"]) for r in active)
        historical_fines = sum(int(r["fine_amount"]) for r in records if r["status"] == "Returned")

        with self.get_connection() as conn:
            avail_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS available_titles,
                    COALESCE(SUM(available_copies), 0) AS available_copies
                FROM books
                WHERE available_copies > 0
                """
            ).fetchone()

        return {
            "available_titles": int(avail_row["available_titles"]),
            "available_copies": int(avail_row["available_copies"]),
            "borrowed_count": len(active),
            "remaining_quota": max(0, MAX_ACTIVE_BOOKS - len(active)),
            "overdue_count": len(overdue),
            "pending_fines": pending_fines,
            "historical_fines": historical_fines,
        }
