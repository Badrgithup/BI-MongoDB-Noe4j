"""
Automated Data Consistency & Polyglot API Smoke Tests (Hassine + Badr)
Verifies exact parity across ETL summary, MongoDB, Neo4j, and FastAPI endpoints.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from neo4j import GraphDatabase
from pymongo import MongoClient

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://aml_admin:aml_secret_2026@localhost:27017/aml_bi?authSource=admin")
MONGO_DB = os.getenv("MONGO_DB", "aml_bi")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASS = os.getenv("NEO4J_PASS", "aml_neo4j_2026")


@pytest.fixture(scope="module")
def etl_summary():
    p = BASE_DIR / "data" / "clean" / "etl_summary.json"
    assert p.exists(), "Run etl/clean_datasets.py first"
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def mongo_db():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    yield client[MONGO_DB]
    client.close()


@pytest.fixture(scope="module")
def neo_driver():
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))
    yield driver
    driver.close()


def test_mongodb_counts_match_etl(etl_summary, mongo_db):
    assert mongo_db.transactions.count_documents({}) == etl_summary["total_transactions"]
    assert mongo_db.transactions.count_documents({"is_laundering": 1}) == etl_summary["total_laundering_transactions"]
    assert mongo_db.transactions_ts.count_documents({}) == etl_summary["total_transactions"]
    assert mongo_db.accounts.count_documents({}) == etl_summary["total_accounts"]
    assert mongo_db.fx_rates.count_documents({}) == etl_summary["total_fx_rates"]
    assert mongo_db.laundering_cases.count_documents({}) == etl_summary["total_cases"]


def test_mongodb_materialized_kpis_match_etl(etl_summary, mongo_db):
    snap = mongo_db.bi_kpi_snapshots.find_one({})
    assert snap is not None
    ov = snap["overall"]
    assert ov["total_transactions"] == etl_summary["total_transactions"]
    assert ov["laundering_transactions"] == etl_summary["total_laundering_transactions"]
    assert abs(ov["total_volume_usd"] - etl_summary["total_volume_usd"]) < 100.0


def test_neo4j_counts_match_etl(etl_summary, neo_driver):
    with neo_driver.session() as s:
        acc_cnt = s.run("MATCH (a:Account) RETURN count(a) AS c").single()["c"]
        ent_cnt = s.run("MATCH (e:Entity) RETURN count(e) AS c").single()["c"]
        bank_cnt = s.run("MATCH (b:Bank) RETURN count(b) AS c").single()["c"]
        ctry_cnt = s.run("MATCH (c:Country) RETURN count(c) AS c").single()["c"]
        case_cnt = s.run("MATCH (l:LaunderingCase) RETURN count(l) AS c").single()["c"]
        edge_cnt = s.run("MATCH ()-[r:TRANSFERRED_TO]->() RETURN count(r) AS c").single()["c"]
        edge_tx_sum = s.run("MATCH ()-[r:TRANSFERRED_TO]->() RETURN sum(r.tx_count) AS c").single()["c"]
        gds_cnt = s.run("MATCH (a:Account) WHERE a.pagerank IS NOT NULL RETURN count(a) AS c").single()["c"]

    assert acc_cnt == etl_summary["neo4j"]["accounts"]
    assert ent_cnt == etl_summary["neo4j"]["entities"]
    assert bank_cnt == etl_summary["neo4j"]["banks"]
    assert ctry_cnt == etl_summary["neo4j"]["countries"]
    assert case_cnt == etl_summary["neo4j"]["laundering_cases"]
    assert edge_cnt == etl_summary["neo4j"]["transferred_to_edges"]
    assert edge_tx_sum == etl_summary["total_transactions"]
    assert gds_cnt > 0, "GDS PageRank scores must be written back to :Account nodes"


def test_fastapi_endpoints():
    from api.main import app

    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json() == {"mongodb": "ok", "neo4j": "ok"}

        kpis = client.get("/kpis/overview")
        assert kpis.status_code == 200
        assert len(kpis.json()["payment_formats"]) > 0

        typo = client.get("/kpis/typologies")
        assert typo.status_code == 200
        assert len(typo.json()["saml_typologies"]) > 0

        rings = client.get("/graph/rings?limit=5")
        assert rings.status_code == 200
        data = rings.json()
        assert len(data["top_mules_pagerank"]) > 0
        assert len(data["cases"]) > 0

        case_id = data["cases"][0]["case_id"]
        cg = client.get(f"/graph/case/{case_id}")
        assert cg.status_code == 200
        assert len(cg.json()["edges"]) > 0

        acc_id = data["top_mules_pagerank"][0]["account_id"]
        a360 = client.get(f"/account/{acc_id}")
        assert a360.status_code == 200
        assert a360.json()["mongodb_profile"] is not None
        assert a360.json()["neo4j_gds_profile"] is not None
