# Campus Library Desk – Smart Library Management System

A modern **Python + Flask + SQLite** web application running on **localhost** (`http://127.0.0.1:5000`) for managing campus library operations, book circulation, student accounts, and automated overdue fine calculation.

---

## Tech Stack & Framework

- **Web Framework:** **Flask** (`Flask>=3.0.0`) with modular Flask Blueprints and **Jinja2** templates
- **Database:** **SQLite** (`sqlite3` with foreign keys and transactional integrity)
- **Authentication:** PBKDF2-HMAC-SHA256 salted password hashing (`hashlib`) & Flask session management
- **Frontend:** HTML5, custom CSS3 (`static/css/style.css`), and Vanilla JavaScript (`static/js/app.js`)

---

## Features

- **Modern Flask Web UI**: Dark navy sidebar, light slate workspace, clickable KPI dashboard cards, live searchable/sortable tables, segmented filter pills, interactive modals, and toast notifications.
- **Role-Based Authentication (`login.py`)**:
  - Supports **Student** and **Librarian** roles via Flask Blueprint (`login_bp`).
  - Passwords stored securely in SQLite using PBKDF2-HMAC-SHA256 with unique per-user random salts.
  - Blocks login after **3 consecutive incorrect attempts**.
- **Book Catalogue (`books.py`)**:
  - Add, edit, and delete books (Librarian) via `books_bp`.
  - Live search by Book ID, Title, Author, or Category, plus availability filtering.
- **Book Issue & Return Engine (`issue_return.py`)**:
  - Enforces a maximum of **3 active books per student** with a live quota indicator.
  - Automatically sets the **Issue Date** and **Due Date (+7 days)**.
  - Automated return workflow calculating **₹2 per overdue day**, capped at **₹50 per book**, and restoring available copies in SQLite.
- **Role-Specific Dashboards (`dashboard.py`)**:
  - **Librarian Dashboard**: KPI metrics, quick actions, student registration, and complete issue/return records.
  - **Student Dashboard**: Available books, currently borrowed books, issue/due dates, overdue days, and pending fines.

---

## Project Structure

```text
campus-library-desk/
├── main.py                  # Flask application factory & localhost server runner
├── database.py              # SQLite schema, password hashing, seeding, transactions
├── login.py                 # Flask authentication blueprint & 3-attempt lockout
├── books.py                 # Flask book catalogue blueprint
├── issue_return.py          # Flask issue, return & student borrowings blueprint
├── dashboard.py             # Flask dashboard & student directory blueprint
├── requirements.txt         # Python dependencies (Flask)
├── templates/               # Jinja2 HTML templates
├── static/
│   ├── css/style.css        # Modern UI design system
│   └── js/app.js            # Modals, live search, sorting & quota interactions
└── README.md                # Setup instructions
```

---

## Setup & Run with Flask (Localhost)

1. Ensure **Python 3.9+** is installed, then install **Flask** dependencies:
   ```bash
   cd campus-library-desk
   pip install -r requirements.txt
   ```
2. Start the Flask development server:
   ```bash
   python main.py
   ```
   *(Or run on a custom port if `5000` is in use: `PORT=5001 python main.py` in bash, or `$env:PORT=5001; python main.py` in PowerShell.)*
3. Open your browser and visit:
   ```text
   http://127.0.0.1:5000
   ```

---

## Database Schema (`library_desk.db`)

- **`users`**: `id`, `username`, `password_hash`, `full_name`, `role` (`Student` / `Librarian`), `email`, `department`, `failed_attempts`, `created_at`
- **`books`**: `id`, `book_code`, `title`, `author`, `category`, `total_copies`, `available_copies`, `created_at`
- **`issued_books`**: `id`, `book_id` (FK → `books.id`), `student_id` (FK → `users.id`), `issued_by` (FK → `users.id`), `issue_date`, `due_date`, `return_date`, `fine_amount`, `status`
