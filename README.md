# Campus Library Desk – Smart Library Management System

A modern **Python + Flask + SQLite** web application running on **localhost** (`http://127.0.0.1:5000`) for managing campus library operations, book circulation, student accounts, and automated overdue fine calculation.

---

## Features

- **Modern Localhost Web UI**: Dark navy sidebar, light slate workspace, clickable KPI dashboard cards, live searchable/sortable tables, segmented filter pills, interactive modals, and toast notifications.
- **Role-Based Authentication (`login.py`)**:
  - Supports **Student** and **Librarian** roles.
  - Passwords are stored securely in SQLite using PBKDF2-HMAC-SHA256 with unique per-user random salts.
  - Blocks login after **3 consecutive incorrect attempts**.
- **Book Catalogue (`books.py`)**:
  - Add, edit, and delete books (Librarian).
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
├── main.py                  # Flask localhost application factory & server runner
├── database.py              # SQLite schema, password hashing, seeding, transactions
├── login.py                 # Authentication blueprint & 3-attempt lockout
├── books.py                 # Book catalogue routes
├── issue_return.py          # Issue, return & student borrowings routes
├── dashboard.py             # Librarian & Student dashboard + student directory routes
├── templates/               # Jinja2 HTML templates
├── static/
│   ├── css/style.css        # Modern UI design system
│   └── js/app.js            # Modals, live search, sorting & quota interactions
└── README.md                # Setup instructions
```

---

## Setup & Run on Localhost

1. Ensure **Python 3.9+** and **Flask** are installed:
   ```bash
   pip install flask
   ```
2. Navigate to the project directory and start the localhost server:
   ```bash
   cd campus-library-desk
   python main.py
   ```
3. Open your browser and visit:
   ```text
   http://127.0.0.1:5000
   ```
