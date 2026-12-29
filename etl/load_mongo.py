"""
Hassine's Pillar — MongoDB Bulk Loader
Loads cleaned JSONL files into MongoDB `aml_bi`:
  - fx_rates
  - accounts
  - laundering_cases
  - transactions (with native ISODate `timestamp`)
  - transactions_ts (native MongoDB Time-Series collection — "Un Plus")
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://aml_admin:aml_secret_2026@localhost:27017/aml_bi?authSource=admin")
MONGO_DB = os.getenv("MONGO_DB", "aml_bi")
CLEAN_DIR = BASE_DIR / "data" / "clean" / "mongo"


def parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def load_jsonl_collection(db, name: str, path: Path, batch_size: int = 20_000, parse_ts: bool = False) -> int:
    db[name].drop()
    col = db[name]
    batch = []
    total = 0
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            doc = json.loads(line)
            if parse_ts and "timestamp" in doc and isinstance(doc["timestamp"], str):
                doc["timestamp"] = parse_iso(doc["timestamp"])
            if name == "laundering_cases":
                for s in doc.get("steps", []):
                    if isinstance(s.get("timestamp"), str):
                        s["timestamp"] = parse_iso(s["timestamp"])
            batch.append(doc)
            if len(batch) >= batch_size:
                col.insert_many(batch, ordered=False)
                total += len(batch)
                batch.clear()
    if batch:
        col.insert_many(batch, ordered=False)
        total += len(batch)
    return total


def load_timeseries_collection(db, tx_path: Path, batch_size: int = 25_000) -> int:
    if "transactions_ts" in db.list_collection_names():
        db["transactions_ts"].drop()
    db.create_collection(
        "transactions_ts",
        timeseries={
            "timeField": "timestamp",
            "metaField": "meta",
            "granularity": "minutes",
        },
    )
    col = db["transactions_ts"]
    batch = []
    total = 0
    with tx_path.open("r", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            batch.append({
                "timestamp": parse_iso(d["timestamp"]),
                "meta": {
                    "source": d["source"],
                    "from_bank_id": d["from_bank_id"],
                    "payment_currency": d["payment_currency"],
                    "payment_format": d["payment_format"],
                    "is_laundering": d["is_laundering"],
                },
                "tx_id": d["tx_id"],
                "from_account": d["from_account"],
                "to_account": d["to_account"],
                "amount_paid": d["amount_paid"],
                "amount_usd": d["amount_usd"],
            })
            if len(batch) >= batch_size:
                col.insert_many(batch, ordered=False)
                total += len(batch)
                batch.clear()
    if batch:
        col.insert_many(batch, ordered=False)
        total += len(batch)
    return total


def main() -> None:
    t0 = time.time()
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB]

    print("[1/5] Loading fx_rates...")
    n_fx = load_jsonl_collection(db, "fx_rates", CLEAN_DIR / "fx_rates.jsonl")
    print(f"      fx_rates: {n_fx:,}")

    print("[2/5] Loading laundering_cases...")
    n_cases = load_jsonl_collection(db, "laundering_cases", CLEAN_DIR / "laundering_cases.jsonl")
    print(f"      laundering_cases: {n_cases:,}")

    print("[3/5] Loading accounts...")
    n_acc = load_jsonl_collection(db, "accounts", CLEAN_DIR / "accounts.jsonl", batch_size=25_000)
    print(f"      accounts: {n_acc:,}")

    print("[4/5] Loading transactions (1,000,000 docs)...")
    n_tx = load_jsonl_collection(db, "transactions", CLEAN_DIR / "transactions.jsonl", batch_size=25_000, parse_ts=True)
    print(f"      transactions: {n_tx:,}")

    print("[5/5] Loading transactions_ts (Time-Series collection)...")
    n_ts = load_timeseries_collection(db, CLEAN_DIR / "transactions.jsonl")
    print(f"      transactions_ts: {n_ts:,}")

    client.close()
    print(f"MongoDB load complete in {time.time() - t0:.1f}s.")


if __name__ == "__main__":
    main()
