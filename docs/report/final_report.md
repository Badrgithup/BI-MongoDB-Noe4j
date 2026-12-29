# Final Project Report: Polyglot Persistence BI Platform for Anti-Money Laundering (AML)

**Team:** Hassine (ETL & DevOps) · Bess/Bessem (MongoDB) · Mouadh (Neo4j & GDS) · Badr (API, Benchmarks & Dashboard)

---

## 1. Executive Summary & Course Foundations (Chapter 1)

Financial crime detection requires answering two fundamentally different classes of queries simultaneously:
1. **High-volume analytical rollups** (aggregating millions of multi-currency transactions by time window, payment format, bank, and country corridor).
2. **Deep multi-hop topological traversals** (detecting 3-to-5 hop money laundering cycles, fan-out/fan-in smurfing hubs, scatter-gather layering rings, and collusion communities).

### 3Vs Big Data Justification
- **Volume**: 14.58M raw transactions across IBM AML HI-Small (5.08M) and SAML-D (9.50M), plus 518K accounts; our reproducible stratified working slice retains **1,000,000 transactions** with **100% of all 15,050 laundering alerts** and **640,703 accounts** (`$181.95B` normalized USD flow).
- **Variety**: Structured banking CSVs (with duplicate headers), cross-border jurisdiction records, FX reference tables, and semi-structured multi-line ground-truth pattern blocks (`HI-Small_Patterns.txt`).
- **Velocity**: Minute-level transaction bursts modeled natively in MongoDB Time-Series collections (`transactions_ts`) for hourly velocity spike monitoring.

### ACID vs. CAP / BASE Trade-offs
- **MongoDB (CP / Tunable Consistency)**: Optimized for horizontal scalability, flexible BSON documents, and high-throughput parallel aggregation pipelines (`$group`, `$facet`, `$out`), accepting eventual consistency on secondaries when scaling reads.
- **Neo4j (Full ACID)**: Native graph storage with index-free adjacency guarantees referential integrity across complex multi-hop financial links and transactional consistency for compliance investigations.

---

## 2. Data Engineering, ETL & DevOps (Hassine's Pillar)

- **Infrastructure**: Containerized via `docker-compose.yml` running **MongoDB 7.0**, **Mongo Express**, and **Neo4j 5.24 Community** with **APOC** and **Graph Data Science (GDS)** plugins pre-configured, healthchecks, persistent volumes, and bind-mounted import directories.
- **Cleaning & Normalization** (`etl/clean_datasets.py`):
  - Fixed duplicate `Account` column in IBM AML (`from_account`, `to_account`).
  - Mapped 25 heterogeneous currency strings to ISO-4217 codes and normalized amounts via `amount_usd = amount_paid / rate_per_usd` (with a documented Sept 2022 BTC reference rate of `0.00005 BTC/USD`, `is_assumed_rate: true`, covering 14,371 IBM BTC rows).
  - Parsed all **370 ground-truth laundering cases** (`3,209` steps) from `HI-Small_Patterns.txt` with 100% join fidelity against `HI-Small_accounts.csv`.
  - Isolated SAML-D account namespaces (`SAML_` prefix) to prevent ID collisions.
- **Reproducible Loaders & Backup/Restore**: Bulk PyMongo loader (`etl/load_mongo.py`), batched Neo4j `LOAD CSV ... IN TRANSACTIONS` loader (`etl/load_neo4j.py`), and `scripts/backup_restore.ps1` demonstrating `mongodump`, `mongorestore`, and `mongoexport`.

---

## 3. MongoDB Modeling, CRUD & BI Aggregations (Bess's Pillar)

### Document Modeling (Chapter 2)
- **Embedding (`1..1` / `1..few`)**: `accounts` embeds `bank: {bank_id, bank_name}` and `entity: {entity_id, entity_name, entity_type}`; `laundering_cases` embeds its bounded `steps[]` array.
- **Referencing (`1..huge`)**: `transactions` references `from_account`, `to_account`, and `payment_currency` (joined to `fx_rates` via `$lookup`), preventing unbounded document growth beyond the 16 MB BSON limit.
- **Sharding Key Design**: `{ from_bank_id: 1, timestamp: 1 }` distributes writes across banks while supporting time-bounded compliance queries.

### Validation, CRUD, Pipelines & Indexing ("Un Plus")
- **`$jsonSchema` Validation** (`mongo/schemas.js`): Enforces strict field types, currency ISO length, non-negative amounts, and valid `is_laundering` enums; verified with a negative insertion test.
- **Full CRUD Showcase** (`mongo/crud_demo.js`): `insertOne/Many`, `find` (`$gt`, `$in`, `$regex`, `$and`, `$or`, dot notation), `updateOne` (`$set`, `$inc`, `$push`, `$unset`), and `deleteOne/Many`.
- **9 Analytical Pipelines** (`mongo/aggregations.js`): Live `$lookup` FX normalization, `$hour` hourly velocity bursts, SAML-D cross-border corridor risk rates, top bank exposure, `$unwind` on embedded case steps, `$facet` multi-KPI executive snapshot, `$out` materialization (`bi_kpi_snapshots`, `bi_payment_format_kpis`, `bi_hourly_velocity`, `bi_corridor_risk`, `bi_bank_risk`), and native Time-Series (`transactions_ts`) daily rollups.
- **Compound Index Audit** (`mongo/indexes_explain.js`): Measures `COLLSCAN` vs. `IXSCAN` via `explain("executionStats")` across 3 AML queries (populated upon Docker execution).

---

## 4. Neo4j Graph Modeling, Cypher & GDS (Mouadh's Pillar)

### 6-Step Modeling & Anti-Pattern Avoidance (Chapter 5)
- Avoided storing transaction arrays as node properties and avoided conflating `Entity`, `Account`, and `Bank` into a single node.
- **Dual Representation**:
  1. Aggregated weighted edges `(:Account)-[:TRANSFERRED_TO {tx_count, total_usd, laundering_count, is_laundering}]->(:Account)` (658,394 edges) for fast multi-hop Cypher & GDS algorithms.
  2. **Relationship-to-Node Reification** (`(:Account)-[:SENT]->(:Transaction)-[:RECEIVED_BY]->(:Account)` and `[:PART_OF]->(:LaunderingCase)`) for all 15,050 laundering transactions and 3,209 ground-truth pattern steps (mirroring the course's `ENVOIE_MAIL` → `Mail` evolution).
- **10 Cypher Detection Queries** (`neo4j/aml_queries.cypher`): 3-hop and 3-to-5 hop cycles, Fan-Out distributors, Fan-In hubs, Scatter-Gather chains, SAML-D `:Country-[:CORRIDOR_TO]->:Country` corridors, beneficial-ownership multi-account risk, bank-to-bank exposure, and Cypher CRUD.
- **Graph Data Science ("Un Plus")** (`neo4j/gds_algorithms.cypher`): Projects `aml_flow_graph` and writes back **PageRank** (`pagerank`), **Weakly Connected Components** (`wcc_id`), and **Louvain** (`louvain_community`) onto `:Account` nodes, indexed for instant API lookups.
- **Neo4j Bloom**: Perspective & 4 defense search phrases packaged in `neo4j/bloom/aml_bloom_perspective.json`.

---

## 5. Polyglot API, Benchmarks & BI Dashboard (Badr's Pillar)

- **FastAPI Polyglot Bridge** (`api/main.py`): Connects PyMongo and the official Neo4j Python Bolt driver, exposing KPI, ring detection, case subgraph, benchmark, and Account 360° endpoints.
- **Quantitative Benchmark Suite** (`benchmarks/run_benchmarks.py`): Compares MongoDB `$graphLookup` vs. Neo4j Cypher on 2/3/4-hop suspicious traversals, and MongoDB `$group` vs. Neo4j Cypher on 1M-transaction rollups, plus Neo4j `PROFILE` db-hits audit.
- **4-Page Streamlit BI Dashboard** (`dashboard/app.py`):
  1. *Executive AML KPIs* (MongoDB materialized aggregations + Plotly)
  2. *Fraud Ring Explorer* (Neo4j Cypher + GDS + interactive PyVis graph)
  3. *Account 360° Drill-Down* (Polyglot MongoDB + Neo4j ego network)
  4. *MongoDB vs. Neo4j Benchmarks* (Side-by-side latency & PROFILE audit)

---

## 6. Course Coverage Matrix (Chapters 1–5 + "Un Plus")

| Syllabus Topic | Implementation Artifact |
|---|---|
| Ch. 1: 3Vs, ACID vs. CAP/BASE | `docs/report/final_report.md` §1, polyglot architecture |
| Ch. 2: BSON, Embed vs. Ref, Sharding Key | `docs/schemas_contract.md`, `mongo/schemas.js` |
| Ch. 3: Full CRUD, `mongodump`/`mongoexport` | `mongo/crud_demo.js`, `scripts/backup_restore.ps1` |
| Ch. 4: `$match`, `$project`, `$unwind`, `$group`, `$lookup`, `$sort/$skip/$limit`, `$out` | `mongo/aggregations.js` (9 pipelines) |
| Ch. 5: 6-step modeling, reification, Cypher, constraints/indexes, `PROFILE`, Bolt, Bloom | `neo4j/*.cypher`, `etl/load_neo4j.py`, `api/main.py`, `neo4j/bloom/` |
| **Un Plus**: Time-Series, `$jsonSchema`, `$facet`, `explain("executionStats")` | `etl/load_mongo.py`, `mongo/schemas.js`, `mongo/aggregations.js`, `mongo/indexes_explain.js` |
| **Un Plus**: Neo4j GDS (PageRank, WCC, Louvain) | `neo4j/gds_algorithms.cypher` |
| **Un Plus**: Quantitative Polyglot Benchmark + Live FastAPI/Streamlit App | `benchmarks/run_benchmarks.py`, `api/main.py`, `dashboard/app.py` |
