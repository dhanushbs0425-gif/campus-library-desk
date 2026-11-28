# Campus Library Desk – Smart Library Management System

A pure **Python + Tkinter + SQLite** desktop application for managing campus library operations, book circulation, student accounts, and automated overdue fine calculation — with zero HTML, CSS, JavaScript, or web frameworks.

---

## Features

- **Modern Desktop UI (Pure Tkinter)**: Dark navy sidebar, light-grey workspace, rounded buttons (`RoundedButton`), interactive clickable KPI cards, in-app toast notifications, sortable tables, and custom confirmation modals.
- **Role-Based Authentication (`login.py`)**:
  - Supports **Student** and **Librarian** roles.
  - Passwords stored in SQLite using PBKDF2-HMAC-SHA256 with unique per-user random salts.
  - Blocks login after **3 consecutive incorrect attempts**.
- **Book Catalogue (`books.py`)**:
  - Add, edit, and delete books (Librarian).
  - Live search by Book ID, Title, Author, or Category, plus segmented availability pills.
- **Book Issue & Return Engine (`issue_return.py`)**:
  - Enforces a maximum of **3 active books per student** with a live Canvas progress meter.
  - Automatically generates the **Issue Date** and calculates the **Due Date (+7 days)**.
  - Return confirmation dialog with overdue days and fine calculation (**₹2 per overdue day**, capped at **₹50 per book**) and atomic inventory updates.
- **Role-Specific Dashboards (`dashboard.py`)**:
  - **Librarian Dashboard**: Total books, available copies, currently issued books, registered students, quick actions, and complete issue/return records.
  - **Student Dashboard**: Available books, currently borrowed books, issue/due dates, overdue days, and pending fines.

---

## Project Structure

```text
campus-library-desk/
├── main.py            # Entry point, DPI scaling, icon, ttk styles, window manager
├── database.py        # SQLite schema, PBKDF2 hashing, seeding, validated transactions
├── login.py           # Two-column desktop login UI with 3-attempt lockout
├── books.py           # Rounded UI components, Book Catalogue view & Add/Edit modal
├── issue_return.py    # Issue/Return desk, Return modal & Student Borrowings view
├── dashboard.py       # Sidebar shell, toast notifications, Librarian/Student dashboards
└── README.md          # Setup instructions
```

---

## Setup & Run

- **Requirements**: Python 3.9+ (uses Python standard library only — `tkinter`, `sqlite3`, `hashlib`).
- **Launch**:
  ```bash
  cd campus-library-desk
  python main.py
  ```
