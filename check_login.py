
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database", "reliefnet.db")

print("Database being checked:", DB_PATH)
print("Database exists:", os.path.exists(DB_PATH))

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

try:
    tables = [
        row["name"]
        for row in conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
        """)
    ]

    print("Users table exists:", "users" in tables)

    if "users" in tables:
        users = conn.execute("""
            SELECT id, name, email, role
            FROM users
        """).fetchall()

        print("Number of accounts:", len(users))

        for user in users:
            print(
                "Account:",
                user["email"],
                "| Name:",
                user["name"]
            )
finally:
    conn.close()
