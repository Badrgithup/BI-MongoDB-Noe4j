# 04 — Verification, Operations & Grading Rubric Guide

---

## 1. One-Command Reproducible Setup (For Any Teammate)

Prerequisites: **Docker Desktop running**, **Python 3.10+**, and the 5 raw dataset files inside `data/raw/`.

```powershell
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Run the entire pipeline end-to-end (Docker -> ETL -> MongoDB -> Neo4j -> GDS -> Benchmarks -> Pytest)
.\setup.ps1
```

To run the backup/restore showcase (Course Ch. 3):
```powershell
.\scripts\backup_restore.ps1
```

To launch the live Polyglot BI Application (two PowerShell terminals):
```powershell
# Terminal 1 — FastAPI Polyglot Bridge (http://127.0.0.1:8000/docs)
python -m uvicorn api.main:app --port 8000

# Terminal 2 — 4-Page Streamlit BI Dashboard (http://localhost:8501)
python -m streamlit run dashboard/app.py
```

---

## 2. Automated Verification Suite (`tests/test_polyglot.py`)

Command:
```powershell
python -m pytest -v tests/
```

| Test Case | What It Proves | Verified Status |
|---|---|---|
| `test_mongodb_counts_match_etl` | Exact document counts for `transactions` (1M), `transactions_ts` (1M), `accounts` (640,703), `fx_rates` (163), `laundering_cases` (370), and laundering alerts (15,050) match `etl_summary.json` | **PASSED** |
| `test_mongodb_materialized_kpis_match_etl` | `bi_kpi_snapshots` `$facet` + `$out` totals match ETL (`$181,954,723,471.81` USD volume within `$100` floating tolerance) | **PASSED** |
| `test_neo4j_counts_match_etl` | Exact Neo4j node counts (`:Account`, `:Entity`, `:Bank`, `:Country`, `:LaunderingCase`), edge count (`658,394`), `sum(r.tx_count) == 1,000,000`, and non-null GDS `pagerank` properties | **PASSED** |
| `test_fastapi_endpoints` | Live HTTP `200` + schema assertions on `/health`, `/kpis/overview`, `/kpis/typologies`, `/graph/rings`, `/graph/case/{case_id}`, and `/account/{account_id}` (Account 360°) | **PASSED** |

---

## 3. Troubleshooting Playbook

| Symptom | Cause | Fix |
|---|---|---|
| `failed to connect to dockerDesktopLinuxEngine` | Docker Desktop is not running (`com.docker.service` stopped) | Open **Docker Desktop** from the Start Menu and wait for the green engine status |
| `Authentication failed` on MongoDB | Local Windows MongoDB service occupies `27017` | Already fixed: Docker MongoDB uses host port **`27018`** (`MONGO_URI` in `.env`) |
| `pytest` or `uvicorn` not recognized | Python `Scripts/` folder not on Windows `PATH` | Prefix with `python -m` (`python -m pytest`, `python -m uvicorn`, `python -m streamlit`) |
| Neo4j container fails on startup | `/var/lib/neo4j/import` mounted read-only | Keep `./data/clean/neo4j:/var/lib/neo4j/import` without `:ro` in `docker-compose.yml` |
| Streamlit shows `API offline` | FastAPI server not started yet | Start `python -m uvicorn api.main:app --port 8000` before opening Streamlit |

---

## 4. Complete Course Grading Rubric Checklist (Chapters 1–5 + "Un Plus")

- [x] **Ch. 1**: 3Vs justification (`14.58M` → `1M` slice), ACID (Neo4j) vs. CP/BASE (MongoDB) — `docs/01_SYSTEM_ARCHITECTURE.md`, `docs/report/final_report.md`
- [x] **Ch. 2**: BSON document design, `1..1`/`1..few` embedding vs. `1..huge` referencing, sharding key `{from_bank_id: 1, timestamp: 1}` — `docs/schemas_contract.md`
- [x] **Ch. 3**: Complete CRUD (`insertOne/Many`, `$gt/$in/$regex/$and/$or`/dot notation, `$set/$inc/$push/$unset`, `deleteOne/Many`), `mongodump`/`mongorestore`/`mongoexport` — `mongo/crud_demo.js`, `scripts/backup_restore.ps1`
- [x] **Ch. 4**: Full aggregation pipeline (`$match`, `$project` date/math/string ops, `$unwind`, `$group`, `$sort`, `$skip`, `$limit`, `$lookup`, `$out`) — `mongo/aggregations.js`
- [x] **Ch. 5**: 6-step Neo4j modeling, anti-pattern avoidance, relationship-to-node reification (`:Transaction` & `:LaunderingCase`), 10 Cypher queries (`MATCH`, `OPTIONAL MATCH`, `WITH`, `UNWIND`, `COLLECT`, 3–5 hop cycles), constraints/indexes, `PROFILE`, Python Bolt driver, Neo4j Bloom perspective — `neo4j/*.cypher`, `api/main.py`, `neo4j/bloom/`
- [x] **"Un Plus" #1**: Native MongoDB Time-Series (`transactions_ts`), `$jsonSchema` validation proof, `$facet`, `explain("executionStats")` indexing proof (`772.8×` speedup)
- [x] **"Un Plus" #2**: Neo4j Graph Data Science (PageRank, WCC, Louvain modularity `0.9624`) written back to `:Account` nodes
- [x] **"Un Plus" #3**: Quantitative Polyglot Persistence Benchmark suite + PNG charts (`benchmarks/results/`)
- [x] **"Un Plus" #4**: Live FastAPI + 4-page interactive Streamlit BI Dashboard (Plotly + PyVis) + automated `pytest` parity verification.
