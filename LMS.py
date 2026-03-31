"""
╔══════════════════════════════════════════════════════╗
║         LIBRARY BOOK INVENTORY MANAGER               ║
║   Classes · Dicts · JSON Persistence · Reports       ║
╚══════════════════════════════════════════════════════╝
"""

import json
import os
from datetime import datetime


# ─────────────────────────────────────────────
#  Book Class
# ─────────────────────────────────────────────
class Book:
    def __init__(self, book_id: str, title: str, author: str, genre: str, copies: int = 1):
        self.book_id   = book_id
        self.title     = title
        self.author    = author
        self.genre     = genre
        self.copies    = copies          # total copies
        self.available = copies          # copies available right now

    # ── Serialise / Deserialise ──────────────
    def to_dict(self) -> dict:
        return {
            "book_id"  : self.book_id,
            "title"    : self.title,
            "author"   : self.author,
            "genre"    : self.genre,
            "copies"   : self.copies,
            "available": self.available,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Book":
        book           = cls(data["book_id"], data["title"],
                             data["author"],  data["genre"],
                             data["copies"])
        book.available = data["available"]
        return book

    def __str__(self) -> str:
        status = f"{self.available}/{self.copies} available"
        return (f"[{self.book_id}] '{self.title}' by {self.author}"
                f"  |  Genre: {self.genre}  |  {status}")


# ─────────────────────────────────────────────
#  Library Class
# ─────────────────────────────────────────────
class Library:
    def __init__(self, data_file: str = "library_data.json"):
        self.data_file = data_file

        # HashMap-like dicts for O(1) lookup
        self.books_by_id    : dict[str, Book]        = {}   # book_id  → Book
        self.books_by_title : dict[str, list[Book]]  = {}   # title(lower) → [Book]
        self.books_by_author: dict[str, list[Book]]  = {}   # author(lower)→ [Book]

        # Issued log: member_name → [(book_id, issue_date)]
        self.issued_log: dict[str, list[dict]] = {}

        self._load()

    # ══════════════════════════════════════════
    #  Persistence
    # ══════════════════════════════════════════
    def _load(self):
        """Load books and issued log from JSON file on startup."""
        if not os.path.exists(self.data_file):
            print("📂  No existing data file found – starting fresh.\n")
            return
        with open(self.data_file, "r") as f:
            data = json.load(f)

        for book_dict in data.get("books", []):
            book = Book.from_dict(book_dict)
            self._index_book(book)

        self.issued_log = data.get("issued_log", {})
        print(f"✅  Loaded {len(self.books_by_id)} book(s) from '{self.data_file}'.\n")

    def _save(self):
        """Persist current state to JSON."""
        data = {
            "books"     : [b.to_dict() for b in self.books_by_id.values()],
            "issued_log": self.issued_log,
        }
        with open(self.data_file, "w") as f:
            json.dump(data, f, indent=2)

    # ══════════════════════════════════════════
    #  Internal Indexing
    # ══════════════════════════════════════════
    def _index_book(self, book: Book):
        """Insert book into all lookup dictionaries."""
        self.books_by_id[book.book_id] = book

        title_key = book.title.lower()
        self.books_by_title.setdefault(title_key, []).append(book)

        author_key = book.author.lower()
        self.books_by_author.setdefault(author_key, []).append(book)

    def _deindex_book(self, book: Book):
        """Remove book from all lookup dictionaries."""
        self.books_by_id.pop(book.book_id, None)

        title_key = book.title.lower()
        lst = self.books_by_title.get(title_key, [])
        if book in lst:
            lst.remove(book)
        if not lst:
            self.books_by_title.pop(title_key, None)

        author_key = book.author.lower()
        lst = self.books_by_author.get(author_key, [])
        if book in lst:
            lst.remove(book)
        if not lst:
            self.books_by_author.pop(author_key, None)

    # ══════════════════════════════════════════
    #  CRUD Operations
    # ══════════════════════════════════════════
    def add_book(self, book_id: str, title: str, author: str,
                 genre: str, copies: int = 1) -> Book:
        """Add a new book; increase copies if ID already exists."""
        if book_id in self.books_by_id:
            book = self.books_by_id[book_id]
            book.copies    += copies
            book.available += copies
            print(f"📚  Updated copies for '{book.title}'. Now {book.copies} total.")
        else:
            book = Book(book_id, title, author, genre, copies)
            self._index_book(book)
            print(f"✅  Added: {book}")
        self._save()
        return book

    def remove_book(self, book_id: str) -> bool:
        """Remove a book record entirely (only if no copies are issued)."""
        book = self.books_by_id.get(book_id)
        if not book:
            print(f"❌  Book ID '{book_id}' not found.")
            return False
        if book.available < book.copies:
            print(f"⚠️   Cannot remove – {book.copies - book.available} copy/copies still issued.")
            return False
        self._deindex_book(book)
        print(f"🗑️   Removed: '{book.title}'")
        self._save()
        return True

    # ══════════════════════════════════════════
    #  Issue & Return
    # ══════════════════════════════════════════
    def issue_book(self, book_id: str, member_name: str) -> bool:
        """Issue one copy of a book to a member."""
        book = self.books_by_id.get(book_id)
        if not book:
            print(f"❌  Book ID '{book_id}' not found.")
            return False
        if book.available <= 0:
            print(f"⚠️   No copies of '{book.title}' are available right now.")
            return False

        book.available -= 1
        record = {
            "book_id"   : book_id,
            "title"     : book.title,
            "issue_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self.issued_log.setdefault(member_name, []).append(record)
        print(f"📖  Issued '{book.title}' to {member_name}.")
        self._save()
        return True

    def return_book(self, book_id: str, member_name: str) -> bool:
        """Return a previously issued book."""
        book = self.books_by_id.get(book_id)
        if not book:
            print(f"❌  Book ID '{book_id}' not found.")
            return False

        member_records = self.issued_log.get(member_name, [])
        for record in member_records:
            if record["book_id"] == book_id:
                member_records.remove(record)
                if not member_records:
                    del self.issued_log[member_name]
                book.available += 1
                print(f"🔄  '{book.title}' returned by {member_name}. "
                      f"Available: {book.available}/{book.copies}")
                self._save()
                return True

        print(f"⚠️   No record of '{member_name}' holding book ID '{book_id}'.")
        return False

    # ══════════════════════════════════════════
    #  Search
    # ══════════════════════════════════════════
    def search_by_title(self, title: str) -> list[Book]:
        """Partial title match (case-insensitive)."""
        keyword = title.lower()
        results = [
            book
            for key, books in self.books_by_title.items()
            if keyword in key
            for book in books
        ]
        self._print_results(results, f"title containing '{title}'")
        return results

    def search_by_author(self, author: str) -> list[Book]:
        """Partial author match (case-insensitive)."""
        keyword = author.lower()
        results = [
            book
            for key, books in self.books_by_author.items()
            if keyword in key
            for book in books
        ]
        self._print_results(results, f"author containing '{author}'")
        return results

    def search_by_genre(self, genre: str) -> list[Book]:
        """Iterate all books and filter by genre."""
        keyword = genre.lower()
        results = [b for b in self.books_by_id.values()
                   if keyword in b.genre.lower()]
        self._print_results(results, f"genre '{genre}'")
        return results

    @staticmethod
    def _print_results(books: list[Book], label: str):
        if books:
            print(f"\n🔍  Found {len(books)} result(s) for {label}:")
            for b in books:
                print(f"   {b}")
        else:
            print(f"🔍  No results for {label}.")

    # ══════════════════════════════════════════
    #  Reports
    # ══════════════════════════════════════════
    def report_summary(self):
        """Print a high-level inventory summary."""
        total_titles  = len(self.books_by_id)
        total_copies  = sum(b.copies    for b in self.books_by_id.values())
        total_avail   = sum(b.available for b in self.books_by_id.values())
        total_issued  = total_copies - total_avail
        total_members = len(self.issued_log)

        print("\n" + "═" * 48)
        print("         📊  LIBRARY SUMMARY REPORT")
        print("═" * 48)
        print(f"  Total unique titles : {total_titles}")
        print(f"  Total copies        : {total_copies}")
        print(f"  Available copies    : {total_avail}")
        print(f"  Issued copies       : {total_issued}")
        print(f"  Members with books  : {total_members}")
        print("═" * 48 + "\n")

    def report_issued_books(self):
        """Show all currently issued books, grouped by member."""
        print("\n" + "═" * 48)
        print("       📋  CURRENTLY ISSUED BOOKS")
        print("═" * 48)
        if not self.issued_log:
            print("  No books are currently issued.")
        else:
            for member, records in self.issued_log.items():
                print(f"\n  👤  {member}:")
                for r in records:
                    print(f"      [{r['book_id']}] {r['title']}  "
                          f"(issued: {r['issue_date']})")
        print("═" * 48 + "\n")

    def report_all_books(self):
        """List every book in inventory."""
        print("\n" + "═" * 48)
        print("         📚  FULL BOOK INVENTORY")
        print("═" * 48)
        if not self.books_by_id:
            print("  Inventory is empty.")
        else:
            for book in self.books_by_id.values():
                print(f"  {book}")
        print("═" * 48 + "\n")



def menu():
    lib = Library("library_data.json")

    options = """
┌─────────────────────────────────────┐
│       LIBRARY MANAGEMENT SYSTEM     │
├──────┬──────────────────────────────┤
│  1   │ Add Book                     │
│  2   │ Remove Book                  │
│  3   │ Search by Title              │
│  4   │ Search by Author             │
│  5   │ Search by Genre              │
│  6   │ Issue Book                   │
│  7   │ Return Book                  │
│  8   │ Report – Summary             │
│  9   │ Report – Issued Books        │
│  10  │ Report – All Books           │
│  0   │ Exit                         │
└──────┴──────────────────────────────┘
"""

    while True:
        print(options)
        choice = input("  Enter choice: ").strip()

        if choice == "1":
            bid    = input("  Book ID     : ").strip()
            title  = input("  Title       : ").strip()
            author = input("  Author      : ").strip()
            genre  = input("  Genre       : ").strip()
            copies = int(input("  Copies      : ").strip() or "1")
            lib.add_book(bid, title, author, genre, copies)

        elif choice == "2":
            bid = input("  Book ID to remove: ").strip()
            lib.remove_book(bid)

        elif choice == "3":
            lib.search_by_title(input("  Title keyword: ").strip())

        elif choice == "4":
            lib.search_by_author(input("  Author keyword: ").strip())

        elif choice == "5":
            lib.search_by_genre(input("  Genre keyword: ").strip())

        elif choice == "6":
            bid    = input("  Book ID    : ").strip()
            member = input("  Member name: ").strip()
            lib.issue_book(bid, member)

        elif choice == "7":
            bid    = input("  Book ID    : ").strip()
            member = input("  Member name: ").strip()
            lib.return_book(bid, member)

        elif choice == "8":
            lib.report_summary()

        elif choice == "9":
            lib.report_issued_books()

        elif choice == "10":
            lib.report_all_books()

        elif choice == "0":
            print("\n  Goodbye! 📚\n")
            break

        else:
            print("  ⚠️  Invalid choice, please try again.")



def demo():
    """Seed demo data so you can see every feature working."""
    lib = Library("demo_library.json")

    print("━" * 50)
    print(" DEMO: Adding books")
    print("━" * 50)
    lib.add_book("B001", "The Pragmatic Programmer", "Andrew Hunt",   "Technology",  3)
    lib.add_book("B002", "Clean Code",               "Robert Martin", "Technology",  2)
    lib.add_book("B003", "Dune",                     "Frank Herbert", "Sci-Fi",      5)
    lib.add_book("B004", "1984",                     "George Orwell", "Dystopian",   4)
    lib.add_book("B005", "Clean Architecture",       "Robert Martin", "Technology",  2)

    print("\n" + "━" * 50)
    print(" DEMO: Issuing books")
    print("━" * 50)
    lib.issue_book("B001", "Alice")
    lib.issue_book("B001", "Bob")
    lib.issue_book("B003", "Alice")
    lib.issue_book("B004", "Charlie")

    print("\n" + "━" * 50)
    print(" DEMO: Searching")
    print("━" * 50)
    lib.search_by_title("clean")
    lib.search_by_author("martin")
    lib.search_by_genre("Sci")

    print("\n" + "━" * 50)
    print(" DEMO: Returning a book")
    print("━" * 50)
    lib.return_book("B001", "Alice")

    lib.report_summary()
    lib.report_issued_books()
    lib.report_all_books()

    # Clean up demo file
    if os.path.exists("demo_library.json"):
        os.remove("demo_library.json")



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        demo()
    else:
        menu()