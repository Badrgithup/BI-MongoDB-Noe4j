# AML Polyglot BI Intelligence Platform (MongoDB 7 + Neo4j 5 GDS)

An end-to-end **Polyglot Persistence Business Intelligence** platform for **Anti-Money Laundering (AML)** monitoring and fraud-ring investigation. It pairs **MongoDB 7** (high-volume document BI aggregations, `$jsonSchema`, native Time-Series) with **Neo4j 5 + APOC + Graph Data Science** (3–5 hop laundering cycles, reified suspicious subgraphs, PageRank, WCC, Louvain), unified via **FastAPI** and presented in a 5-page **Streamlit 1.57** dark financial dashboard.

---

## Verified Highlights

| Metric | Live Verified Result |
|---|---|
| **Unified Dataset** | **1,000,000 transactions** (500K IBM HI-Small + 500K SAML-D) retaining **100% of all 15,050 laundering alerts** (`$181.95B` USD normalized across 163 FX rates) |
| **Graph Scale** | **640,703** `:Account` nodes · **148,089** `:Entity` · **14,300** `:Bank` · **18** `:Country` · **658,394** `[:TRANSFERRED_TO]` edges · **18,259** reified `:Transaction` nodes · **370** `:LaunderingCase` blocks |
| **MongoDB Optimization** | `explain("executionStats")` compound index proof: `COLLSCAN` **3,091 ms → 4 ms** (`IXSCAN`) = **772.8× speedup** |
| **Neo4j GDS** | **PageRank** (`4.05s`), **WCC** (`64,414` components in `363 ms`), **Louvain** (`179,914` communities, modularity **`0.9624`**) written back to `:Account` nodes |
| **Backup & Restore** | `mongodump --gzip`, `mongoexport` (JSON/CSV), and `mongorestore` verified (**1,897,473 documents restored, 0 failures**) |
| **Automated QA** | `pytest -v tests/` **4 / 4 PASSED** (exact ETL = MongoDB = Neo4j parity + all FastAPI endpoints) + 5-page live browser QA (**0 errors**) |

---

## Start Here — Non-Technical Guides & Presentation

- **[PROJECT_EXPLAINED.md](PROJECT_EXPLAINED.md)** — Plain-English explanation of everything built, Mermaid architecture & UI flowcharts, file-by-file breakdown, and design choices.
- **[PROJECT_PRESENTATION.pptx](PROJECT_PRESENTATION.pptx)** — 12-slide widescreen dark-theme defense deck with native charts, benchmark visuals, and speaker notes on every slide.
- **[PROJECT_HANDBOOK.pdf](PROJECT_HANDBOOK.pdf)** — Formatted offline A4 handbook.
- **Deep-Dive Documentation (`docs/`)**:
  - [docs/01_SYSTEM_ARCHITECTURE.md](docs/01_SYSTEM_ARCHITECTURE.md)
  - [docs/02_STEP_BY_STEP_EXECUTION_LOG.md](docs/02_STEP_BY_STEP_EXECUTION_LOG.md)
  - [docs/03_PILLARS_DEEP_DIVE.md](docs/03_PILLARS_DEEP_DIVE.md)
  - [docs/04_VERIFICATION_AND_OPERATIONS_GUIDE.md](docs/04_VERIFICATION_AND_OPERATIONS_GUIDE.md)
  - [docs/schemas_contract.md](docs/schemas_contract.md) · [docs/data_quality_report.md](docs/data_quality_report.md)
  - [docs/report/final_report.md](docs/report/final_report.md) · [docs/slides/defense_deck.md](docs/slides/defense_deck.md)

---

## Team Ownership (4 Equal Pillars)

| Member | Owned Pillar | Key Deliverables |
|---|---|---|
| **Hassine** | Data Engineering, ETL & DevOps | [docker-compose.yml](docker-compose.yml), [setup.ps1](setup.ps1), [etl/clean_datasets.py](etl/clean_datasets.py), [etl/load_mongo.py](etl/load_mongo.py), [etl/load_neo4j.py](etl/load_neo4j.py), [scripts/backup_restore.ps1](scripts/backup_restore.ps1) |
| **Bess (Bessem)** | MongoDB Modeling, CRUD & BI | [mongo/schemas.js](mongo/schemas.js), [mongo/crud_demo.js](mongo/crud_demo.js), [mongo/aggregations.js](mongo/aggregations.js), [mongo/indexes_explain.js](mongo/indexes_explain.js) |
| **Mouadh** | Neo4j Modeling, Cypher & GDS | [neo4j/constraints_indexes.cypher](neo4j/constraints_indexes.cypher), [neo4j/aml_queries.cypher](neo4j/aml_queries.cypher), [neo4j/gds_algorithms.cypher](neo4j/gds_algorithms.cypher), [neo4j/bloom/aml_bloom_perspective.json](neo4j/bloom/aml_bloom_perspective.json) |
| **Badr** | Polyglot API, Benchmarks & UI | [api/main.py](api/main.py), [benchmarks/run_benchmarks.py](benchmarks/run_benchmarks.py), [dashboard/app.py](dashboard/app.py), [.streamlit/config.toml](.streamlit/config.toml), [tests/test_polyglot.py](tests/test_polyglot.py) |

---

## Quick Start (Reproducible Setup)

### 1. Prerequisites
- **Docker Desktop** running
- **Python 3.10+**
- Copy `.env.example` to `.env`:
  ```powershell
  Copy-Item .env.example .env
  ```
- Place the 5 raw dataset files into `data/raw/`:
  - [IBM AML HI-Small](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml): `HI-Small_Trans.csv`, `HI-Small_accounts.csv`, `HI-Small_Patterns.txt`
  - [SAML-D](https://www.kaggle.com/datasets/berkanoztas/synthetic-transaction-monitoring-dataset-aml): `SAML-D.csv`
  - [Currency Exchange Rates](https://www.kaggle.com/datasets/nadeembabar/currency-exchange-rates): `currency-rates.csv`

### 2. Install Dependencies & Run Full Pipeline
```powershell
pip install -r requirements.txt
.\setup.ps1
```
`setup.ps1` starts Docker Compose, runs streaming ETL, loads MongoDB + Time-Series, applies `$jsonSchema` / compound indexes / CRUD / 9 BI aggregations, loads Neo4j via `LOAD CSV`, runs GDS (`PageRank`, `WCC`, `Louvain`), executes head-to-head benchmarks, and runs `pytest`.

### 3. Launch Live FastAPI + Streamlit Dashboard
Open two PowerShell terminals:
```powershell
# Terminal 1 — FastAPI Polyglot Bridge
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — 5-Page Streamlit BI Dashboard
python -m streamlit run dashboard/app.py --server.port 8501
```

### 4. Live Interfaces
- **Streamlit BI Dashboard**: http://localhost:8501
- **FastAPI Swagger Docs**: http://127.0.0.1:8000/docs
- **Neo4j Browser**: http://localhost:7474 (`neo4j` / `aml_neo4j_2026`)
- **Mongo Express**: http://localhost:8081

---

## Verification & Backup Demo

```powershell
# Automated ETL = MongoDB = Neo4j parity + API smoke tests
python -m pytest -v tests/

# MongoDB mongodump / mongoexport / mongorestore showcase
.\scripts\backup_restore.ps1
```
