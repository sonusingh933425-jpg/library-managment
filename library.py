import csv
import sqlite3
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox, ttk

DB_NAME = "library.db"
LOAN_DAYS = 14
FINE_PER_DAY = 5.0

THEMES = {
    "light": {
        "bg": "#F1F5F9",
        "card": "#FFFFFF",
        "card_alt": "#F8FAFC",
        "header": "#0F172A",
        "header_sub": "#94A3B8",
        "text": "#0F172A",
        "muted": "#475569",
        "border": "#CBD5E1",
        "primary": "#2563EB",
        "primary_hover": "#1D4ED8",
        "success": "#15803D",
        "danger": "#DC2626",
        "danger_bg": "#FEE2E2",
        "warning": "#B45309",
        "sec_bg": "#E2E8F0",
        "sec_hover": "#CBD5E1",
        "sel_bg": "#DBEAFE",
        "sel_fg": "#1E3A8A",
        "tag_overdue_bg": "#FEF2F2",
        "tag_issued_bg": "#EFF6FF",
        "tag_returned_bg": "#F0FDF4",
    },
    "dark": {
        "bg": "#0B1120",
        "card": "#111827",
        "card_alt": "#1E293B",
        "header": "#020617",
        "header_sub": "#94A3B8",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
        "border": "#334155",
        "primary": "#3B82F6",
        "primary_hover": "#2563EB",
        "success": "#22C55E",
        "danger": "#F87171",
        "danger_bg": "#450A0A",
        "warning": "#FBBF24",
        "sec_bg": "#1E293B",
        "sec_hover": "#334155",
        "sel_bg": "#1D4ED8",
        "sel_fg": "#FFFFFF",
        "tag_overdue_bg": "#3B0D11",
        "tag_issued_bg": "#172554",
        "tag_returned_bg": "#052E16",
    },
}


class Database:
    def __init__(self, db_name: str = DB_NAME):
        self.conn = sqlite3.connect(db_name)
        self.conn.row_factory = sqlite3.Row
        self.create_tables()

    def create_tables(self):
        with self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL,
                    isbn TEXT UNIQUE NOT NULL,
                    total_copies INTEGER NOT NULL CHECK (total_copies >= 0),
                    available_copies INTEGER NOT NULL CHECK (available_copies >= 0)
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS members (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    phone TEXT NOT NULL
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id INTEGER NOT NULL,
                    member_id INTEGER NOT NULL,
                    issue_date TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    return_date TEXT,
                    fine_amount REAL DEFAULT 0.0,
                    status TEXT NOT NULL DEFAULT 'Issued',
                    FOREIGN KEY (book_id) REFERENCES books (id),
                    FOREIGN KEY (member_id) REFERENCES members (id)
                )
            """)

    def seed_sample_data(self):
        books = [
            ("Clean Code", "Robert C. Martin", "978-0132350884", 4),
            ("The Pragmatic Programmer", "Andrew Hunt", "978-0135957059", 3),
            ("Designing Data-Intensive Applications", "Martin Kleppmann", "978-1449373320", 2),
            ("Atomic Habits", "James Clear", "978-0735211292", 5),
        ]
        members = [
            ("Aarav Sharma", "aarav.sharma@example.com", "98160-11223"),
            ("Meera Verma", "meera.verma@example.com", "98160-44556"),
            ("Rohan Negi", "rohan.negi@example.com", "98160-77889"),
        ]

        with self.conn:
            for title, author, isbn, copies in books:
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO books (title, author, isbn, total_copies, available_copies)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (title, author, isbn, copies, copies),
                )
            for name, email, phone in members:
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO members (name, email, phone)
                    VALUES (?, ?, ?)
                    """,
                    (name, email, phone),
                )

            tx_count = self.conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
            if tx_count == 0:
                b1 = self.conn.execute("SELECT id FROM books WHERE isbn = '978-0132350884'").fetchone()
                m1 = self.conn.execute("SELECT id FROM members WHERE email = 'aarav.sharma@example.com'").fetchone()
                if b1 and m1:
                    today = datetime.now().date()
                    issue_d = (today - timedelta(days=20)).strftime("%Y-%m-%d")
                    due_d = (today - timedelta(days=6)).strftime("%Y-%m-%d")
                    self.conn.execute(
                        """
                        INSERT INTO transactions (book_id, member_id, issue_date, due_date, status)
                        VALUES (?, ?, ?, ?, 'Issued')
                        """,
                        (b1["id"], m1["id"], issue_d, due_d),
                    )
                    self.conn.execute(
                        "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
                        (b1["id"],),
                    )

    def add_book(self, title: str, author: str, isbn: str, total_copies: int):
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO books (title, author, isbn, total_copies, available_copies)
                VALUES (?, ?, ?, ?, ?)
                """,
                (title, author, isbn, total_copies, total_copies),
            )

    def update_book(self, book_id: int, title: str, author: str, isbn: str, new_total: int):
        book = self.conn.execute(
            "SELECT total_copies, available_copies FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if not book:
            raise ValueError("Book not found.")

        issued_count = book["total_copies"] - book["available_copies"]
        if new_total < issued_count:
            raise ValueError(
                f"Cannot set total copies to {new_total}; {issued_count} copy/copies are currently issued."
            )

        new_available = new_total - issued_count
        with self.conn:
            self.conn.execute(
                """
                UPDATE books
                SET title = ?, author = ?, isbn = ?, total_copies = ?, available_copies = ?
                WHERE id = ?
                """,
                (title, author, isbn, new_total, new_available, book_id),
            )

    def delete_book(self, book_id: int):
        active = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM transactions WHERE book_id = ? AND status = 'Issued'",
            (book_id,),
        ).fetchone()["cnt"]
        if active > 0:
            raise ValueError("Cannot delete a book with active issued copies.")
        with self.conn:
            self.conn.execute("DELETE FROM books WHERE id = ?", (book_id,))

    def get_books(self, search: str = ""):
        query = """
            SELECT id, title, author, isbn, total_copies, available_copies
            FROM books
            WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ?
            ORDER BY id DESC
        """
        pattern = f"%{search}%"
        return self.conn.execute(query, (pattern, pattern, pattern)).fetchall()

    def add_member(self, name: str, email: str, phone: str):
        with self.conn:
            self.conn.execute(
                "INSERT INTO members (name, email, phone) VALUES (?, ?, ?)",
                (name, email, phone),
            )

    def update_member(self, member_id: int, name: str, email: str, phone: str):
        existing = self.conn.execute("SELECT id FROM members WHERE id = ?", (member_id,)).fetchone()
        if not existing:
            raise ValueError("Member not found.")
        with self.conn:
            self.conn.execute(
                "UPDATE members SET name = ?, email = ?, phone = ? WHERE id = ?",
                (name, email, phone, member_id),
            )

    def delete_member(self, member_id: int):
        active = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM transactions WHERE member_id = ? AND status = 'Issued'",
            (member_id,),
        ).fetchone()["cnt"]
        if active > 0:
            raise ValueError("Cannot remove a member who currently has issued books.")
        with self.conn:
            self.conn.execute("DELETE FROM members WHERE id = ?", (member_id,))

    def get_members(self, search: str = ""):
        query = """
            SELECT id, name, email, phone
            FROM members
            WHERE name LIKE ? OR email LIKE ? OR phone LIKE ?
            ORDER BY id DESC
        """
        pattern = f"%{search}%"
        return self.conn.execute(query, (pattern, pattern, pattern)).fetchall()

    def issue_book(self, book_id: int, member_id: int):
        book = self.conn.execute(
            "SELECT available_copies FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if not book:
            raise ValueError("Selected book does not exist.")
        if book["available_copies"] <= 0:
            raise ValueError("No copies available for this book.")

        member = self.conn.execute(
            "SELECT id FROM members WHERE id = ?", (member_id,)
        ).fetchone()
        if not member:
            raise ValueError("Selected member does not exist.")

        now = datetime.now()
        issue_str = now.strftime("%Y-%m-%d")
        due_str = (now + timedelta(days=LOAN_DAYS)).strftime("%Y-%m-%d")

        with self.conn:
            self.conn.execute(
                """
                INSERT INTO transactions (book_id, member_id, issue_date, due_date, status)
                VALUES (?, ?, ?, ?, 'Issued')
                """,
                (book_id, member_id, issue_str, due_str),
            )
            self.conn.execute(
                "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
                (book_id,),
            )

    def return_book(self, transaction_id: int) -> float:
        tx = self.conn.execute(
            "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
        ).fetchone()
        if not tx:
            raise ValueError("Transaction not found.")
        if tx["status"] == "Returned":
            raise ValueError("This book has already been returned.")

        today = datetime.now().date()
        due_date = datetime.strptime(tx["due_date"], "%Y-%m-%d").date()
        overdue_days = max(0, (today - due_date).days)
        fine = round(overdue_days * FINE_PER_DAY, 2)

        with self.conn:
            self.conn.execute(
                """
                UPDATE transactions
                SET return_date = ?, fine_amount = ?, status = 'Returned'
                WHERE id = ?
                """,
                (today.strftime("%Y-%m-%d"), fine, transaction_id),
            )
            self.conn.execute(
                "UPDATE books SET available_copies = available_copies + 1 WHERE id = ?",
                (tx["book_id"],),
            )
        return fine

    def get_transactions(self, search: str = "", filter_mode: str = "All"):
        query = """
            SELECT
                t.id,
                b.title AS book_title,
                m.name AS member_name,
                t.issue_date,
                t.due_date,
                COALESCE(t.return_date, '-') AS return_date,
                t.fine_amount,
                t.status
            FROM transactions t
            JOIN books b ON t.book_id = b.id
            JOIN members m ON t.member_id = m.id
            WHERE (b.title LIKE ? OR m.name LIKE ? OR t.status LIKE ?)
            ORDER BY t.id DESC
        """
        pattern = f"%{search}%"
        rows = self.conn.execute(query, (pattern, pattern, pattern)).fetchall()

        today = datetime.now().date()
        enriched = []
        for r in rows:
            due = datetime.strptime(r["due_date"], "%Y-%m-%d").date()
            if r["status"] == "Issued":
                overdue_days = max(0, (today - due).days)
                display_fine = round(overdue_days * FINE_PER_DAY, 2)
                display_status = "Overdue" if overdue_days > 0 else "Issued"
            else:
                overdue_days = 0
                display_fine = float(r["fine_amount"])
                display_status = "Returned"

            if filter_mode == "Active Loans" and r["status"] != "Issued":
                continue
            if filter_mode == "Overdue Only" and display_status != "Overdue":
                continue

            enriched.append(
                {
                    "id": r["id"],
                    "book_title": r["book_title"],
                    "member_name": r["member_name"],
                    "issue_date": r["issue_date"],
                    "due_date": r["due_date"],
                    "return_date": r["return_date"],
                    "overdue_days": overdue_days,
                    "fine": display_fine,
                    "status": display_status,
                }
            )
        return enriched

    def get_stats(self):
        total_titles = self.conn.execute("SELECT COUNT(*) AS c FROM books").fetchone()["c"]
        total_copies = (
            self.conn.execute("SELECT COALESCE(SUM(total_copies), 0) AS c FROM books").fetchone()["c"]
        )
        avail_copies = (
            self.conn.execute("SELECT COALESCE(SUM(available_copies), 0) AS c FROM books").fetchone()["c"]
        )
        total_members = self.conn.execute("SELECT COUNT(*) AS c FROM members").fetchone()["c"]

        today = datetime.now().date()
        active_rows = self.conn.execute(
            "SELECT due_date FROM transactions WHERE status = 'Issued'"
        ).fetchall()
        active_loans = len(active_rows)
        overdue_count = sum(
            1 for r in active_rows if (today - datetime.strptime(r["due_date"], "%Y-%m-%d").date()).days > 0
        )
        pending_fines = sum(
            max(0, (today - datetime.strptime(r["due_date"], "%Y-%m-%d").date()).days) * FINE_PER_DAY
            for r in active_rows
        )
        collected_fines = (
            self.conn.execute("SELECT COALESCE(SUM(fine_amount), 0.0) AS c FROM transactions WHERE status = 'Returned'")
            .fetchone()["c"]
        )

        return {
            "titles": total_titles,
            "total_copies": total_copies,
            "available_copies": avail_copies,
            "members": total_members,
            "active_loans": active_loans,
            "overdue_count": overdue_count,
            "total_fines": round(float(collected_fines) + pending_fines, 2),
        }


class LibraryApp(tk.Tk):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.theme_name = "light"
        self.c = THEMES[self.theme_name]
        self._buttons = []

        self.title("Library Management System")
        self.geometry("1160x740")
        self.minsize(980, 640)

        self._build_ui()
        self.apply_theme()
        self.refresh_all()

    def make_button(self, parent, text: str, command, kind: str = "primary"):
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
        )
        self._buttons.append((btn, kind))
        return btn

    def _style_buttons(self):
        for btn, kind in self._buttons:
            if kind == "primary":
                bg, fg, hover = self.c["primary"], "#FFFFFF", self.c["primary_hover"]
            elif kind == "danger":
                bg, fg, hover = self.c["danger_bg"], self.c["danger"], self.c["danger"]
            else:
                bg, fg, hover = self.c["sec_bg"], self.c["text"], self.c["sec_hover"]

            btn.configure(
                bg=bg,
                fg=fg,
                activebackground=hover,
                activeforeground="#FFFFFF" if kind == "danger" else fg,
            )

    def _build_ui(self):
        # Top Header
        self.header = tk.Frame(self, padx=20, pady=12)
        self.header.pack(fill="x")

        header_left = tk.Frame(self.header)
        header_left.pack(side="left")
        self._header_frames = [self.header, header_left]

        self.lbl_app_title = tk.Label(
            header_left,
            text="Library Management System",
            font=("Segoe UI", 16, "bold"),
        )
        self.lbl_app_title.pack(anchor="w")

        self.lbl_app_sub = tk.Label(
            header_left,
            text=f"Catalog • Members • Circulation • {LOAN_DAYS}-Day Loan ({FINE_PER_DAY:.0f}/day overdue fine)",
            font=("Segoe UI", 9),
        )
        self.lbl_app_sub.pack(anchor="w")

        header_right = tk.Frame(self.header)
        header_right.pack(side="right")
        self._header_frames.append(header_right)

        self.btn_theme = self.make_button(header_right, "Dark Mode", self.toggle_theme, kind="secondary")
        self.btn_theme.pack(side="left", padx=(0, 8))

        self.btn_export = self.make_button(header_right, "Export CSV", self.handle_export_csv, kind="secondary")
        self.btn_export.pack(side="left", padx=(0, 8))

        self.btn_seed = self.make_button(header_right, "Load Sample Data", self.handle_seed_data, kind="primary")
        self.btn_seed.pack(side="left")

        # KPI Cards Strip (use single int for tk.Frame padx/pady)
        self.kpi_wrap = tk.Frame(self, padx=16, pady=6)
        self.kpi_wrap.pack(fill="x", pady=(6, 0))

        self.kpi_cards = []
        self.kpi_titles = []
        self.kpi_values = {}
        card_defs = [
            ("titles", "Book Titles", "primary"),
            ("available", "Available Copies", "success"),
            ("members", "Registered Members", "text"),
            ("active_loans", "Active Loans", "primary"),
            ("overdue", "Overdue Loans", "danger"),
            ("fines", "Total Fines", "warning"),
        ]

        for idx, (key, label, color_key) in enumerate(card_defs):
            card = tk.Frame(self.kpi_wrap, padx=12, pady=8, highlightthickness=1)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0))
            self.kpi_wrap.columnconfigure(idx, weight=1)

            t_lbl = tk.Label(card, text=label.upper(), font=("Segoe UI", 8, "bold"))
            t_lbl.pack(anchor="w")

            v_lbl = tk.Label(card, text="0", font=("Segoe UI", 14, "bold"))
            v_lbl.pack(anchor="w", pady=(2, 0))

            self.kpi_cards.append(card)
            self.kpi_titles.append(t_lbl)
            self.kpi_values[key] = (v_lbl, color_key)

        # Notebook Tabs
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=16, pady=10)

        self.books_tab = tk.Frame(self.notebook, padx=10, pady=10)
        self.members_tab = tk.Frame(self.notebook, padx=10, pady=10)
        self.circulation_tab = tk.Frame(self.notebook, padx=10, pady=10)

        self.notebook.add(self.books_tab, text="  Books Catalog  ")
        self.notebook.add(self.members_tab, text="  Members  ")
        self.notebook.add(self.circulation_tab, text="  Issue / Return & Fines  ")

        self._build_books_tab()
        self._build_members_tab()
        self._build_circulation_tab()

        # Status Bar
        self.statusbar = tk.Frame(self, padx=16, pady=6)
        self.statusbar.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="Ready.")
        self.lbl_status = tk.Label(self.statusbar, textvariable=self.status_var, font=("Segoe UI", 8))
        self.lbl_status.pack(side="left")

    def toggle_theme(self):
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.c = THEMES[self.theme_name]
        self.btn_theme.configure(text="Light Mode" if self.theme_name == "dark" else "Dark Mode")
        self.apply_theme()
        self.refresh_all()
        self.set_status(f"Switched to {self.theme_name} mode.")

    def apply_theme(self):
        c = self.c
        self.configure(bg=c["bg"])

        for f in self._header_frames:
            f.configure(bg=c["header"])
        self.lbl_app_title.configure(bg=c["header"], fg="#FFFFFF")
        self.lbl_app_sub.configure(bg=c["header"], fg=c["header_sub"])

        self.kpi_wrap.configure(bg=c["bg"])
        for card in self.kpi_cards:
            card.configure(bg=c["card"], highlightbackground=c["border"])
        for t_lbl in self.kpi_titles:
            t_lbl.configure(bg=c["card"], fg=c["muted"])
        for v_lbl, color_key in self.kpi_values.values():
            v_lbl.configure(bg=c["card"], fg=c[color_key])

        for tab in (self.books_tab, self.members_tab, self.circulation_tab):
            tab.configure(bg=c["bg"])

        for panel in getattr(self, "_panel_frames", []):
            panel.configure(bg=c["card"], highlightbackground=c["border"])
        for lbl in getattr(self, "_card_labels", []):
            lbl.configure(bg=c["card"], fg=c["text"])
        for lbl in getattr(self, "_muted_labels", []):
            lbl.configure(bg=c["card"], fg=c["muted"])

        self.style.configure("TNotebook", background=c["bg"], borderwidth=0)
        self.style.configure(
            "TNotebook.Tab",
            background=c["sec_bg"],
            foreground=c["muted"],
            padding=[16, 8],
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", c["card"])],
            foreground=[("selected", c["primary"])],
        )

        self.style.configure(
            "Treeview",
            background=c["card"],
            foreground=c["text"],
            fieldbackground=c["card"],
            rowheight=28,
            font=("Segoe UI", 9),
            bordercolor=c["border"],
        )
        self.style.configure(
            "Treeview.Heading",
            background=c["sec_bg"],
            foreground=c["text"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padding=(6, 6),
        )
        self.style.map(
            "Treeview",
            background=[("selected", c["sel_bg"])],
            foreground=[("selected", c["sel_fg"])],
        )

        if hasattr(self, "books_tree"):
            self.books_tree.tag_configure("odd", background=c["card_alt"], foreground=c["text"])
            self.books_tree.tag_configure("even", background=c["card"], foreground=c["text"])
            self.books_tree.tag_configure("out_of_stock", foreground=c["danger"])

        if hasattr(self, "members_tree"):
            self.members_tree.tag_configure("odd", background=c["card_alt"], foreground=c["text"])
            self.members_tree.tag_configure("even", background=c["card"], foreground=c["text"])

        if hasattr(self, "tx_tree"):
            self.tx_tree.tag_configure("overdue", background=c["tag_overdue_bg"], foreground=c["danger"])
            self.tx_tree.tag_configure("issued", background=c["tag_issued_bg"], foreground=c["primary"])
            self.tx_tree.tag_configure("returned", background=c["tag_returned_bg"], foreground=c["success"])

        self._style_buttons()

        self.statusbar.configure(bg=c["sec_bg"])
        self.lbl_status.configure(bg=c["sec_bg"], fg=c["muted"])

    def _register_card(self, parent, title: str | None = None):
        if not hasattr(self, "_panel_frames"):
            self._panel_frames = []
            self._card_labels = []
            self._muted_labels = []

        frame = tk.Frame(parent, padx=12, pady=10, highlightthickness=1)
        self._panel_frames.append(frame)

        body = tk.Frame(frame)
        body.pack(fill="both", expand=True)
        self._panel_frames.append(body)

        if title:
            lbl = tk.Label(body, text=title, font=("Segoe UI", 10, "bold"))
            lbl.pack(anchor="w", pady=(0, 8))
            self._card_labels.append(lbl)

        inner = tk.Frame(body)
        inner.pack(fill="both", expand=True)
        self._panel_frames.append(inner)
        return frame, inner

    def _label(self, parent, text: str, muted: bool = False):
        lbl = tk.Label(parent, text=text, font=("Segoe UI", 9))
        if muted:
            self._muted_labels.append(lbl)
        else:
            self._card_labels.append(lbl)
        return lbl

    def set_status(self, msg: str):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.status_var.set(f"[{stamp}] {msg}")

    def handle_seed_data(self):
        self.db.seed_sample_data()
        self.refresh_all()
        self.set_status("Sample books, members, and an overdue loan loaded.")
        messagebox.showinfo("Sample Data", "Sample books, members, and loan records are ready.")

    def handle_export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="library_transactions.csv",
        )
        if not path:
            return
        rows = self.db.get_transactions(search="", filter_mode="All")
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                ["Loan ID", "Book Title", "Member", "Issue Date", "Due Date", "Return Date", "Overdue Days", "Fine", "Status"]
            )
            for r in rows:
                writer.writerow(
                    [
                        r["id"],
                        r["book_title"],
                        r["member_name"],
                        r["issue_date"],
                        r["due_date"],
                        r["return_date"],
                        r["overdue_days"],
                        f"{r['fine']:.2f}",
                        r["status"],
                    ]
                )
        self.set_status(f"Exported {len(rows)} transaction(s) to CSV.")
        messagebox.showinfo("Export Complete", f"Saved {len(rows)} transaction record(s) to:\n{path}")

    # ---------------- BOOKS TAB ----------------
    def _build_books_tab(self):
        form_card, form = self._register_card(self.books_tab, "Add New Book")
        form_card.pack(fill="x", pady=(0, 10))

        self.book_title_var = tk.StringVar()
        self.book_author_var = tk.StringVar()
        self.book_isbn_var = tk.StringVar()
        self.book_copies_var = tk.StringVar(value="1")

        self._label(form, "Title").grid(row=0, column=0, padx=(0, 6), pady=4, sticky="w")
        ttk.Entry(form, textvariable=self.book_title_var, width=26).grid(row=0, column=1, padx=(0, 12), pady=4)

        self._label(form, "Author").grid(row=0, column=2, padx=(0, 6), pady=4, sticky="w")
        ttk.Entry(form, textvariable=self.book_author_var, width=22).grid(row=0, column=3, padx=(0, 12), pady=4)

        self._label(form, "ISBN").grid(row=0, column=4, padx=(0, 6), pady=4, sticky="w")
        ttk.Entry(form, textvariable=self.book_isbn_var, width=18).grid(row=0, column=5, padx=(0, 12), pady=4)

        self._label(form, "Copies").grid(row=0, column=6, padx=(0, 6), pady=4, sticky="w")
        ttk.Entry(form, textvariable=self.book_copies_var, width=7).grid(row=0, column=7, padx=(0, 12), pady=4)

        self.make_button(form, "+ Add Book", self.handle_add_book, kind="primary").grid(row=0, column=8, padx=4, pady=4)

        table_card, table_area = self._register_card(self.books_tab)
        table_card.pack(fill="both", expand=True)

        toolbar = tk.Frame(table_area)
        toolbar.pack(fill="x", pady=(0, 8))
        self._panel_frames.append(toolbar)

        self.book_search_var = tk.StringVar()
        self.book_search_var.trace_add("write", lambda *_: self.refresh_books())

        self._label(toolbar, "Search:").pack(side="left", padx=(0, 6))
        ttk.Entry(toolbar, textvariable=self.book_search_var, width=32).pack(side="left")
        self.make_button(toolbar, "Clear", lambda: self.book_search_var.set(""), kind="secondary").pack(
            side="left", padx=(6, 0)
        )

        self.make_button(toolbar, "Delete Selected", self.handle_delete_book, kind="danger").pack(side="right")
        self.make_button(toolbar, "Edit Selected", self.handle_edit_book, kind="secondary").pack(
            side="right", padx=(0, 8)
        )

        columns = ("id", "title", "author", "isbn", "total", "available")
        self.books_tree = ttk.Treeview(table_area, columns=columns, show="headings")
        headings = {
            "id": ("ID", 60),
            "title": ("Book Title", 310),
            "author": ("Author", 210),
            "isbn": ("ISBN", 160),
            "total": ("Total", 90),
            "available": ("Available", 100),
        }
        for col, (text, width) in headings.items():
            self.books_tree.heading(col, text=text)
            self.books_tree.column(col, width=width, anchor="center" if col in ("id", "total", "available") else "w")

        self.books_tree.pack(fill="both", expand=True)

    def handle_add_book(self):
        title = self.book_title_var.get().strip()
        author = self.book_author_var.get().strip()
        isbn = self.book_isbn_var.get().strip()
        copies_raw = self.book_copies_var.get().strip()

        if not title or not author or not isbn:
            messagebox.showwarning("Missing Info", "Please fill in Title, Author, and ISBN.")
            return
        try:
            copies = int(copies_raw)
            if copies <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Invalid Copies", "Total copies must be a positive whole number.")
            return

        try:
            self.db.add_book(title, author, isbn, copies)
            self.book_title_var.set("")
            self.book_author_var.set("")
            self.book_isbn_var.set("")
            self.book_copies_var.set("1")
            self.refresh_all()
            self.set_status(f"Added book '{title}'.")
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate ISBN", f"A book with ISBN '{isbn}' already exists.")

    def handle_edit_book(self):
        selected = self.books_tree.selection()
        if not selected:
            messagebox.showwarning("Select Book", "Please select a book to edit.")
            return

        vals = self.books_tree.item(selected[0], "values")
        book_id, cur_title, cur_author, cur_isbn, cur_total, _ = (
            int(vals[0]),
            vals[1],
            vals[2],
            vals[3],
            int(vals[4]),
            int(vals[5]),
        )

        win = tk.Toplevel(self)
        win.title(f"Edit Book #{book_id}")
        win.geometry("380x230")
        win.resizable(False, False)
        win.configure(bg=self.c["card"])
        win.grab_set()

        t_var = tk.StringVar(value=cur_title)
        a_var = tk.StringVar(value=cur_author)
        i_var = tk.StringVar(value=cur_isbn)
        c_var = tk.StringVar(value=str(cur_total))

        grid = tk.Frame(win, bg=self.c["card"], padx=16, pady=14)
        grid.pack(fill="both", expand=True)

        for idx, (label_txt, var) in enumerate([
            ("Title:", t_var),
            ("Author:", a_var),
            ("ISBN:", i_var),
            ("Total Copies:", c_var),
        ]):
            tk.Label(grid, text=label_txt, bg=self.c["card"], fg=self.c["text"], font=("Segoe UI", 9)).grid(
                row=idx, column=0, sticky="w", pady=5, padx=(0, 10)
            )
            ttk.Entry(grid, textvariable=var, width=28).grid(row=idx, column=1, pady=5)

        def save_changes():
            new_t = t_var.get().strip()
            new_a = a_var.get().strip()
            new_i = i_var.get().strip()
            if not new_t or not new_a or not new_i:
                messagebox.showwarning("Missing Info", "Title, Author, and ISBN cannot be empty.", parent=win)
                return
            try:
                new_c = int(c_var.get().strip())
                if new_c <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid Copies", "Total copies must be a positive integer.", parent=win)
                return

            try:
                self.db.update_book(book_id, new_t, new_a, new_i, new_c)
                self.refresh_all()
                self.set_status(f"Updated book #{book_id} ('{new_t}').")
                win.destroy()
            except sqlite3.IntegrityError:
                messagebox.showerror("Duplicate ISBN", f"ISBN '{new_i}' belongs to another book.", parent=win)
            except ValueError as exc:
                messagebox.showerror("Update Failed", str(exc), parent=win)

        btn_row = tk.Frame(grid, bg=self.c["card"])
        btn_row.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))

        save_btn = tk.Button(
            btn_row,
            text="Save",
            command=save_changes,
            bg=self.c["primary"],
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
        )
        save_btn.pack(side="right", padx=(8, 0))

        cancel_btn = tk.Button(
            btn_row,
            text="Cancel",
            command=win.destroy,
            bg=self.c["sec_bg"],
            fg=self.c["text"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        )
        cancel_btn.pack(side="right")

    def handle_delete_book(self):
        selected = self.books_tree.selection()
        if not selected:
            messagebox.showwarning("Select Book", "Please select a book to delete.")
            return
        book_id = int(self.books_tree.item(selected[0], "values")[0])
        try:
            self.db.delete_book(book_id)
            self.refresh_all()
            self.set_status(f"Deleted book ID {book_id}.")
        except ValueError as exc:
            messagebox.showerror("Cannot Delete", str(exc))

    def refresh_books(self):
        for row in self.books_tree.get_children():
            self.books_tree.delete(row)
        for idx, b in enumerate(self.db.get_books(self.book_search_var.get().strip())):
            tags = ["odd" if idx % 2 else "even"]
            if b["available_copies"] == 0:
                tags.append("out_of_stock")
            self.books_tree.insert(
                "",
                "end",
                values=(b["id"], b["title"], b["author"], b["isbn"], b["total_copies"], b["available_copies"]),
                tags=tags,
            )

    # ---------------- MEMBERS TAB ----------------
    def _build_members_tab(self):
        form_card, form = self._register_card(self.members_tab, "Register New Member")
        form_card.pack(fill="x", pady=(0, 10))

        self.member_name_var = tk.StringVar()
        self.member_email_var = tk.StringVar()
        self.member_phone_var = tk.StringVar()

        self._label(form, "Full Name").grid(row=0, column=0, padx=(0, 6), pady=4, sticky="w")
        ttk.Entry(form, textvariable=self.member_name_var, width=28).grid(row=0, column=1, padx=(0, 12), pady=4)

        self._label(form, "Email").grid(row=0, column=2, padx=(0, 6), pady=4, sticky="w")
        ttk.Entry(form, textvariable=self.member_email_var, width=30).grid(row=0, column=3, padx=(0, 12), pady=4)

        self._label(form, "Phone").grid(row=0, column=4, padx=(0, 6), pady=4, sticky="w")
        ttk.Entry(form, textvariable=self.member_phone_var, width=20).grid(row=0, column=5, padx=(0, 12), pady=4)

        self.make_button(form, "+ Register Member", self.handle_add_member, kind="primary").grid(
            row=0, column=6, padx=4, pady=4
        )

        table_card, table_area = self._register_card(self.members_tab)
        table_card.pack(fill="both", expand=True)

        toolbar = tk.Frame(table_area)
        toolbar.pack(fill="x", pady=(0, 8))
        self._panel_frames.append(toolbar)

        self.member_search_var = tk.StringVar()
        self.member_search_var.trace_add("write", lambda *_: self.refresh_members())

        self._label(toolbar, "Search:").pack(side="left", padx=(0, 6))
        ttk.Entry(toolbar, textvariable=self.member_search_var, width=32).pack(side="left")
        self.make_button(toolbar, "Clear", lambda: self.member_search_var.set(""), kind="secondary").pack(
            side="left", padx=(6, 0)
        )

        self.make_button(toolbar, "Remove Selected", self.handle_delete_member, kind="danger").pack(side="right")
        self.make_button(toolbar, "Edit Selected", self.handle_edit_member, kind="secondary").pack(
            side="right", padx=(0, 8)
        )

        columns = ("id", "name", "email", "phone")
        self.members_tree = ttk.Treeview(table_area, columns=columns, show="headings")
        for col, text, width in [
            ("id", "ID", 70),
            ("name", "Member Name", 280),
            ("email", "Email Address", 320),
            ("phone", "Phone Number", 200),
        ]:
            self.members_tree.heading(col, text=text)
            self.members_tree.column(col, width=width, anchor="center" if col == "id" else "w")

        self.members_tree.pack(fill="both", expand=True)

    def handle_add_member(self):
        name = self.member_name_var.get().strip()
        email = self.member_email_var.get().strip()
        phone = self.member_phone_var.get().strip()

        if not name or not email or not phone:
            messagebox.showwarning("Missing Info", "Please fill in Name, Email, and Phone.")
            return

        try:
            self.db.add_member(name, email, phone)
            self.member_name_var.set("")
            self.member_email_var.set("")
            self.member_phone_var.set("")
            self.refresh_all()
            self.set_status(f"Registered member '{name}'.")
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate Email", f"A member with email '{email}' already exists.")

    def handle_edit_member(self):
        selected = self.members_tree.selection()
        if not selected:
            messagebox.showwarning("Select Member", "Please select a member to edit.")
            return

        vals = self.members_tree.item(selected[0], "values")
        member_id, cur_name, cur_email, cur_phone = int(vals[0]), vals[1], vals[2], vals[3]

        win = tk.Toplevel(self)
        win.title(f"Edit Member #{member_id}")
        win.geometry("380x200")
        win.resizable(False, False)
        win.configure(bg=self.c["card"])
        win.grab_set()

        n_var = tk.StringVar(value=cur_name)
        e_var = tk.StringVar(value=cur_email)
        p_var = tk.StringVar(value=cur_phone)

        grid = tk.Frame(win, bg=self.c["card"], padx=16, pady=14)
        grid.pack(fill="both", expand=True)

        for idx, (label_txt, var) in enumerate([
            ("Full Name:", n_var),
            ("Email:", e_var),
            ("Phone:", p_var),
        ]):
            tk.Label(grid, text=label_txt, bg=self.c["card"], fg=self.c["text"], font=("Segoe UI", 9)).grid(
                row=idx, column=0, sticky="w", pady=6, padx=(0, 10)
            )
            ttk.Entry(grid, textvariable=var, width=28).grid(row=idx, column=1, pady=6)

        def save_changes():
            new_n = n_var.get().strip()
            new_e = e_var.get().strip()
            new_p = p_var.get().strip()
            if not new_n or not new_e or not new_p:
                messagebox.showwarning("Missing Info", "Name, Email, and Phone cannot be empty.", parent=win)
                return
            try:
                self.db.update_member(member_id, new_n, new_e, new_p)
                self.refresh_all()
                self.set_status(f"Updated member #{member_id} ('{new_n}').")
                win.destroy()
            except sqlite3.IntegrityError:
                messagebox.showerror("Duplicate Email", f"Email '{new_e}' belongs to another member.", parent=win)
            except ValueError as exc:
                messagebox.showerror("Update Failed", str(exc), parent=win)

        btn_row = tk.Frame(grid, bg=self.c["card"])
        btn_row.grid(row=3, column=0, columnspan=2, sticky="e", pady=(12, 0))

        save_btn = tk.Button(
            btn_row,
            text="Save",
            command=save_changes,
            bg=self.c["primary"],
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
        )
        save_btn.pack(side="right", padx=(8, 0))

        cancel_btn = tk.Button(
            btn_row,
            text="Cancel",
            command=win.destroy,
            bg=self.c["sec_bg"],
            fg=self.c["text"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        )
        cancel_btn.pack(side="right")

    def handle_delete_member(self):
        selected = self.members_tree.selection()
        if not selected:
            messagebox.showwarning("Select Member", "Please select a member to remove.")
            return
        member_id = int(self.members_tree.item(selected[0], "values")[0])
        try:
            self.db.delete_member(member_id)
            self.refresh_all()
            self.set_status(f"Removed member ID {member_id}.")
        except ValueError as exc:
            messagebox.showerror("Cannot Remove", str(exc))

    def refresh_members(self):
        for row in self.members_tree.get_children():
            self.members_tree.delete(row)
        for idx, m in enumerate(self.db.get_members(self.member_search_var.get().strip())):
            tag = "odd" if idx % 2 else "even"
            self.members_tree.insert("", "end", values=(m["id"], m["name"], m["email"], m["phone"]), tags=(tag,))

    # ---------------- ISSUE / RETURN TAB ----------------
    def _build_circulation_tab(self):
        issue_card, issue_box = self._register_card(
            self.circulation_tab,
            f"Issue a Book ({LOAN_DAYS}-Day Loan Period | {FINE_PER_DAY:.0f}/day Overdue Fine)",
        )
        issue_card.pack(fill="x", pady=(0, 10))

        self.issue_book_var = tk.StringVar()
        self.issue_member_var = tk.StringVar()

        self._label(issue_box, "Book").grid(row=0, column=0, padx=(0, 6), pady=4, sticky="w")
        self.book_combo = ttk.Combobox(issue_box, textvariable=self.issue_book_var, state="readonly", width=42)
        self.book_combo.grid(row=0, column=1, padx=(0, 14), pady=4)

        self._label(issue_box, "Member").grid(row=0, column=2, padx=(0, 6), pady=4, sticky="w")
        self.member_combo = ttk.Combobox(issue_box, textvariable=self.issue_member_var, state="readonly", width=36)
        self.member_combo.grid(row=0, column=3, padx=(0, 14), pady=4)

        self.make_button(issue_box, "Issue Book", self.handle_issue_book, kind="primary").grid(
            row=0, column=4, padx=4, pady=4
        )

        table_card, table_area = self._register_card(self.circulation_tab)
        table_card.pack(fill="both", expand=True)

        toolbar = tk.Frame(table_area)
        toolbar.pack(fill="x", pady=(0, 8))
        self._panel_frames.append(toolbar)

        self.tx_search_var = tk.StringVar()
        self.tx_search_var.trace_add("write", lambda *_: self.refresh_transactions())
        self.tx_filter_var = tk.StringVar(value="All")

        self._label(toolbar, "Search:").pack(side="left", padx=(0, 6))
        ttk.Entry(toolbar, textvariable=self.tx_search_var, width=26).pack(side="left", padx=(0, 14))

        self._label(toolbar, "Filter:").pack(side="left", padx=(0, 6))
        filter_combo = ttk.Combobox(
            toolbar,
            textvariable=self.tx_filter_var,
            values=["All", "Active Loans", "Overdue Only"],
            state="readonly",
            width=16,
        )
        filter_combo.pack(side="left")
        filter_combo.bind("<<ComboboxSelected>>", lambda *_: self.refresh_transactions())

        self.make_button(toolbar, "Return Selected Book", self.handle_return_book, kind="primary").pack(side="right")

        columns = ("id", "book", "member", "issue_date", "due_date", "return_date", "overdue", "fine", "status")
        self.tx_tree = ttk.Treeview(table_area, columns=columns, show="headings")
        col_defs = [
            ("id", "Loan ID", 65),
            ("book", "Book Title", 220),
            ("member", "Member", 150),
            ("issue_date", "Issued", 95),
            ("due_date", "Due Date", 95),
            ("return_date", "Returned", 95),
            ("overdue", "Overdue (d)", 85),
            ("fine", "Fine", 80),
            ("status", "Status", 95),
        ]
        for col, text, width in col_defs:
            self.tx_tree.heading(col, text=text)
            self.tx_tree.column(col, width=width, anchor="w" if col in ("book", "member") else "center")

        self.tx_tree.pack(fill="both", expand=True)

    def refresh_combos(self):
        available_books = [
            f"{b['id']} | {b['title']} ({b['available_copies']} avail)"
            for b in self.db.get_books()
            if b["available_copies"] > 0
        ]
        self.book_combo["values"] = available_books
        if available_books and self.issue_book_var.get() not in available_books:
            self.issue_book_var.set(available_books[0])
        elif not available_books:
            self.issue_book_var.set("")

        members = [f"{m['id']} | {m['name']} ({m['email']})" for m in self.db.get_members()]
        self.member_combo["values"] = members
        if members and self.issue_member_var.get() not in members:
            self.issue_member_var.set(members[0])
        elif not members:
            self.issue_member_var.set("")

    def handle_issue_book(self):
        book_sel = self.issue_book_var.get()
        member_sel = self.issue_member_var.get()
        if not book_sel or not member_sel:
            messagebox.showwarning("Incomplete Selection", "Please select both an available book and a member.")
            return

        book_id = int(book_sel.split("|", 1)[0].strip())
        member_id = int(member_sel.split("|", 1)[0].strip())

        try:
            self.db.issue_book(book_id, member_id)
            self.refresh_all()
            self.set_status(f"Issued book ID {book_id} to member ID {member_id}.")
            messagebox.showinfo("Book Issued", f"Book issued for {LOAN_DAYS} days.")
        except ValueError as exc:
            messagebox.showerror("Issue Failed", str(exc))

    def handle_return_book(self):
        selected = self.tx_tree.selection()
        if not selected:
            messagebox.showwarning("Select Loan", "Please select a transaction row to return.")
            return

        tx_id = int(self.tx_tree.item(selected[0], "values")[0])
        try:
            fine = self.db.return_book(tx_id)
            self.refresh_all()
            if fine > 0:
                self.set_status(f"Returned loan ID {tx_id} with fine {fine:.2f}.")
                messagebox.showwarning("Book Returned (Overdue)", f"Returned with an overdue fine of {fine:.2f}.")
            else:
                self.set_status(f"Returned loan ID {tx_id} on time.")
                messagebox.showinfo("Book Returned", "Book returned on time. No fine.")
        except ValueError as exc:
            messagebox.showerror("Return Error", str(exc))

    def refresh_transactions(self):
        for row in self.tx_tree.get_children():
            self.tx_tree.delete(row)
        rows = self.db.get_transactions(
            search=self.tx_search_var.get().strip(),
            filter_mode=self.tx_filter_var.get(),
        )
        for t in rows:
            status = t["status"]
            tag = "overdue" if status == "Overdue" else ("issued" if status == "Issued" else "returned")
            self.tx_tree.insert(
                "",
                "end",
                values=(
                    t["id"],
                    t["book_title"],
                    t["member_name"],
                    t["issue_date"],
                    t["due_date"],
                    t["return_date"],
                    t["overdue_days"],
                    f"{t['fine']:.2f}",
                    status,
                ),
                tags=(tag,),
            )

    def refresh_stats(self):
        s = self.db.get_stats()
        self.kpi_values["titles"][0].config(text=str(s["titles"]))
        self.kpi_values["available"][0].config(text=f"{s['available_copies']} / {s['total_copies']}")
        self.kpi_values["members"][0].config(text=str(s["members"]))
        self.kpi_values["active_loans"][0].config(text=str(s["active_loans"]))
        self.kpi_values["overdue"][0].config(text=str(s["overdue_count"]))
        self.kpi_values["fines"][0].config(text=f"{s['total_fines']:.2f}")

    def refresh_all(self):
        self.refresh_books()
        self.refresh_members()
        self.refresh_combos()
        self.refresh_transactions()
        self.refresh_stats()


if __name__ == "__main__":
    database = Database()
    app = LibraryApp(database)
    app.mainloop()