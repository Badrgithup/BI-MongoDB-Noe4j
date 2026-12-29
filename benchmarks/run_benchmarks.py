"""
Badr's Pillar — Quantitative Polyglot Persistence Benchmark Suite ("Un Plus")
Head-to-head MongoDB vs. Neo4j performance comparison:
  1. Multi-Hop Graph Traversal (2-hop, 3-hop, 4-hop reachability): MongoDB $graphLookup vs. Neo4j Cypher
  2. High-Volume Analytical Rollup (1M transactions / edges): MongoDB $group vs. Neo4j Cypher Aggregation
  3. Neo4j PROFILE db-hits audit (Mouadh's optimization proof)
Outputs:
  - benchmarks/results/benchmark_results.json
  - benchmarks/results/benchmark_results.csv
  - benchmarks/results/benchmark_traversal.png
  - benchmarks/results/benchmark_rollup.png
"""

from __future__ import annotations

import csv
import json
import os
import statistics
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from dotenv import load_dotenv
from neo4j import GraphDatabase
from pymongo import MongoClient

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://aml_admin:aml_secret_2026@localhost:27017/aml_bi?authSource=admin")
MONGO_DB = os.getenv("MONGO_DB", "aml_bi")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASS = os.getenv("NEO4J_PASS", "aml_neo4j_2026")

RESULTS_DIR = BASE_DIR / "benchmarks" / "results"


def time_fn(fn, runs: int = 3) -> tuple[float, int]:
    """Run function `runs` times after 1 warmup and return (median_ms, last_count)."""
    fn()  # warmup
    times = []
    cnt = 0
    for _ in range(runs):
        t0 = time.perf_counter()
        cnt = fn()
        times.append((time.perf_counter() - t0) * 1000.0)
    return round(statistics.median(times), 2), cnt


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    mongo_client = MongoClient(MONGO_URI)
    db = mongo_client[MONGO_DB]
    neo_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))

    # Pick 5 suspicious IBM seed accounts that have outgoing laundering edges
    with neo_driver.session() as session:
        seeds = [
            r["acc"]
            for r in session.run(
                """
                MATCH (a:Account {is_suspicious: true, source: 'IBM_HI_SMALL'})-[r:TRANSFERRED_TO {is_laundering: true}]->()
                WITH a, count(r) AS deg
                WHERE deg >= 2 AND deg <= 12
                RETURN a.account_id AS acc
                ORDER BY deg DESC
                LIMIT 5
                """
            )
        ]
    print("Benchmark seed accounts:", seeds)

    rows = []

    # --- WORKLOAD A: 2-Hop, 3-Hop, 4-Hop Full-Network Graph Traversal (1M txns) ---
    for hops in (2, 3, 4):
        max_depth = hops - 1  # MongoDB $graphLookup maxDepth=0 is 1 hop

        def run_mongo_hop():
            total_reached = 0
            for acc in seeds:
                res = list(
                    db.transactions.aggregate([
                        {"$match": {"from_account": acc}},
                        {"$limit": 5},
                        {
                            "$graphLookup": {
                                "from": "transactions",
                                "startWith": "$to_account",
                                "connectFromField": "to_account",
                                "connectToField": "from_account",
                                "as": "network",
                                "maxDepth": max_depth - 1,
                            }
                        },
                        {"$project": {"reached": {"$size": "$network"}}},
                    ])
                )
                total_reached += sum(r["reached"] for r in res)
            return total_reached

        def run_neo4j_hop():
            total_reached = 0
            q = f"""
                MATCH (a:Account {{account_id: $acc}})-[:TRANSFERRED_TO*1..{hops}]->(b:Account)
                RETURN count(DISTINCT b) AS cnt
            """
            with neo_driver.session() as s:
                for acc in seeds:
                    total_reached += s.run(q, {"acc": acc}).single()["cnt"]
            return total_reached

        m_ms, m_cnt = time_fn(run_mongo_hop, runs=3)
        n_ms, n_cnt = time_fn(run_neo4j_hop, runs=3)
        winner = "Neo4j" if n_ms < m_ms else "MongoDB"
        speedup = round(max(m_ms, n_ms) / max(min(m_ms, n_ms), 0.01), 2)
        print(f"Traversal {hops}-hop | MongoDB: {m_ms} ms | Neo4j: {n_ms} ms | Winner: {winner} ({speedup}x)")
        rows.append({
            "category": "Multi-Hop Traversal",
            "workload": f"{hops}-Hop Suspicious Reachability (5 seeds)",
            "mongodb_ms": m_ms,
            "neo4j_ms": n_ms,
            "winner": winner,
            "speedup_factor": speedup,
            "mongo_metric": m_cnt,
            "neo4j_metric": n_cnt,
        })

    # --- WORKLOAD B: High-Volume Analytical Rollup ---
    def run_mongo_rollup_source():
        res = list(
            db.transactions.aggregate([
                {
                    "$group": {
                        "_id": "$source",
                        "tx_count": {"$sum": 1},
                        "laundering_count": {"$sum": "$is_laundering"},
                        "total_usd": {"$sum": "$amount_usd"},
                    }
                }
            ])
        )
        return sum(r["tx_count"] for r in res)

    def run_neo4j_rollup_source():
        with neo_driver.session() as s:
            res = list(
                s.run(
                    """
                    MATCH ()-[r:TRANSFERRED_TO]->()
                    RETURN r.source AS src, sum(r.tx_count) AS tx_count,
                           sum(r.laundering_count) AS laundering_count,
                           sum(r.total_usd) AS total_usd
                    """
                )
            )
            return sum(r["tx_count"] for r in res)

    m_ms, m_cnt = time_fn(run_mongo_rollup_source, runs=3)
    n_ms, n_cnt = time_fn(run_neo4j_rollup_source, runs=3)
    winner = "MongoDB" if m_ms < n_ms else "Neo4j"
    speedup = round(max(m_ms, n_ms) / max(min(m_ms, n_ms), 0.01), 2)
    print(f"Rollup (1M tx by source) | MongoDB: {m_ms} ms | Neo4j: {n_ms} ms | Winner: {winner} ({speedup}x)")
    rows.append({
        "category": "Analytical Rollup",
        "workload": "1M Tx Volume & Laundering Rollup by Source",
        "mongodb_ms": m_ms,
        "neo4j_ms": n_ms,
        "winner": winner,
        "speedup_factor": speedup,
        "mongo_metric": m_cnt,
        "neo4j_metric": n_cnt,
    })

    # Workload B2: Top 10 high-risk banks rollup
    def run_mongo_bank_rollup():
        res = list(
            db.transactions.aggregate([
                {"$match": {"source": "IBM_HI_SMALL"}},
                {"$group": {"_id": "$from_bank_id", "tx_count": {"$sum": 1}, "total_usd": {"$sum": "$amount_usd"}}},
                {"$sort": {"total_usd": -1}},
                {"$limit": 10},
            ])
        )
        return len(res)

    def run_neo4j_bank_rollup():
        with neo_driver.session() as s:
            res = list(
                s.run(
                    """
                    MATCH (b:Bank)<-[:HELD_AT]-(a:Account)-[r:TRANSFERRED_TO {source: 'IBM_HI_SMALL'}]->()
                    RETURN b.bank_id AS bank_id, sum(r.tx_count) AS tx_count, sum(r.total_usd) AS total_usd
                    ORDER BY total_usd DESC
                    LIMIT 10
                    """
                )
            )
            return len(res)

    m_ms, m_cnt = time_fn(run_mongo_bank_rollup, runs=3)
    n_ms, n_cnt = time_fn(run_neo4j_bank_rollup, runs=3)
    winner = "MongoDB" if m_ms < n_ms else "Neo4j"
    speedup = round(max(m_ms, n_ms) / max(min(m_ms, n_ms), 0.01), 2)
    print(f"Rollup (Top-10 Banks) | MongoDB: {m_ms} ms | Neo4j: {n_ms} ms | Winner: {winner} ({speedup}x)")
    rows.append({
        "category": "Analytical Rollup",
        "workload": "Top-10 Banks by USD Volume (500K IBM Tx)",
        "mongodb_ms": m_ms,
        "neo4j_ms": n_ms,
        "winner": winner,
        "speedup_factor": speedup,
        "mongo_metric": m_cnt,
        "neo4j_metric": n_cnt,
    })

    # --- WORKLOAD C: Neo4j PROFILE db-hits audit ---
    def sum_db_hits(plan) -> int:
        hits = getattr(plan, "db_hits", 0) or 0
        for ch in getattr(plan, "children", []):
            hits += sum_db_hits(ch)
        return int(hits)

    profile_audit = []
    profile_queries = [
        ("Indexed Account Lookup", f"PROFILE MATCH (a:Account {{account_id: '{seeds[0]}'}}) RETURN a"),
        ("Suspicious 3-Hop Cycle Detection", "PROFILE MATCH (a:Account {is_suspicious: true})-[r1:TRANSFERRED_TO {is_laundering: true}]->(b)-[r2:TRANSFERRED_TO {is_laundering: true}]->(c)-[r3:TRANSFERRED_TO {is_laundering: true}]->(a) RETURN count(*) AS cycles"),
        ("High-Risk Country Corridors", "PROFILE MATCH (s:Country)-[c:CORRIDOR_TO]->(r:Country) WHERE s <> r AND c.laundering_rate > 0.02 RETURN s.name, r.name, c.laundering_rate"),
    ]
    with neo_driver.session() as s:
        for name, q in profile_queries:
            res = s.run(q)
            summary = res.consume()
            hits = sum_db_hits(summary.profile) if summary.profile else 0
            profile_audit.append({
                "query": name,
                "db_hits": hits,
                "result_available_ms": summary.result_available_after,
                "result_consumed_ms": summary.result_consumed_after,
            })
            print(f"PROFILE {name}: {hits:,} db_hits ({summary.result_consumed_after} ms)")

    # Save CSV + JSON
    csv_path = RESULTS_DIR / "benchmark_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    payload = {
        "seeds": seeds,
        "benchmarks": rows,
        "neo4j_profile_audit": profile_audit,
    }
    (RESULTS_DIR / "benchmark_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Generate comparison charts
    trav = [r for r in rows if r["category"] == "Multi-Hop Traversal"]
    labels = [r["workload"].split(" ")[0] for r in trav]
    m_vals = [r["mongodb_ms"] for r in trav]
    n_vals = [r["neo4j_ms"] for r in trav]
    x = range(len(labels))
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar([i - 0.18 for i in x], m_vals, width=0.35, label="MongoDB ($graphLookup)", color="#00684A")
    ax.bar([i + 0.18 for i in x], n_vals, width=0.35, label="Neo4j (Cypher)", color="#018BFF")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylabel("Median Latency (ms)")
    ax.set_title("Multi-Hop Traversal: MongoDB $graphLookup vs. Neo4j Cypher")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "benchmark_traversal.png", dpi=150)
    plt.close()

    roll = [r for r in rows if r["category"] == "Analytical Rollup"]
    labels_r = ["1M Tx by Source", "Top-10 Banks (500K)"]
    m_r = [r["mongodb_ms"] for r in roll]
    n_r = [r["neo4j_ms"] for r in roll]
    xr = range(len(labels_r))
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar([i - 0.18 for i in xr], m_r, width=0.35, label="MongoDB ($group)", color="#00684A")
    ax.bar([i + 0.18 for i in xr], n_r, width=0.35, label="Neo4j (Cypher)", color="#018BFF")
    ax.set_xticks(list(xr))
    ax.set_xticklabels(labels_r)
    ax.set_ylabel("Median Latency (ms)")
    ax.set_title("High-Volume Analytical Rollups: MongoDB vs. Neo4j")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "benchmark_rollup.png", dpi=150)
    plt.close()

    mongo_client.close()
    neo_driver.close()
    print("Benchmarks saved to benchmarks/results/")


if __name__ == "__main__":
    main()
