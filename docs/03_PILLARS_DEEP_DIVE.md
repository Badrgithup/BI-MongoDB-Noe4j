# 03 — Technical Deep Dive by Team Pillar & Defense Q&A Prep

This guide gives **Hassine**, **Bess**, **Mouadh**, and **Badr** complete mastery of their own pillar — and lets any teammate answer technical questions about another pillar during the Jan 29/30 validation.

---

## Pillar 1: Hassine — Data Engineering, ETL & DevOps

### Owned Files
- `docker-compose.yml` · `setup.ps1` · `.env`
- `etl/clean_datasets.py` · `etl/load_mongo.py` · `etl/load_neo4j.py`
- `scripts/backup_restore.ps1` · `docs/data_quality_report.md`

### Key Technical Mechanics
1. **Memory-Safe Streaming ETL**: Raw inputs total `1.44 GB` (`14.58M` rows). `clean_datasets.py` streams `HI-Small_Trans.csv` (`250K` chunks) and `SAML-D.csv` (`300K` chunks), keeping **100% of `is_laundering == 1`** rows (`5,177 + 9,873 = 15,050`) and Bernoulli-sampling normal rows to hit an exact `500,000 + 500,000 = 1,000,000` working slice (reproducible via `RANDOM_SEED=42`).
2. **Data Quality Guarantees**:
   - Duplicate `Account` header in IBM AML fixed via explicit column list (`from_account`, `to_account`).
   - 25 currency strings mapped to ISO-4217; `amount_usd = amount_paid / rate_per_usd`.
   - SAML-D numeric account IDs prefixed with `SAML_` so zero IDs collide with IBM hex IDs.
3. **Batched Database Loading**:
   - MongoDB: `insert_many(..., ordered=False)` in `25,000`-doc batches (`transactions` + `transactions_ts`).
   - Neo4j: `LOAD CSV WITH HEADERS ... CALL { ... } IN TRANSACTIONS OF 20000 ROWS` (prevents JVM heap exhaustion).

### Anticipated Defense Questions (Hassine)
- *Q: Why did you sample 1M rows instead of loading all 14.58M?*  
  A: Stratified sampling keeps **100% of all 15,050 laundering alerts** and all ground-truth pattern accounts, preserving full AML recall while keeping local Docker ETL/load/GDS execution under 10 minutes on a laptop.
- *Q: How do you guarantee MongoDB and Neo4j hold the exact same data?*  
  A: `clean_datasets.py` writes `etl_summary.json` as the single source of truth, and `tests/test_polyglot.py` asserts exact row/node/edge/USD parity across ETL, MongoDB, and Neo4j.

---

## Pillar 2: Bess (Bessem) — MongoDB Modeling, CRUD & BI Aggregations

### Owned Files
- `mongo/schemas.js` · `mongo/crud_demo.js` · `mongo/aggregations.js` · `mongo/indexes_explain.js`

### Verified `explain("executionStats")` Before vs. After Table

| Query | Before Indexing | After Compound Indexing | Docs Examined Reduction | Speedup |
|---|---|---|---|---|
| **Q1**: Account laundering lookup | `COLLSCAN` — **3,091 ms** (`1,000,000` docs) | `IXSCAN` — **4 ms** (`13` docs) | `99.9987%` fewer docs | **772.8×** |
| **Q2**: Bank + laundering + `>$1k` | `COLLSCAN` — **1,262 ms** (`1,000,000` docs) | `IXSCAN` — **4 ms** (`17` docs) | `99.9983%` fewer docs | **315.5×** |
| **Q3**: SAML-D cross-border laundering | `COLLSCAN` — **1,110 ms** (`1,000,000` docs) | `IXSCAN` — **3 ms** (`50` docs) | `99.9950%` fewer docs | **370.0×** |

### Summary of 9 Analytical Pipelines (`mongo/aggregations.js`)
1. **Live `$lookup` FX + Payment Format KPIs** → `$out: bi_payment_format_kpis` (uses `$lookup`, `$unwind`, `$toUpper`, `$divide`, `$round`).
2. **Hourly Velocity Bursts** → `$out: bi_hourly_velocity` (uses `$hour`, `$dayOfWeek`).
3. **Cross-Border Corridor Risk (SAML-D)** → `$out: bi_corridor_risk` (uses `$concat`, `$match`, `$group`).
4. **Top 25 High-Risk Banks (IBM)** → `$out: bi_bank_risk` (uses conditional `$sum` with `$cond`).
5. **SAML-D Laundering Typologies** (uses `$match`, `$group`, `$sort`, `$skip`, `$limit`).
6. **Embedded Pattern Step Analysis** (uses `$unwind` on `laundering_cases.steps`, `$addToSet`, `$size`).
7. **Multi-Currency Concentration Risk** (top currencies: `USD` `$66.5B`, `EUR` `$29.9B`, `CAD` `$19.8B`, `GBP` `$13.7B` with highest laundering rate `1.808%`).
8. **Executive Multi-KPI Snapshot** → `$facet` + `$out: bi_kpi_snapshots` (computes overall, by-source, and top-currencies in a single pass).
9. **Native Time-Series Daily Rollup** on `transactions_ts` (`$dateToString` over `meta.source: "IBM_HI_SMALL"`).

### Anticipated Defense Questions (Bess)
- *Q: Why embed `bank` and `entity` in `accounts`, but reference `transactions`?*  
  A: Bank and entity are `1..1` bounded metadata (~200 bytes), whereas an active account can have hundreds of thousands of transactions (`1..huge`), which would grow unboundedly and hit MongoDB's 16 MB BSON limit.
- *Q: Why materialize `bi_kpi_snapshots` with `$out`?*  
  A: Scanning 1M transactions takes ~1.6s; materializing pre-aggregated snapshots lets the Streamlit executive dashboard render in `<10 ms`.

---

## Pillar 3: Mouadh — Neo4j Modeling, Cypher & Graph Data Science

### Owned Files
- `neo4j/constraints_indexes.cypher` · `neo4j/aml_queries.cypher` · `neo4j/gds_algorithms.cypher` · `neo4j/bloom/`

### Verified GDS Algorithm Results (`aml_flow_graph`: 640,703 nodes, 658,394 edges)

| Algorithm | Runtime | Key Output | AML Meaning |
|---|---|---|---|
| **Graph Projection** | `6,068 ms` | `640,703` nodes, `658,394` edges | In-memory weighted directed flow graph (`total_usd`, `tx_count`) |
| **PageRank** (`20 iters`) | `4,045 ms` | Top mule: `81121FAB0` (`16.9109`), `80E6BFD50` (`15.2790`), `100428660` (`12.7725`, 243 laundering txs) | Ranks central money-mule hubs receiving high-value flows from other hubs |
| **WCC** | `363 ms` | `64,414` components | Isolates disconnected laundering rings |
| **Louvain** | `12,662 ms` | `179,914` communities, modularity **`0.9624`** | Detects dense collusion clusters (e.g., Community `209136`: 66 suspicious accounts, 352 laundering txs) |

### Top Verified Cypher AML Findings (`neo4j/aml_queries.cypher`)
- **3-Hop Cycles**: `811C597B0 → 811C599A0 → 812D22980 → 811C597B0` moving **`$45.74M`**.
- **Fan-Out Distributor**: Account `100428660` (*Sole Proprietorship #41*, *Oasis Thrift*) distributing **`$104.43M`** across **236** suspicious targets.
- **Scatter-Gather**: `807EF78D0 → 13 intermediaries → 80EB1AA20` moving **`$537.55M`**.
- **Cross-Border Corridors (SAML-D)**: `UK → Nigeria` (`11.27%` laundering rate, 236/2,094), `UK → Morocco` (`11.18%`, 245/2,191), `UK → UAE` (`10.26%`, 192/1,872), `UK → Albania` (`9.96%`, 213/2,139).
- **Reified Ground-Truth Cases**: `CASE_0216` (`FAN-OUT`, 13 steps, `$692.71M`), `CASE_0125` (`SCATTER-GATHER`, 26 steps, `$537.55M`), `CASE_0357` (`CYCLE`, 11 steps, `$127.76M`).

### Anticipated Defense Questions (Mouadh)
- *Q: Why do you have BOTH `[:TRANSFERRED_TO]` edges AND `:Transaction` nodes?*  
  A: Weighted `[:TRANSFERRED_TO]` edges give GDS and multi-hop Cypher a compact graph (`658K` edges), while reified `:Transaction` nodes for the `15,050` laundering alerts + `3,209` case steps preserve individual timestamps, formats, and step order (`PART_OF {step_no}`).

---

## Pillar 4: Badr — Polyglot API, Benchmarks & Unified BI Dashboard

### Owned Files
- `api/main.py` · `benchmarks/run_benchmarks.py` · `dashboard/app.py` · `tests/test_polyglot.py` · `README.md` · `docs/report/final_report.md` · `docs/slides/defense_deck.md`

### Live Benchmark Results & Engineering Interpretation (`benchmarks/results/benchmark_results.json`)

| Workload | MongoDB (ms) | Neo4j (ms) | Result Analysis (Crucial for Defense Q&A) |
|---|---:|---:|---|
| **2-Hop Reachability (5 seeds)** | `13.61` *(226 docs, capped `$limit:5`)* | `30.47` *(907 distinct accounts, full graph)* | Neo4j explores **4× more distinct accounts** with no limit |
| **3-Hop Reachability (5 seeds)** | `15.75` *(506 docs)* | `31.07` *(1,186 distinct accounts)* | Neo4j latency stays **virtually flat** (`+0.6 ms` for +1 hop!) |
| **4-Hop Reachability (5 seeds)** | `16.27` *(733 docs)* | `31.55` *(1,366 distinct accounts)* | Index-free adjacency keeps 4-hop traversal at `~31 ms` while MongoDB requires `$limit` guardrails to avoid OOM/16MB overflow |
| **1M Tx Rollup by Source** | `1,631.42` *(1,000,000 raw docs)* | `1,396.03` *(658,394 pre-agg edges)* | Comparable full-scan latency; MongoDB wins massively once materialized (`$out` → `<4 ms`) or indexed |
| **Top-10 Banks (500K IBM)** | `2,620.48` *(500K raw docs)* | `1,680.35` *(pre-agg edges)* | Shows the value of pre-aggregation in both engines (`bi_bank_risk` in MongoDB serves in `<2 ms`) |

### FastAPI Endpoints (`api/main.py`)
- `GET /health` — live MongoDB ping + Neo4j `RETURN 1`
- `GET /kpis/overview` — MongoDB materialized KPI snapshots, payment formats, hourly velocity, corridors, banks
- `GET /kpis/typologies` — SAML-D typologies + IBM pattern breakdown
- `GET /graph/rings` — Neo4j 3-hop cycles, Fan-Out, GDS PageRank top mules, Louvain communities, ground-truth cases
- `GET /graph/case/{case_id}` — Reified `:Transaction` subgraph for PyVis interactive graph
- `GET /account/{account_id}` — **Polyglot Account 360°** merging MongoDB profile + 30 recent txs with Neo4j GDS scores + 1-hop ego network
- `GET /benchmarks/results` — Benchmark JSON for Page 4 charts.
