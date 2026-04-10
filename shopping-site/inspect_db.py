import sqlite3
import os

db_path = r'c:\Users\priya\Downloads\shopping-site\instance\database.db'

if not os.path.exists(db_path):
    print(f"Database file not found at: {db_path}")
else:
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # List all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        print(f"Database: {db_path}\n")
        print(f"{'Table Name':<20} | {'Row Count':<10}")
        print("-" * 35)
        
        for table in tables:
            table_name = table[0]
            cursor.execute(f'SELECT COUNT(*) FROM "{table_name}"')
            count = cursor.fetchone()[0]
            print(f"{table_name:<20} | {count:<10}")

        print("\n--- Recent Orders ---")
        cursor.execute('SELECT id, phone_number, status, total FROM "Order" ORDER BY created_at DESC LIMIT 5')
        rows = cursor.fetchall()
        for row in rows:
            print(f"ID: {row[0]}, Phone: {row[1]}, Status: {row[2]}, Total: ₹{row[3]}")

        print("\n--- Recent Notifications ---")
        cursor.execute('SELECT message, created_at FROM Notification ORDER BY created_at DESC LIMIT 5')
        rows = cursor.fetchall()
        for row in rows:
            print(f"[{row[1][:16]}] {row[0]}")
            
        conn.close()
    except Exception as e:
        print(f"Error accessing database: {e}")
