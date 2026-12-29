# 02 — Complete Step-by-Step Execution Log

This document records **every single step** executed to build, debug, populate, benchmark, and verify the AML Polyglot BI Platform from an empty folder to a fully verified system.

---

## Step 1: Environment Audit & Initial Planning
- **Workspace inspected**: `c:\Users\youns\Desktop\BI` (initially empty).
- **Local toolchain verified**:
  - Docker CLI `29.9.2` (Docker Desktop installed at `C:\Program Files\Docker\Docker\Docker Desktop.exe`)
  - Python `3.14.3` (`pandas`, `fastapi`, `uvicorn`, `streamlit`, `plotly`, `matplotlib`, `pytest`, `requests` pre-installed)
  - Git `2.53.0`, Node `v24.14.1`, `168.6 GB` free disk space.
- **Missing Python packages installed**:
  ```powershell
  pip install pymongo neo4j pyvis python-dotenv httpx kaggle
  ```

---

## Step 2: Raw Dataset Profiling, Mismatch Detection & Resolution
1. **Unzipped `archive (1).zip` (193.1 MB)** into `data/raw/SAML-D.csv` (`950.02 MB`).
2. **Profiled all raw files**:
   - `HI-Small_Trans.csv` (`453.63 MB`): **5,078,345 rows** (`5,177` laundering = `0.10%`), duplicate `Account` header confirmed, 15 currency names (including `Bitcoin`).
   - `SAML-D.csv` (`950.02 MB`): **9,504,852 rows** (`9,873` laundering = `0.10%`), 18 countries (incl. UK, Nigeria, Morocco, UAE, Albania, USA, Germany, Switzerland), 28 `Laundering_type` labels, 13 currency names (`UK pounds`, `Dirham`, `Moroccan dirham`, etc.).
   - `currency-rates.csv` (`3 KB`): **162 ISO currencies** (`Value` = units per 1 USD, e.g., `EUR = 0.942866`, `GBP = 0.821191`, `JPY = 149.838918`, `MAD = 10.296711`). `BTC` absent.
3. **Caught & Resolved Critical Variant Mismatch**:
   - Initially provided `LI-Small_accounts.csv` (712,685 accounts) and `small-transtion.txt` (117 blocks) were from IBM's **LI-Small** variant. Cross-checking against `HI-Small_Trans.csv` proved only **12,031 / 515,081** transaction accounts and **24 / 1,168** pattern accounts matched.
   - Configured Kaggle API token and downloaded the exact matching **HI-Small** files into `data/raw/`:
     - `HI-Small_accounts.csv` (`32.48 MB`, `518,574` accounts)
     - `HI-Small_Patterns.txt` (`316 KB`, `370` laundering blocks, `3,209` rows across 8 pattern types: `CYCLE` 54, `GATHER-SCATTER` 51, `BIPARTITE` 49, `FAN-OUT` 48, `SCATTER-GATHER` 44, `STACK` 43, `RANDOM` 41, `FAN-IN` 40).
   - **Join Verification Result**: **515,080 / 515,081** transaction accounts matched `HI-Small_accounts.csv` (`99.9998%`), and **3,170 / 3,170** pattern accounts matched both transactions and accounts (`100%`).
4. **Organized `data/raw/`**: Moved `HI-Small_Trans.csv` and `currency-rates.csv` into `data/raw/` and removed redundant archives/mismatched LI files.

---

## Step 3: Phase 1 Foundation & Frozen Schema Contract
Created shared configuration and contract files:
- `.gitignore` (excludes raw/clean large data, backups, `.env`)
- `.env` (centralized credentials, URIs, sampling parameters)
- `requirements.txt`
- `docker-compose.yml` (MongoDB 7.0, Mongo Express, Neo4j 5 Community with APOC + GDS)
- `docs/schemas_contract.md` (froze exact BSON fields, Neo4j labels/relationships, currency mapping, and BTC rate assumption).

---

## Step 4: Streaming ETL Execution (Hassine — `etl/clean_datasets.py`)
Ran `python etl/clean_datasets.py` — **completed in 131.9s**:
1. Loaded 162 FX rates + added documented Sept 2022 `BTC` rate (`0.00005 BTC/USD` = `$20,000/BTC`, `is_assumed_rate: true`).
2. Parsed `HI-Small_Patterns.txt` into `370` structured `laundering_cases` documents (`3,209` steps, `3,170` accounts).
3. Streamed `HI-Small_Trans.csv` in `250,000`-row chunks → fixed duplicate `Account` header → retained **100% of 5,177 laundering rows** + stratified normal sample = **500,000 rows** (`14,371` BTC rows normalized).
4. Streamed `SAML-D.csv` in `300,000`-row chunks → retained **100% of 9,873 laundering rows** + stratified normal sample = **500,000 rows** (`51,129` cross-border rows), prefixed account IDs with `SAML_` for zero collisions.
5. Built **640,703** embedded `accounts` documents (`bank`, `entity`, `tx_stats`).
6. Exported **4 MongoDB JSONL files** (`data/clean/mongo/`: `655.4 MB` total) and **12 Neo4j Node/Edge CSVs** (`data/clean/neo4j/`: `90.9 MB` total), plus `data/clean/etl_summary.json` and `docs/data_quality_report.md`.

---

## Step 5: Docker Compose Launch & 3 Real-World Debugging Fixes
During live container bring-up, we diagnosed and fixed 3 infrastructure issues:

| # | Error Encountered | Root Cause | Permanent Fix Applied |
|---|---|---|---|
| 1 | `neo4j:5.24.0-community: not found` | Docker Hub tag format for Neo4j 5 Community | Updated `docker-compose.yml` to `neo4j:5-community` (auto-installed APOC + GDS `2.13.16`) and `mongo-express:latest` |
| 2 | `chown: changing ownership of '/var/lib/neo4j/import': Read-only file system` | Neo4j startup entrypoint runs `chown` on `/var/lib/neo4j/import` | Removed `:ro` suffix on `./data/clean/neo4j:/var/lib/neo4j/import` mount in `docker-compose.yml` |
| 3 | `pymongo.errors.OperationFailure: Authentication failed` on `localhost:27017` | Host Windows already had a local `MongoDB` service listening on `127.0.0.1:27017` | Remapped Docker `aml_mongodb` host port to **`27018:27017`** in `docker-compose.yml` and updated `MONGO_URI` in `.env` (internal Docker network stayed `mongodb:27017`) |

All 3 containers reached healthy/up state (`aml_mongodb`, `aml_mongo_express`, `aml_neo4j`).

---

## Step 6: Database Loading (Hassine)
1. **MongoDB Bulk Load** (`python etl/load_mongo.py`, **327.4s**):
   - `fx_rates`: **163**
   - `laundering_cases`: **370**
   - `accounts`: **640,703**
   - `transactions`: **1,000,000** (native BSON `ISODate`)
   - `transactions_ts`: **1,000,000** (native Time-Series collection)
2. **Neo4j Batched `LOAD CSV`** (`python etl/load_neo4j.py`, **193.5s**):
   - Created 6 uniqueness constraints + 4 indexes first.
   - Loaded all 12 CSVs via `CALL { ... } IN TRANSACTIONS`:
     - `:Account`: **640,703** | `:Entity`: **148,089** | `:Transaction`: **18,259** (15,050 reified laundering + 3,209 pattern steps) | `:Bank`: **14,300** | `:LaunderingCase`: **370** | `:Country`: **18**
     - `[:TRANSFERRED_TO]`: **658,394** | `[:CORRIDOR_TO]`: **314**.

---

## Step 7: MongoDB Core & "Un Plus" Execution (Bess)
Executed all 4 scripts via `mongosh` inside `aml_mongodb`:
1. **`mongo/schemas.js`**:
   - Caught & fixed MongoDB 7 Draft-4 JSON Schema syntax on `fx_rates` (`exclusiveMinimum: true` requires `minimum: 0`).
   - All 4 validators returned `{ ok: 1 }`; negative insertion test confirmed `[PASS] Schema rejected invalid transaction as expected: Document failed validation`.
2. **`mongo/indexes_explain.js`** (Before vs. After Compound Indexing Proof):
   - **Q1 (Account laundering lookup)**: `COLLSCAN` `3,091 ms` (1,000,000 docs) → `IXSCAN` **`4 ms`** (13 docs) = **`772.8×` speedup**
   - **Q2 (Bank + laundering + >$1k)**: `COLLSCAN` `1,262 ms` (1,000,000 docs) → `IXSCAN` **`4 ms`** (17 docs) = **`315.5×` speedup**
   - **Q3 (SAML-D cross-border laundering)**: `COLLSCAN` `1,110 ms` (1,000,000 docs) → `IXSCAN` **`3 ms`** (50 docs) = **`370.0×` speedup**
3. **`mongo/crud_demo.js`**: Verified `insertOne`, `insertMany`, `find` (`$gt`, `$in`, `$regex`, `$and`, `$or`, dot notation), `updateOne` (`$set`, `$inc`, `$push`, `$unset`), and `deleteOne/Many` cleanup (`3` demo accounts removed).
4. **`mongo/aggregations.js`**: Ran all 9 pipelines, materializing `bi_payment_format_kpis` (11 rows), `bi_hourly_velocity` (24 hours), `bi_corridor_risk` (34 corridors), `bi_bank_risk` (25 banks), and `bi_kpi_snapshots` (exact match: `1,000,000` txns, `15,050` laundering, `$181,954,723,471.81` total USD), plus native `transactions_ts` daily rollups.

---

## Step 8: Neo4j Cypher & GDS Execution (Mouadh)
Executed via `cypher-shell` inside `aml_neo4j`:
1. **`neo4j/gds_algorithms.cypher`**:
   - Projected `aml_flow_graph` (`640,703` nodes, `658,394` relationships) in **6.07s**.
   - **PageRank** (20 iterations, weighted by `total_usd`): **4.05s**, wrote `pagerank` to all `640,703` nodes (top mule: `81121FAB0` = `16.9109`).
   - **WCC**: **363 ms**, identified `64,414` weakly connected components (`wcc_id`).
   - **Louvain**: **12.66s**, identified `179,914` communities with modularity **`0.9624`** (`louvain_community`).
   - Created indexes on `pagerank`, `wcc_id`, `louvain_community`, and dropped in-memory projection to reclaim RAM.
2. **`neo4j/aml_queries.cypher`**: Executed all 10 Cypher AML queries (3-hop cycles up to `$45.74M`, 5-hop rings up to `$55.31M`, Fan-Out up to 236 targets / `$104.43M`, Scatter-Gather chains up to `$537.55M`, SAML-D corridors `UK → Nigeria` `11.27%` & `UK → Morocco` `11.18%`, reified `:LaunderingCase` audit, multi-account beneficial ownership, bank exposure, and CRUD).
3. Packaged **Neo4j Bloom** perspective (`neo4j/bloom/aml_bloom_perspective.json`) + defense guide.

---

## Step 9: Backup/Restore, Benchmarks, API & Automated Tests (Hassine + Badr)
1. **`scripts/backup_restore.ps1`**: Executed full gzipped `mongodump` to `./backups/dump_latest`, `mongoexport` of `laundering_cases` (JSON) & `fx_rates` (CSV), and `mongorestore` verification (**1,897,473 documents restored, 0 failures**).
2. **`benchmarks/run_benchmarks.py`**: Executed 2/3/4-hop traversals, 1M-transaction analytical rollups, and Neo4j `PROFILE` audit; exported `benchmark_results.csv`, `benchmark_results.json`, `benchmark_traversal.png`, and `benchmark_rollup.png`.
3. **`python -m pytest -v tests/`**: **4/4 tests PASSED in 17.49s**:
   - `test_mongodb_counts_match_etl` — PASSED
   - `test_mongodb_materialized_kpis_match_etl` — PASSED
   - `test_neo4j_counts_match_etl` — PASSED
   - `test_fastapi_endpoints` — PASSED (tested `/health`, `/kpis/overview`, `/kpis/typologies`, `/graph/rings`, `/graph/case/{case_id}`, `/account/{account_id}`).
