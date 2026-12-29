"""
Badr's Pillar — Unified Polyglot BI API (FastAPI + PyMongo + Neo4j Bolt Driver)
Combines MongoDB high-volume BI rollups with Neo4j multi-hop graph intelligence & GDS scores.
"""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
from pymongo import MongoClient

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://aml_admin:aml_secret_2026@localhost:27017/aml_bi?authSource=admin")
MONGO_DB = os.getenv("MONGO_DB", "aml_bi")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASS = os.getenv("NEO4J_PASS", "aml_neo4j_2026")

mongo_client: MongoClient | None = None
neo4j_driver = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global mongo_client, neo4j_driver
    mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))
    yield
    if mongo_client:
        mongo_client.close()
    if neo4j_driver:
        neo4j_driver.close()


app = FastAPI(
    title="AML Polyglot BI API",
    description="Unified FastAPI bridge over MongoDB (BI Rollups) and Neo4j + GDS (Graph Intelligence)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_mongo_db():
    if mongo_client is None:
        raise HTTPException(status_code=503, detail="MongoDB client not initialized")
    return mongo_client[MONGO_DB]


def run_cypher(query: str, params: dict | None = None) -> list[dict[str, Any]]:
    if neo4j_driver is None:
        raise HTTPException(status_code=503, detail="Neo4j driver not initialized")
    with neo4j_driver.session() as session:
        return [dict(r) for r in session.run(query, params or {})]


@app.get("/health")
def health():
    status = {"mongodb": "down", "neo4j": "down"}
    try:
        get_mongo_db().command("ping")
        status["mongodb"] = "ok"
    except Exception as e:
        status["mongodb"] = f"error: {e}"
    try:
        run_cypher("RETURN 1 AS ok")
        status["neo4j"] = "ok"
    except Exception as e:
        status["neo4j"] = f"error: {e}"
    return status


@app.get("/kpis/overview")
def kpis_overview():
    db = get_mongo_db()
    snapshot = db.bi_kpi_snapshots.find_one({}, {"_id": 0})
    if not snapshot:
        raise HTTPException(status_code=404, detail="bi_kpi_snapshots not materialized yet")
    payment_formats = list(db.bi_payment_format_kpis.find({}, {"_id": 0}))
    hourly = list(db.bi_hourly_velocity.find({}, {"_id": 0}).sort("hour", 1))
    corridors = list(db.bi_corridor_risk.find({}, {"_id": 0}).limit(20))
    banks = list(db.bi_bank_risk.find({}, {"_id": 0}).limit(15))
    return {
        "snapshot": snapshot,
        "payment_formats": payment_formats,
        "hourly_velocity": hourly,
        "corridor_risk": corridors,
        "bank_risk": banks,
    }


@app.get("/kpis/typologies")
def kpis_typologies():
    db = get_mongo_db()
    saml_typologies = list(
        db.transactions.aggregate([
            {"$match": {"source": "SAML_D", "is_laundering": 1}},
            {"$group": {"_id": "$laundering_type", "tx_count": {"$sum": 1}, "total_usd": {"$sum": "$amount_usd"}}},
            {"$project": {"_id": 0, "typology": "$_id", "tx_count": 1, "total_usd": {"$round": ["$total_usd", 2]}}},
            {"$sort": {"tx_count": -1}},
        ])
    )
    ibm_patterns = list(
        db.laundering_cases.aggregate([
            {"$group": {"_id": "$pattern_type", "case_count": {"$sum": 1}, "total_usd": {"$sum": "$total_usd"}, "steps": {"$sum": "$step_count"}}},
            {"$project": {"_id": 0, "pattern_type": "$_id", "case_count": 1, "steps": 1, "total_usd": {"$round": ["$total_usd", 2]}}},
            {"$sort": {"case_count": -1}},
        ])
    )
    return {"saml_typologies": saml_typologies, "ibm_patterns": ibm_patterns}


@app.get("/graph/rings")
def graph_rings(limit: int = Query(15, ge=1, le=50)):
    cycles = run_cypher(
        """
        MATCH p = (a:Account {is_suspicious: true})-[r1:TRANSFERRED_TO {is_laundering: true}]->(b:Account)-[r2:TRANSFERRED_TO {is_laundering: true}]->(c:Account)-[r3:TRANSFERRED_TO {is_laundering: true}]->(a)
        WHERE a.account_id < b.account_id AND a.account_id < c.account_id
        RETURN a.account_id AS start_account,
               [n IN nodes(p) | n.account_id] AS members,
               round(r1.total_usd + r2.total_usd + r3.total_usd, 2) AS total_usd
        ORDER BY total_usd DESC
        LIMIT $limit
        """,
        {"limit": limit},
    )
    fan_out = run_cypher(
        """
        MATCH (src:Account)-[r:TRANSFERRED_TO {is_laundering: true}]->(dst:Account)
        WITH src, count(DISTINCT dst) AS degree, round(sum(r.total_usd), 2) AS total_usd
        WHERE degree >= 3
        OPTIONAL MATCH (e:Entity)-[:OWNS]->(src)-[:HELD_AT]->(b:Bank)
        RETURN src.account_id AS account_id, e.entity_name AS entity, b.bank_name AS bank, degree, total_usd
        ORDER BY degree DESC, total_usd DESC
        LIMIT $limit
        """,
        {"limit": limit},
    )
    top_mules = run_cypher(
        """
        MATCH (a:Account {is_suspicious: true})
        WHERE a.pagerank IS NOT NULL
        OPTIONAL MATCH (e:Entity)-[:OWNS]->(a)-[:HELD_AT]->(b:Bank)
        RETURN a.account_id AS account_id, a.source AS source, e.entity_name AS entity,
               b.bank_name AS bank, round(a.pagerank, 4) AS pagerank,
               a.wcc_id AS wcc_id, a.louvain_community AS louvain_community,
               a.laundering_count AS laundering_count
        ORDER BY a.pagerank DESC
        LIMIT $limit
        """,
        {"limit": limit},
    )
    communities = run_cypher(
        """
        MATCH (a:Account)
        WHERE a.louvain_community IS NOT NULL
        WITH a.louvain_community AS community_id, count(a) AS members,
             sum(CASE WHEN a.is_suspicious THEN 1 ELSE 0 END) AS suspicious_members,
             sum(a.laundering_count) AS laundering_txs
        WHERE suspicious_members >= 3
        RETURN community_id, members, suspicious_members, laundering_txs,
               round(toFloat(suspicious_members) / members * 100, 2) AS suspicious_pct
        ORDER BY suspicious_members DESC, laundering_txs DESC
        LIMIT $limit
        """,
        {"limit": limit},
    )
    cases = run_cypher(
        """
        MATCH (c:LaunderingCase)
        RETURN c.case_id AS case_id, c.pattern_type AS pattern_type,
               c.pattern_detail AS pattern_detail, c.step_count AS step_count,
               c.total_usd AS total_usd
        ORDER BY c.total_usd DESC
        LIMIT 50
        """
    )
    return {
        "cycles": cycles,
        "fan_out": fan_out,
        "top_mules_pagerank": top_mules,
        "louvain_communities": communities,
        "cases": cases,
    }


@app.get("/graph/case/{case_id}")
def graph_case(case_id: str):
    rows = run_cypher(
        """
        MATCH (c:LaunderingCase {case_id: $case_id})<-[st:PART_OF]-(t:Transaction)
        MATCH (a:Account)-[:SENT]->(t)-[:RECEIVED_BY]->(b:Account)
        RETURN c.pattern_type AS pattern_type, c.pattern_detail AS pattern_detail,
               st.step_no AS step_no, a.account_id AS from_account, b.account_id AS to_account,
               t.amount_usd AS amount_usd, t.payment_currency AS currency, t.payment_format AS payment_format
        ORDER BY st.step_no ASC
        """,
        {"case_id": case_id},
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")
    nodes = {}
    edges = []
    for r in rows:
        nodes[r["from_account"]] = {"id": r["from_account"], "label": r["from_account"], "suspicious": True}
        nodes[r["to_account"]] = {"id": r["to_account"], "label": r["to_account"], "suspicious": True}
        edges.append({
            "source": r["from_account"],
            "target": r["to_account"],
            "label": f"#{r['step_no']} ${r['amount_usd']:,.0f}",
            "amount_usd": r["amount_usd"],
            "is_laundering": True,
        })
    return {
        "case_id": case_id,
        "pattern_type": rows[0]["pattern_type"],
        "pattern_detail": rows[0]["pattern_detail"],
        "nodes": list(nodes.values()),
        "edges": edges,
    }


@app.get("/account/{account_id}")
def account_360(account_id: str):
    """Polyglot Account 360° Drill-Down combining MongoDB + Neo4j."""
    db = get_mongo_db()
    mongo_acc = db.accounts.find_one({"account_id": account_id}, {"_id": 0})
    recent_txs = list(
        db.transactions.find(
            {"$or": [{"from_account": account_id}, {"to_account": account_id}]},
            {"_id": 0},
        )
        .sort("timestamp", -1)
        .limit(30)
    )
    for tx in recent_txs:
        if hasattr(tx.get("timestamp"), "isoformat"):
            tx["timestamp"] = tx["timestamp"].isoformat()

    neo_profile = run_cypher(
        """
        MATCH (a:Account {account_id: $acc})
        OPTIONAL MATCH (e:Entity)-[:OWNS]->(a)
        OPTIONAL MATCH (a)-[:HELD_AT]->(b:Bank)
        OPTIONAL MATCH (a)-[:LOCATED_IN]->(c:Country)
        RETURN a.account_id AS account_id, a.source AS source, a.is_suspicious AS is_suspicious,
               a.laundering_count AS laundering_count, a.pagerank AS pagerank,
               a.wcc_id AS wcc_id, a.louvain_community AS louvain_community,
               e.entity_name AS entity_name, b.bank_name AS bank_name, c.name AS country
        """,
        {"acc": account_id},
    )
    if not mongo_acc and not neo_profile:
        raise HTTPException(status_code=404, detail=f"Account {account_id} not found")

    ego_edges = run_cypher(
        """
        MATCH (a:Account {account_id: $acc})-[r:TRANSFERRED_TO]-(n:Account)
        RETURN startNode(r).account_id AS source, endNode(r).account_id AS target,
               r.tx_count AS tx_count, round(r.total_usd, 2) AS total_usd,
               r.is_laundering AS is_laundering,
               startNode(r).is_suspicious AS src_susp, endNode(r).is_suspicious AS dst_susp
        ORDER BY r.is_laundering DESC, r.total_usd DESC
        LIMIT 40
        """,
        {"acc": account_id},
    )

    nodes_map = {account_id: {"id": account_id, "label": account_id, "suspicious": bool(neo_profile and neo_profile[0].get("is_suspicious")), "is_focus": True}}
    edges = []
    for e in ego_edges:
        for nid, susp in ((e["source"], e["src_susp"]), (e["target"], e["dst_susp"])):
            if nid not in nodes_map:
                nodes_map[nid] = {"id": nid, "label": nid, "suspicious": bool(susp), "is_focus": False}
        edges.append({
            "source": e["source"],
            "target": e["target"],
            "label": f"${e['total_usd']:,.0f} ({e['tx_count']}x)",
            "is_laundering": bool(e["is_laundering"]),
        })

    return {
        "account_id": account_id,
        "mongodb_profile": mongo_acc,
        "recent_transactions": recent_txs,
        "neo4j_gds_profile": neo_profile[0] if neo_profile else None,
        "ego_graph": {"nodes": list(nodes_map.values()), "edges": edges},
    }


@app.get("/benchmarks/results")
def benchmark_results():
    res_path = BASE_DIR / "benchmarks" / "results" / "benchmark_results.json"
    if not res_path.exists():
        raise HTTPException(status_code=404, detail="Benchmark results not generated yet")
    return json.loads(res_path.read_text(encoding="utf-8"))
