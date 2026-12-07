import csv
import io
from datetime import datetime, timedelta
import streamlit as st

LOAN_DAYS = 14
FINE_PER_DAY = 5.0

st.set_page_config(page_title="Library Management System", page_icon="📚", layout="wide")


def init_state():
    if "books" not in st.session_state:
        st.session_state.books = []
    if "members" not in st.session_state:
        st.session_state.members = []
    if "transactions" not in st.session_state:
        st.session_state.transactions = []
    if "next_ids" not in st.session_state:
        st.session_state.next_ids = {"book": 1, "member": 1, "tx": 1}


def seed_sample_data():
    sample_books = [
        ("Clean Code", "Robert C. Martin", "978-0132350884", 4),
        ("The Pragmatic Programmer", "Andrew Hunt", "978-0135957059", 3),
        ("Designing Data-Intensive Applications", "Martin Kleppmann", "978-1449373320", 2),
        ("Atomic Habits", "James Clear", "978-0735211292", 5),
    ]
    sample_members = [
        ("Aarav Sharma", "aarav.sharma@example.com", "98160-11223"),
        ("Meera Verma", "meera.verma@example.com", "98160-44556"),
        ("Rohan Negi", "rohan.negi@example.com", "98160-77889"),
    ]

    existing_isbns = {b["isbn"] for b in st.session_state.books}
    for title, author, isbn, copies in sample_books:
        if isbn not in existing_isbns:
            st.session_state.books.append(
                {
                    "id": st.session_state.next_ids["book"],
                    "title": title,
                    "author": author,
                    "isbn": isbn,
                    "total_copies": copies,
                    "available_copies": copies,
                }
            )
            st.session_state.next_ids["book"] += 1

    existing_emails = {m["email"].lower() for m in st.session_state.members}
    for name, email, phone in sample_members:
        if email.lower() not in existing_emails:
            st.session_state.members.append(
                {
                    "id": st.session_state.next_ids["member"],
                    "name": name,
                    "email": email,
                    "phone": phone,
                }
            )
            st.session_state.next_ids["member"] += 1

    if not st.session_state.transactions and st.session_state.books and st.session_state.members:
        book = st.session_state.books[0]
        member = st.session_state.members[0]
        if book["available_copies"] > 0:
            today = datetime.now().date()
            st.session_state.transactions.append(
                {
                    "id": st.session_state.next_ids["tx"],
                    "book_id": book["id"],
                    "member_id": member["id"],
                    "issue_date": (today - timedelta(days=20)).strftime("%Y-%m-%d"),
                    "due_date": (today - timedelta(days=6)).strftime("%Y-%m-%d"),
                    "return_date": "-",
                    "fine_amount": 0.0,
                    "status": "Issued",
                }
            )
            st.session_state.next_ids["tx"] += 1
            book["available_copies"] -= 1


def get_enriched_transactions(search: str = "", filter_mode: str = "All"):
    book_map = {b["id"]: b["title"] for b in st.session_state.books}
    member_map = {m["id"]: m["name"] for m in st.session_state.members}
    today = datetime.now().date()
    q = search.lower()

    results = []
    for t in reversed(st.session_state.transactions):
        book_title = book_map.get(t["book_id"], f"Book #{t['book_id']}")
        member_name = member_map.get(t["member_id"], f"Member #{t['member_id']}")
        due = datetime.strptime(t["due_date"], "%Y-%m-%d").date()

        if t["status"] == "Issued":
            overdue_days = max(0, (today - due).days)
            fine = round(overdue_days * FINE_PER_DAY, 2)
            status = "Overdue" if overdue_days > 0 else "Issued"
        else:
            overdue_days = 0
            fine = float(t["fine_amount"])
            status = "Returned"

        if filter_mode == "Active Loans" and t["status"] != "Issued":
            continue
        if filter_mode == "Overdue Only" and status != "Overdue":
            continue
        if q and q not in book_title.lower() and q not in member_name.lower() and q not in status.lower():
            continue

        results.append(
            {
                "Loan ID": t["id"],
                "Book Title": book_title,
                "Member": member_name,
                "Issued": t["issue_date"],
                "Due Date": t["due_date"],
                "Returned": t["return_date"],
                "Overdue (d)": overdue_days,
                "Fine": fine,
                "Status": status,
            }
        )
    return results


init_state()

# Header & Top Controls
h1, h2, h3 = st.columns([6, 1.5, 1.5])
with h1:
    st.title("📚 Library Management System")
    st.caption(f"Catalog • Members • Circulation • {LOAN_DAYS}-Day Loan ({FINE_PER_DAY:.0f}/day overdue fine)")

with h2:
    st.write("")
    if st.button("Load Sample Data", use_container_width=True):
        seed_sample_data()
        st.rerun()

with h3:
    st.write("")
    all_tx = get_enriched_transactions()
    csv_buf = io.StringIO()
    writer = csv.DictWriter(
        csv_buf,
        fieldnames=["Loan ID", "Book Title", "Member", "Issued", "Due Date", "Returned", "Overdue (d)", "Fine", "Status"],
    )
    writer.writeheader()
    writer.writerows(all_tx)
    st.download_button(
        "Export CSV",
        data=csv_buf.getvalue(),
        file_name="library_transactions.csv",
        mime="text/csv",
        use_container_width=True,
    )

# KPI Metrics
today_date = datetime.now().date()
total_titles = len(st.session_state.books)
total_copies = sum(b["total_copies"] for b in st.session_state.books)
avail_copies = sum(b["available_copies"] for b in st.session_state.books)
total_members = len(st.session_state.members)
active_txs = [t for t in st.session_state.transactions if t["status"] == "Issued"]
overdue_count = sum(
    1 for t in active_txs if (today_date - datetime.strptime(t["due_date"], "%Y-%m-%d").date()).days > 0
)
pending_fines = sum(
    max(0, (today_date - datetime.strptime(t["due_date"], "%Y-%m-%d").date()).days) * FINE_PER_DAY
    for t in active_txs
)
collected_fines = sum(t["fine_amount"] for t in st.session_state.transactions if t["status"] == "Returned")

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Book Titles", total_titles)
k2.metric("Available Copies", f"{avail_copies} / {total_copies}")
k3.metric("Members", total_members)
k4.metric("Active Loans", len(active_txs))
k5.metric("Overdue Loans", overdue_count)
k6.metric("Total Fines", f"{collected_fines + pending_fines:.2f}")

st.divider()

tab_books, tab_members, tab_loans = st.tabs(["📖 Books Catalog", "👥 Members", "🔄 Issue / Return & Fines"])

# ---------------- BOOKS TAB ----------------
with tab_books:
    with st.form("add_book_form", clear_on_submit=True):
        st.subheader("Add New Book")
        c1, c2, c3, c4 = st.columns([3, 2.5, 2, 1])
        title = c1.text_input("Book Title")
        author = c2.text_input("Author")
        isbn = c3.text_input("ISBN")
        copies = c4.number_input("Copies", min_value=1, value=1, step=1)
        if st.form_submit_button("Add Book", type="primary"):
            if not title.strip() or not author.strip() or not isbn.strip():
                st.warning("Please fill in Title, Author, and ISBN.")
            elif any(b["isbn"] == isbn.strip() for b in st.session_state.books):
                st.error(f"A book with ISBN '{isbn.strip()}' already exists.")
            else:
                st.session_state.books.append(
                    {
                        "id": st.session_state.next_ids["book"],
                        "title": title.strip(),
                        "author": author.strip(),
                        "isbn": isbn.strip(),
                        "total_copies": int(copies),
                        "available_copies": int(copies),
                    }
                )
                st.session_state.next_ids["book"] += 1
                st.success(f"Added '{title.strip()}'.")
                st.rerun()

    book_search = st.text_input("Search Books (Title, Author, or ISBN)")
    bq = book_search.strip().lower()
    filtered_books = [
        b
        for b in reversed(st.session_state.books)
        if not bq or bq in b["title"].lower() or bq in b["author"].lower() or bq in b["isbn"].lower()
    ]
    st.dataframe(filtered_books, use_container_width=True, hide_index=True)

    if filtered_books:
        d1, d2 = st.columns([4, 1])
        book_opts = {f"{b['id']} | {b['title']} ({b['isbn']})": b["id"] for b in filtered_books}
        chosen_del_book = d1.selectbox("Select Book to Delete", list(book_opts.keys()))
        d2.write("")
        if d2.button("Delete Book", use_container_width=True):
            bid = book_opts[chosen_del_book]
            if any(t["book_id"] == bid and t["status"] == "Issued" for t in st.session_state.transactions):
                st.error("Cannot delete a book with active issued copies.")
            else:
                st.session_state.books = [b for b in st.session_state.books if b["id"] != bid]
                st.rerun()

# ---------------- MEMBERS TAB ----------------
with tab_members:
    with st.form("add_member_form", clear_on_submit=True):
        st.subheader("Register New Member")
        m1, m2, m3 = st.columns([3, 3, 2])
        m_name = m1.text_input("Full Name")
        m_email = m2.text_input("Email")
        m_phone = m3.text_input("Phone")
        if st.form_submit_button("Register Member", type="primary"):
            if not m_name.strip() or not m_email.strip() or not m_phone.strip():
                st.warning("Please fill in Name, Email, and Phone.")
            elif any(m["email"].lower() == m_email.strip().lower() for m in st.session_state.members):
                st.error(f"Email '{m_email.strip()}' is already registered.")
            else:
                st.session_state.members.append(
                    {
                        "id": st.session_state.next_ids["member"],
                        "name": m_name.strip(),
                        "email": m_email.strip(),
                        "phone": m_phone.strip(),
                    }
                )
                st.session_state.next_ids["member"] += 1
                st.success(f"Registered '{m_name.strip()}'.")
                st.rerun()

    member_search = st.text_input("Search Members (Name, Email, or Phone)")
    mq = member_search.strip().lower()
    filtered_members = [
        m
        for m in reversed(st.session_state.members)
        if not mq or mq in m["name"].lower() or mq in m["email"].lower() or mq in m["phone"].lower()
    ]
    st.dataframe(filtered_members, use_container_width=True, hide_index=True)

    if filtered_members:
        md1, md2 = st.columns([4, 1])
        mem_opts = {f"{m['id']} | {m['name']} ({m['email']})": m["id"] for m in filtered_members}
        chosen_del_mem = md1.selectbox("Select Member to Remove", list(mem_opts.keys()))
        md2.write("")
        if md2.button("Remove Member", use_container_width=True):
            mid = mem_opts[chosen_del_mem]
            if any(t["member_id"] == mid and t["status"] == "Issued" for t in st.session_state.transactions):
                st.error("Cannot remove a member who currently has issued books.")
            else:
                st.session_state.members = [m for m in st.session_state.members if m["id"] != mid]
                st.rerun()

# ---------------- ISSUE / RETURN TAB ----------------
with tab_loans:
    st.subheader("Issue a Book")
    avail_books = [b for b in st.session_state.books if b["available_copies"] > 0]
    if avail_books and st.session_state.members:
        i1, i2, i3 = st.columns([3, 3, 1.5])
        avail_map = {f"{b['id']} | {b['title']} ({b['available_copies']} avail)": b for b in avail_books}
        mem_map = {f"{m['id']} | {m['name']}": m for m in st.session_state.members}

        chosen_book = i1.selectbox("Available Book", list(avail_map.keys()))
        chosen_member = i2.selectbox("Member", list(mem_map.keys()))
        i3.write("")
        if i3.button("Issue Book", type="primary", use_container_width=True):
            book_obj = avail_map[chosen_book]
            mem_obj = mem_map[chosen_member]
            now = datetime.now()
            st.session_state.transactions.append(
                {
                    "id": st.session_state.next_ids["tx"],
                    "book_id": book_obj["id"],
                    "member_id": mem_obj["id"],
                    "issue_date": now.strftime("%Y-%m-%d"),
                    "due_date": (now + timedelta(days=LOAN_DAYS)).strftime("%Y-%m-%d"),
                    "return_date": "-",
                    "fine_amount": 0.0,
                    "status": "Issued",
                }
            )
            st.session_state.next_ids["tx"] += 1
            book_obj["available_copies"] -= 1
            st.success(f"Book issued for {LOAN_DAYS} days.")
            st.rerun()
    else:
        st.info("Add at least one available book and one registered member (or click Load Sample Data) to issue loans.")

    st.divider()
    f1, f2 = st.columns([3, 1.5])
    tx_search = f1.text_input("Search Loans (Book, Member, or Status)")
    tx_filter = f2.selectbox("Filter Status", ["All", "Active Loans", "Overdue Only"])

    tx_rows = get_enriched_transactions(search=tx_search.strip(), filter_mode=tx_filter)
    st.dataframe(tx_rows, use_container_width=True, hide_index=True)

    active_rows = [t for t in tx_rows if t["Status"] in ("Issued", "Overdue")]
    if active_rows:
        r1, r2 = st.columns([4, 1.5])
        tx_map = {
            f"Loan #{t['Loan ID']} | {t['Book Title']} → {t['Member']} (Fine: {t['Fine']:.2f})": t["Loan ID"]
            for t in active_rows
        }
        chosen_tx = r1.selectbox("Select Active Loan to Return", list(tx_map.keys()))
        r2.write("")
        if r2.button("Return Book", type="primary", use_container_width=True):
            tx_id = tx_map[chosen_tx]
            tx_obj = next(t for t in st.session_state.transactions if t["id"] == tx_id)
            today = datetime.now().date()
            due_date = datetime.strptime(tx_obj["due_date"], "%Y-%m-%d").date()
            overdue_days = max(0, (today - due_date).days)
            fine = round(overdue_days * FINE_PER_DAY, 2)

            tx_obj["return_date"] = today.strftime("%Y-%m-%d")
            tx_obj["fine_amount"] = fine
            tx_obj["status"] = "Returned"

            for b in st.session_state.books:
                if b["id"] == tx_obj["book_id"]:
                    b["available_copies"] += 1
                    break

            st.rerun()