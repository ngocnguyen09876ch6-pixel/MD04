# legacy_etl.py — script ETL "đời cũ" dùng cho bài AI Code Review & Refactoring (Buổi 2).
# CỐ Ý chứa nhiều lỗi thường gặp. KHÔNG dùng trong production.
import csv, sqlite3
from datetime import datetime

def run():
    conn = sqlite3.connect("data/warehouse/legacy.db")
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS transactions (txn_id TEXT, merchant_id TEXT, day TEXT, amount REAL, status TEXT)")
    total = 0
    for row in csv.DictReader(open("data/raw/transactions.csv")):
        try:
            amount = float(row['amount_vnd'])
            day = str(datetime.strptime(row['txn_time'][:19], "%Y-%m-%dT%H:%M:%S"))[:10]
            cur.execute(f"INSERT INTO transactions VALUES ('{row['txn_id']}', '{row['merchant_id']}', '{day}', {amount}, '{row['status']}')")
            total = total + amount
        except:
            pass
    conn.commit()
    print("loaded, total amount =", total)

run()
