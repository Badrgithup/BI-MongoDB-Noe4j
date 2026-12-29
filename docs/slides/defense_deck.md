# Defense Presentation Outline & 15-Minute Live Demo Script

**Format:** 15 minutes total (4 members × ~3.5 min each) + Live Demo + Q&A.

---

## Slide Deck Structure (14 Slides — Equal 3–4 Slides per Member)

### Intro & Architecture (All / Badr — Slides 1–2)
- **Slide 1**: Title — *Polyglot Persistence BI Platform for Anti-Money Laundering (MongoDB + Neo4j)*
- **Slide 2**: Problem Statement, 3Vs (14.58M raw txns → 1M stratified slice, 100% laundering retained), and Polyglot Architecture diagram (MongoDB CP/BI vs. Neo4j ACID/Graph).

### Pillar 1: Hassine — Data Engineering, ETL & DevOps (Slides 3–5)
- **Slide 3**: 3 Complementary Datasets (IBM HI-Small + SAML-D + FX Rates) & Data Quality Fixes (duplicate `Account` header, 25 currency names → ISO, documented BTC rate, namespace isolation).
- **Slide 4**: Reproducible Infrastructure (`docker-compose.yml`: MongoDB 7, Neo4j 5 + APOC + GDS, Mongo Express) & Batched Loaders (`load_mongo.py`, `load_neo4j.py`).
- **Slide 5**: Data Consistency Parity (ETL = MongoDB = Neo4j exact counts) & Backup/Restore Demo (`mongodump` / `mongorestore` / `mongoexport`).

### Pillar 2: Bess — MongoDB Modeling, CRUD & BI Aggregations (Slides 6–8)
- **Slide 6**: BSON Data Modeling (1..1/1..few Embedding in `accounts` & `laundering_cases` vs. 1..huge Referencing in `transactions`, Sharding Key `{from_bank_id: 1, timestamp: 1}`).
- **Slide 7**: `$jsonSchema` Validation Proof, Complete CRUD Operations & Native Time-Series Collection (`transactions_ts`).
- **Slide 8**: 9 BI Aggregation Pipelines (`$lookup` FX, `$facet`, `$out` materialized views) & `explain("executionStats")` Before vs. After Compound Index Speedup Table.

### Pillar 3: Mouadh — Neo4j Modeling, Cypher & Graph Data Science (Slides 9–11)
- **Slide 9**: 6-Step Graph Modeling & Dual Representation (weighted `[:TRANSFERRED_TO]` edges + reified `:Transaction` / `:LaunderingCase` subgraph).
- **Slide 10**: AML Typology Cypher Queries (3–5 hop Cycles, Fan-Out, Fan-In, Scatter-Gather, SAML-D `:Country` Corridors) & `PROFILE` DB-Hits Optimization.
- **Slide 11**: Graph Data Science ("Un Plus"): PageRank mule hubs, WCC laundering rings, Louvain collusion communities + Neo4j Bloom Live Scene.

### Pillar 4: Badr — Polyglot API, Benchmarks & BI Dashboard (Slides 12–14)
- **Slide 12**: FastAPI Polyglot Bridge (PyMongo + Neo4j Bolt) & Account 360° Unified View.
- **Slide 13**: Head-to-Head Benchmark Results (MongoDB `$graphLookup` vs. Neo4j Cypher 2/3/4-hop; MongoDB `$group` vs. Neo4j 1M-row rollup) — proving *why* Polyglot Persistence wins.
- **Slide 14**: Live Demo Walkthrough & Conclusion / Future Work.

---

## Live Demo Runbook (3–4 Minutes)
1. **Page 1 (Streamlit — Executive KPIs)**: Show 1,000,000 transactions, 15,050 alerts, payment format USD bar chart, hourly velocity burst, and top cross-border corridors.
2. **Page 2 (Streamlit — Fraud Ring Explorer)**: Select a `CYCLE` or `SCATTER-GATHER` ground-truth case in the PyVis interactive graph; switch tabs to Top PageRank Mules & Louvain Communities.
3. **Page 3 (Streamlit — Account 360°)**: Pick a top mule account — highlight MongoDB embedded Bank/Entity + transactions on the left and Neo4j GDS PageRank/WCC/Louvain + ego graph on the right.
4. **Page 4 (Streamlit — Benchmarks)**: Show the multi-hop traversal win for Neo4j vs. analytical rollup win for MongoDB.
5. **Backup Insurance**: Record a 2-minute screen capture of Steps 1–4 before Jan 29/30 in case of projector or Docker hiccups.
