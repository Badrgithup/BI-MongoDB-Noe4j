# AML Polyglot BI Platform — Complete Project Explained

> **No raw code required.** This handbook explains everything we built—what problem it solves, how data flows from raw CSVs to live interactive fraud-ring graphs, what every single file does, why every design choice was made, and how to run and verify the entire platform.

---

## 1. Executive Summary

This platform is an end-to-end **Anti-Money Laundering (AML) Business Intelligence & Graph Intelligence** system that combines **MongoDB 7** and **Neo4j 5 (with Graph Data Science)** behind a unified **FastAPI** bridge and a 5-page **Streamlit** presentation dashboard. It solves a core financial-crime engineering problem: no single database excels at both **high-volume multi-currency KPI rollups** (1,000,000 transactions worth `$181.95B` across 163 currencies) and **multi-hop fraud-ring detection** (3-to-5 hop laundering cycles, smurfing fan-out hubs, scatter-gather chains, and Louvain collusion communities across 640,703 accounts). By pairing MongoDB for indexed/materialized BI analytics with Neo4j for native graph traversals and GDS risk scoring—and proving the tradeoffs quantitatively with live benchmarks and automated parity tests—the platform delivers real-time executive monitoring and Account 360° forensic investigations in one interface.

---

## 2. Architecture & Flow Diagrams

### 2.1 End-to-End Data & Request Flow (User Input → Backend → Databases → UI)

```mermaid
flowchart LR
    subgraph IN["1. Raw Datasets (14.58M rows)"]
        D1["IBM AML HI-Small\n5.08M txns + 518K accounts\n+ 370 pattern blocks"]
        D2["SAML-D Cross-Border\n9.50M txns · 18 countries\n28 laundering typologies"]
        D3["FX Rates\n162 ISO currencies\n+ Sept 2022 BTC rate"]
    end

    subgraph ETL["2. Streaming ETL (Python + Pandas)"]
        E1["etl/clean_datasets.py\nStratified 1M slice\n100% laundering retained (15,050)\nISO FX normalization"]
    end

    subgraph DB["3. Polyglot Databases (Docker)"]
        M["MongoDB 7 (Port 27018)\n• transactions (1M)\n• transactions_ts (1M TS)\n• accounts (640K embedded)\n• fx_rates (163)\n• laundering_cases (370)\n• bi_* materialized ($out)"]
        N["Neo4j 5 + GDS (Port 7687)\n• :Account (640K + GDS)\n• :Entity / :Bank / :Country\n• [:TRANSFERRED_TO] (658K)\n• Reified :Transaction (18K)\n• :LaunderingCase (370)"]
    end

    subgraph API["4. Unified API (FastAPI · Port 8000)"]
        F["api/main.py\nPyMongo + Neo4j Bolt\n/health · /kpis/*\n/graph/* · /account/{id}\n/benchmarks/results"]
    end

    subgraph UI["5. Presentation UI (Streamlit · Port 8501)"]
        U["User interacts with filters,\ncase selectors, table rows,\nand Account ID search"] --> F
        F -->|"JSON responses\n(cached 5 min)"| V["Plotly charts · PyVis graphs\nSparkline KPIs · Rich tables"]
    end

    D1 & D2 & D3 --> E1
    E1 -->|"JSONL bulk load"| M
    E1 -->|"LOAD CSV batches"| N
    M <--> F
    N <--> F
```

### 2.2 Visual Map of the 5-Page Streamlit Layout (`dashboard/app.py`)

```mermaid
flowchart TB
    SB["Sidebar (Persistent)\n• Navigation (st.navigation)\n• Live MongoDB & Neo4j badges\n• Refresh live data button"]

    SB --> P0["Page 1 · Project overview\n(Presentation Landing)\n• 5 top-line KPI cards\n• 4 team pillar cards (Hassine/Bess/Mouadh/Badr)\n• Ch. 1–5 & 'Un Plus' badges"]
    SB --> P1["Page 2 · Executive KPIs\n(MongoDB BI Engine)\n• 4 KPI cards (2 with 24h sparklines)\n• Payment format ($lookup FX) + toggle\n• Hourly velocity burst line chart\n• SAML-D corridors & typology toggle\n• High-risk banks table (column_config)"]
    SB --> P2["Page 3 · Fraud ring explorer\n(Neo4j Cypher + GDS)\n• Pattern pills filter + case selector\n• Interactive PyVis ground-truth graph\n• 4 tabs: PageRank mules (clickable row),\n  Louvain rings, 3-hop cycles, Fan-out hubs"]
    SB --> P3["Page 4 · Account 360°\n(Polyglot Join)\n• Quick-pick mule selector or ID input\n• 4 GDS + alert metric cards\n• Side-by-side MongoDB & Neo4j cards\n• 1-hop PyVis ego network\n• Recent MongoDB transactions ledger"]
    SB --> P4["Page 5 · Benchmarks & proofs\n(Quantitative Evidence)\n• COLLSCAN vs IXSCAN (772.8x chart + table)\n• 2/3/4-hop traversal comparison chart\n• 1M-row analytical rollup comparison chart\n• Raw benchmark measurements table"]

    P2 -.->|"Row click saves account_id\nin st.session_state"| P3
```

---

## 3. File-by-File Breakdown Table

| File | Owner | Exact Purpose | Key Functions / Logic |
|---|---|---|---|
| `docker-compose.yml` | Hassine | Defines the 3-container local infrastructure (`aml_mongodb`, `aml_mongo_express`, `aml_neo4j`) with healthchecks, volumes, and plugins | Maps MongoDB to `27018:27017` (avoiding Windows local MongoDB conflict), auto-installs Neo4j APOC & GDS `2.13.16`, mounts clean CSVs to `/var/lib/neo4j/import` |
| `.env` / `.gitignore` | Hassine | Centralizes database URIs, credentials, and sampling knobs (`500,000` per source, seed `42`) while keeping large data/secrets out of Git | Environment variables read via `python-dotenv` across ETL, API, benchmarks, dashboard, and tests |
| `etl/clean_datasets.py` | Hassine | Memory-safe streaming ETL over `14.58M` raw rows into clean MongoDB JSONL and Neo4j Node/Edge CSVs | `load_fx_rates()`, `parse_patterns()`, `sample_ibm_transactions()`, `sample_saml_transactions()`, `build_accounts()`, `export_neo4j_csvs()`, `write_quality_report()` |
| `etl/load_mongo.py` | Hassine | Bulk-loads cleaned JSONL into MongoDB (`transactions`, `accounts`, `fx_rates`, `laundering_cases`) + creates native Time-Series collection | `load_jsonl_collection()` (25K batches), `load_timeseries_collection()` (`transactions_ts` with `timeField`, `metaField`, `granularity: "minutes"`) |
| `etl/load_neo4j.py` | Hassine | Creates Neo4j constraints/indexes and loads all 12 Node/Edge CSVs in memory-safe batches | `CONSTRAINTS` (6 unique + 4 indexes), `LOAD_STEPS` (`LOAD CSV WITH HEADERS ... CALL { ... } IN TRANSACTIONS`) |
| `scripts/backup_restore.ps1` | Hassine | Demonstrates Course Ch. 3 backup/export/restore workflows inside Docker | `mongodump --gzip`, `mongoexport` (JSON & CSV), `mongorestore` verification (`1,897,473` docs, 0 failures) |
| `setup.ps1` | Hassine | One-command reproducible runner executing Docker → ETL → MongoDB → Neo4j → GDS → Benchmarks → `pytest` | Automates all 8 stages for any teammate pulling the Git repo |
| `mongo/schemas.js` | Bess | Applies MongoDB `$jsonSchema` validation rules to all 4 core collections + negative test | `collMod` validators on `transactions`, `accounts`, `fx_rates`, `laundering_cases`; proves invalid doc is rejected |
| `mongo/crud_demo.js` | Bess | Complete Course Ch. 3 CRUD showcase without polluting production counts | `insertOne/Many`, `find` (`$gt`, `$in`, `$regex`, `$and`, `$or`, dot notation), `updateOne` (`$set`, `$inc`, `$push`, `$unset`), `deleteOne/Many` cleanup |
| `mongo/aggregations.js` | Bess | 9 analytical BI pipelines covering every Course Ch. 4 stage + native Time-Series rollup | `$lookup` FX normalization, `$hour` velocity bursts, SAML-D corridors, bank risk, `$unwind` pattern steps, `$facet` KPI snapshot, `$out` materialized collections (`bi_*`) |
| `mongo/indexes_explain.js` | Bess | Drops non-`_id` indexes, benchmarks 3 AML queries (`COLLSCAN`), creates 10 compound indexes, and re-measures (`IXSCAN`) | `measureQuery()` via `explain("executionStats")` — proved **772.8×**, **315.5×**, and **370.0×** speedups |
| `neo4j/constraints_indexes.cypher` | Mouadh | Standalone Cypher DDL for 6 uniqueness constraints and 4 analytical indexes | Guarantees `O(log N)` node lookup during `LOAD CSV` and Cypher queries |
| `neo4j/aml_queries.cypher` | Mouadh | 10 Cypher AML detection rules covering every Course Ch. 5 clause | 3-hop & 3–5 hop cycles, Fan-Out, Fan-In, Scatter-Gather, SAML-D corridors, reified `:LaunderingCase` audit, beneficial ownership, bank exposure, CRUD |
| `neo4j/gds_algorithms.cypher` | Mouadh | Graph Data Science pipeline projecting `aml_flow_graph` and writing analytical scores back to `:Account` nodes | `gds.graph.project`, `gds.pageRank.write`, `gds.wcc.write` (`64,414` rings), `gds.louvain.write` (`179,914` clusters, modularity `0.9624`), GDS property indexes |
| `neo4j/bloom/aml_bloom_perspective.json` | Mouadh | Importable Neo4j Bloom perspective + 4 saved defense search phrases + rule-based styling | Colors suspicious accounts red, sizes by `pagerank`, enables 1-click cycle & case exploration in Neo4j Desktop |
| `api/main.py` | Badr | Unified FastAPI bridge connecting PyMongo and the Neo4j Python Bolt driver | `/health`, `/kpis/overview`, `/kpis/typologies`, `/graph/rings` (indexed), `/graph/case/{case_id}`, `/account/{account_id}` (Account 360°), `/benchmarks/results` |
| `benchmarks/run_benchmarks.py` | Badr | Head-to-head MongoDB vs. Neo4j benchmark suite + Neo4j `PROFILE` audit + chart exporter | `time_fn()` (warmup + 3-run median) for 2/3/4-hop traversals and 1M-row rollups; saves CSV, JSON, and PNG charts |
| `.streamlit/config.toml` | Badr | Dark Financial Compliance theme config (Streamlit 1.57) | Deep slate `#0F172A` canvas, `#1E293B` cards, `#60A5FA` / `#34D399` / `#F87171` accents, `Inter` + `JetBrains Mono` fonts |
| `dashboard/app.py` | Badr | 5-page presentation & live analytics Streamlit app | `st.navigation`, `page_overview()`, `page_executive_kpis()`, `page_fraud_rings()`, `page_account_360()`, `page_benchmarks()`, `render_pyvis()`, `style_fig()` |
| `tests/test_polyglot.py` | Hassine + Badr | Automated `pytest` verification suite proving exact data parity and API health | 4 tests (`test_mongodb_counts_match_etl`, `test_mongodb_materialized_kpis_match_etl`, `test_neo4j_counts_match_etl`, `test_fastapi_endpoints`) — **4/4 PASSED** |
| `docs/*` & `README.md` | All 4 | Frozen schema contract, data quality report, 4 deep-dive docs, final report, and defense slide outline | Ready-to-use material for report submission and 15-minute live defense |

---

## 4. Key Logic & Design Choices (Plain English)

### Why Polyglot Persistence (MongoDB + Neo4j) instead of one database?
- **MongoDB** stores flexible transaction documents and pre-materializes multi-currency BI rollups (`bi_kpi_snapshots`) so executive KPIs load in **<10 ms** and indexed lookups drop from **3,091 ms → 4 ms (772.8× faster)**. However, running deep recursive joins (`$graphLookup`) across 1M raw documents without strict `$limit` guardrails risks memory/16 MB BSON limits.
- **Neo4j** uses index-free adjacency: hopping from 2 hops to 4 hops across **640,703 accounts** stayed virtually flat (**30.5 ms → 31.6 ms**) while exploring up to **1,366 distinct accounts** with zero limits, and Neo4j GDS computed global **PageRank, WCC, and Louvain** over the entire network in ~17 seconds total.

### Why Stratified Sampling (1M rows) + Namespace Isolation?
- Streaming `14.58M` raw rows into a reproducible `500K IBM + 500K SAML-D` slice retains **100% of all 15,050 laundering alerts** and **100% of the 370 ground-truth pattern cases** (verified against `HI-Small_accounts.csv` at 99.9998% join fidelity after catching and fixing an initial `LI-Small` vs. `HI-Small` dataset mismatch).
- SAML-D numeric account IDs are prefixed with `SAML_` so they can never collide with IBM hexadecimal account IDs.
- Because `currency-rates.csv` lacks Bitcoin, we added a documented Sept 2022 reference rate (`0.00005 BTC/USD`, flagged `is_assumed_rate: true`) covering `14,371` IBM BTC rows.

### Why Dual Graph Representation in Neo4j?
- Storing every raw transaction as a node would create 1M intermediate nodes that slow down GDS. Instead, we created **658,394 weighted `[:TRANSFERRED_TO]` edges** for fast multi-hop Cypher & GDS, AND **reified `:Transaction` nodes** (`[:SENT]` / `[:RECEIVED_BY]` / `[:PART_OF]`) exclusively for the `15,050` laundering alerts and `3,209` pattern steps—directly implementing Course Chapter 5's reification pattern.

### Why FastAPI in the Middle instead of Streamlit Connecting Directly to Databases?
- Decoupling the database drivers (`PyMongo` + `neo4j` Bolt) into `api/main.py` keeps connection pools clean, exposes Swagger docs (`/docs`) for defense demonstrations, lets `pytest` smoke-test every endpoint independently via `TestClient`, and allows Streamlit to cache JSON responses (`@st.cache_data(ttl=300)`).

### Why These Streamlit 1.57 & Anti-UI-Slop Decisions?
- **No generic default UI**: Applied Streamlit 1.57's dark **Financial Dashboard** palette (`#0F172A` deep slate + `#1E293B` cards + `Inter`/`JetBrains Mono`) so the dashboard looks like a real compliance workstation.
- **No deprecated patterns**: Removed `use_container_width`, replaced sidebar radios with `st.navigation` + `st.Page`, replaced emojis with **Material Symbols** (`:material/...:`), and used sentence casing throughout.
- **No raw JSON walls or clipped charts**: Replaced `st.json()` on Account 360° with structured side-by-side cards; moved Plotly titles into card headers, hid noisy colorbars, added `automargin=True`, and switched PyVis to `cdn_resources="remote"`—verified in a live browser audit with **0 errors and 0 overlaps** across all 5 pages.

---

## 5. Run & Verify Guide

### Prerequisites
1. Open **Docker Desktop** and wait until the engine is running.
2. Ensure Python dependencies are installed:
   ```powershell
   pip install -r requirements.txt
   ```

### Full End-to-End Setup (First Time or Fresh Machine)
```powershell
cd c:\Users\youns\Desktop\BI
.\setup.ps1
```

### Launch the Live App (Two PowerShell Terminals)
```powershell
# Terminal 1 — FastAPI Polyglot Bridge (http://127.0.0.1:8000/docs)
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — 5-Page Streamlit BI Dashboard (http://localhost:8501)
python -m streamlit run dashboard/app.py --server.port 8501
```

### Run Automated Verification & Backup/Restore Demo
```powershell
# Verify exact ETL = MongoDB = Neo4j parity + all FastAPI endpoints (4/4 tests)
python -m pytest -v tests/

# Verify MongoDB backup, export, and restore (Course Ch. 3)
.\scripts\backup_restore.ps1
```

### Live URLs
- **Streamlit Presentation & BI Dashboard**: `http://localhost:8501`
- **FastAPI Swagger Docs**: `http://127.0.0.1:8000/docs`
- **Neo4j Browser**: `http://localhost:7474` (`neo4j` / `aml_neo4j_2026`)
- **Mongo Express**: `http://localhost:8081`
