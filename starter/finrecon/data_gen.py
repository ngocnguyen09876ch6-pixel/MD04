"""Sinh dữ liệu giả lập (synthetic) cho cổng thanh toán BKPay.

Dữ liệu KHÔNG chứa thông tin thật. Bộ sinh có seed cố định nên mọi học viên
nhận cùng một bộ dữ liệu -> có thể so sánh kết quả SQL/pipeline với nhau.

Các lỗi dữ liệu được "cấy" có chủ đích (ghi lại trong _injected_issues.json)
để dùng cho bài Data Quality (Buổi 5) và DataOps (Buổi 6).
"""
from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import PATHS

SEED = 42
START = datetime(2026, 11, 1, tzinfo=timezone.utc) - timedelta(hours=7)  # 00:00 giờ VN ngày 01/11
DAYS = 14

CATEGORIES = {  # ngành hàng -> (giá trị trung bình VND, độ lệch log)
    "F&B": (120_000, 0.5), "Retail": (450_000, 0.7), "Travel": (2_500_000, 0.6),
    "Education": (1_800_000, 0.4), "Utilities": (350_000, 0.3), "Gaming": (90_000, 0.6),
}
CITIES = ["Hà Nội", "TP.HCM", "Đà Nẵng", "Hải Phòng", "Cần Thơ"]
CHANNELS = ["QR", "CARD", "WALLET", "BANK_TRANSFER"]
HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi"]
TEN = ["An", "Bình", "Chi", "Dũng", "Giang", "Hà", "Khánh", "Linh", "Minh", "Nam", "Phương", "Quân"]

TX_FIELDS = ["txn_id", "merchant_id", "customer_id", "txn_time", "amount_vnd",
             "currency", "channel", "status"]
ST_FIELDS = ["bank_ref", "txn_id", "settle_date", "settled_amount_vnd", "fee_vnd"]


def _write(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def generate(out_dir: Path | None = None, seed: int = SEED) -> dict:
    out = out_dir or PATHS.raw
    rnd = random.Random(seed)

    merchants = []
    for i in range(1, 21):
        cat = list(CATEGORIES)[(i - 1) % len(CATEGORIES)]
        merchants.append({
            "merchant_id": f"M{i:03d}", "merchant_name": f"Cửa hàng {cat} {i:02d}",
            "category": cat, "city": CITIES[i % len(CITIES)],
            "fee_rate_bps": [80, 100, 120, 150, 180][i % 5],
            "status": "SUSPENDED" if i in (7, 19) else "ACTIVE",
            "onboard_date": (datetime(2025, 1, 1) + timedelta(days=17 * i)).date().isoformat(),
        })
    fee = {m["merchant_id"]: m["fee_rate_bps"] for m in merchants}
    cat_of = {m["merchant_id"]: m["category"] for m in merchants}

    customers = []
    for i in range(1, 401):
        customers.append({
            "customer_id": f"C{i:04d}",
            "full_name": f"{rnd.choice(HO)} Văn {rnd.choice(TEN)}",
            "phone": f"09{rnd.randint(10_000_000, 99_999_999)}",
            "segment": rnd.choices(["MASS", "AFFLUENT", "SME"], [70, 20, 10])[0],
            "kyc_level": rnd.choice([1, 2, 2, 3]),
            "created_at": (datetime(2024, 1, 1) + timedelta(days=rnd.randint(0, 600))).date().isoformat(),
        })

    txns = []
    n = 0
    active = [m["merchant_id"] for m in merchants if m["status"] == "ACTIVE"]
    for d in range(DAYS):
        day_start = START + timedelta(days=d)
        volume = 190 + rnd.randint(-25, 25) + (40 if d % 7 in (5, 6) else 0)  # cuối tuần đông hơn
        for _ in range(volume):
            n += 1
            mid = rnd.choice(active)
            mean, sd = CATEGORIES[cat_of[mid]]
            amount = max(10_000, round(rnd.lognormvariate(0, sd) * mean / 1000) * 1000)
            t = day_start + timedelta(seconds=rnd.randint(0, 86_399))
            txns.append({
                "txn_id": f"TX{n:07d}", "merchant_id": mid,
                "customer_id": f"C{rnd.randint(1, 400):04d}",
                "txn_time": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "amount_vnd": amount,
                "currency": "VND", "channel": rnd.choices(CHANNELS, [45, 25, 20, 10])[0],
                "status": rnd.choices(["SUCCESS", "FAILED", "REFUNDED", "PENDING"], [86, 9, 3, 2])[0],
            })

    # Giao dịch sát nửa đêm giờ VN (dễ sai khi group theo ngày UTC)
    for k in range(6):
        n += 1
        t = START + timedelta(days=3, hours=23, minutes=50 + k)  # 23:50-23:55 giờ VN ngày 04/11
        txns.append({"txn_id": f"TX{n:07d}", "merchant_id": "M001", "customer_id": "C0001",
                     "txn_time": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "amount_vnd": 250_000,
                     "currency": "VND", "channel": "QR", "status": "SUCCESS"})

    issues: dict[str, list] = {}
    clean_success = [t for t in txns if t["status"] == "SUCCESS"]

    # ---- Settlement file từ ngân hàng đối tác (T+1) ----
    missing = set(t["txn_id"] for t in rnd.sample(clean_success, 12))
    mismatch = set(t["txn_id"] for t in rnd.sample([t for t in clean_success if t["txn_id"] not in missing], 8))
    settlements = []
    for i, t in enumerate(clean_success):
        if t["txn_id"] in missing:
            continue
        amt = t["amount_vnd"] - (rnd.choice([1000, 5000, 10_000]) if t["txn_id"] in mismatch else 0)
        tt = datetime.strptime(t["txn_time"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=7)
        settlements.append({
            "bank_ref": f"BR{i + 1:08d}", "txn_id": t["txn_id"],
            "settle_date": (tt.date() + timedelta(days=1)).isoformat(),
            "settled_amount_vnd": amt, "fee_vnd": round(amt * fee[t["merchant_id"]] / 10_000),
        })
    orphans = []
    for k in range(5):  # bank có, gateway không có
        orphans.append({"bank_ref": f"BRX{k:07d}", "txn_id": f"TX9{k:06d}", "settle_date": "2026-11-10",
                        "settled_amount_vnd": 500_000, "fee_vnd": 5000})
    settlements += orphans
    issues["missing_in_bank"] = sorted(missing)
    issues["amount_mismatch"] = sorted(mismatch)
    issues["orphan_in_bank"] = [o["txn_id"] for o in orphans]

    # ---- Lỗi chất lượng trong file gateway ----
    # Lỗi chỉ cấy vào giao dịch KHÔNG thành công -> không làm thay đổi kết quả đối soát,
    # giúp con số "chuẩn" (oracle) dễ kiểm chứng. Bản ghi trùng lấy từ giao dịch SUCCESS.
    non_success = [t for t in txns if t["status"] != "SUCCESS"]
    pick = rnd.sample(non_success, 4 + 3 + 3 + 2)
    nullm, neg, naive, typo = pick[:4], pick[4:7], pick[7:10], pick[10:]
    dups = rnd.sample([t for t in clean_success if t["txn_id"] not in missing | mismatch], 6)
    for t in nullm:
        t["merchant_id"] = ""
    for t in neg:
        t["amount_vnd"] = -t["amount_vnd"]
    for t in naive:
        t["txn_time"] = t["txn_time"].replace("T", " ").rstrip("Z")  # mất múi giờ
    for t in typo:
        t["status"] = "SUCESS"  # lỗi chính tả từ hệ thống nguồn
    txns += [dict(t) for t in dups]
    rnd.shuffle(txns)
    issues.update({
        "duplicate_rows": sorted(t["txn_id"] for t in dups),
        "null_merchant_id": sorted(t["txn_id"] for t in nullm),
        "negative_amount": sorted(t["txn_id"] for t in neg),
        "naive_timestamp": sorted(t["txn_id"] for t in naive),
        "invalid_status": sorted(t["txn_id"] for t in typo),
    })

    _write(out / "merchants.csv", list(merchants[0]), merchants)
    _write(out / "customers.csv", list(customers[0]), customers)
    _write(out / "transactions.csv", TX_FIELDS, txns)
    _write(out / "settlements.csv", ST_FIELDS, settlements)
    (out / "_injected_issues.json").write_text(json.dumps(issues, indent=2), encoding="utf-8")
    return {"merchants": len(merchants), "customers": len(customers),
            "transactions": len(txns), "settlements": len(settlements),
            "issues": {k: len(v) for k, v in issues.items()}}
