
import sqlite3
from pathlib import Path

DB_PATH = (
    Path(__file__).resolve().parent
    / "database"
    / "reliefnet.db"
)

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

for table in ["users", "incidents", "depots", "resources", "allocations"]:
    print(f"\n--- {table} ---")

    cursor.execute(f'PRAGMA table_info("{table}")')
    print("Columns:", [row[1] for row in cursor.fetchall()])

    cursor.execute(f'SELECT COUNT(*) FROM "{table}"')
    print("Records:", cursor.fetchone()[0])

cursor.execute(
    "SELECT email FROM users WHERE email = ?",
    ("coordinator@reliefnet.org",)
)
print("\nDemo user exists:", cursor.fetchone() is not None)

conn.close()
