# 01 — System Architecture & Polyglot Persistence Design

> **Project:** Anti-Money Laundering (AML) Polyglot Business Intelligence Platform  
> **Stack:** Python 3.14 · Pandas · Docker Compose · MongoDB 7.0 · Neo4j 5 Community (+ APOC & GDS 2.13.16) · FastAPI · Streamlit · Plotly · PyVis

---

## 1. Architectural Vision: Why Polyglot Persistence?

Anti-Money Laundering (AML) compliance requires executing two fundamentally different analytical workloads over the same financial ecosystem:

1. **High-Volume Analytical Rollups & Time-Series Monitoring (Document Store — MongoDB 7.0)**
   - Aggregating **1,000,000+ multi-currency transactions** (`$181.95B` total volume) by payment format, hour of day, bank, currency, and cross-border corridor.
   - Performing live FX normalization (`$lookup` against `fx_rates`), multi-KPI executive snapshots (`$facet`), materialized BI views (`$out`), and native Time-Series bucketed rollups (`transactions_ts`).
2. **Multi-Hop Graph Intelligence & Community Detection (Native Graph DB — Neo4j 5 + GDS)**
   - Detecting 3-to-5 hop money laundering cycles (`A → B → C → A`), Fan-Out smurfing distributors, Fan-In collection hubs, Scatter-Gather layering chains, and cross-border jurisdiction corridors.
   - Computing global graph centrality (**PageRank**), ring isolation (**Weakly Connected Components — WCC**), and collusion clusters (**Louvain Modularity**) across **640,703 accounts** and **658,394 weighted flow edges**.

### Course Chapter 1 Alignment (3Vs, ACID vs. CAP / BASE)

| Dimension | MongoDB 7.0 (BI & Rollups) | Neo4j 5 + GDS (Graph Intelligence) |
|---|---|---|
| **Primary Role** | High-volume document storage, FX `$lookup`, Time-Series, materialized KPIs | Index-free adjacency multi-hop traversals, reified case subgraphs, GDS |
| **Consistency Model** | **CP** (tunable write/read concern; BASE eventual consistency on secondaries) | **Full ACID** (strict transactional graph integrity across nodes & edges) |
| **3Vs Handled** | **Volume** (1M txns + 1M TS + 640K accounts), **Velocity** (minute-level TS), **Variety** (nested BSON) | **Variety** (6 node types, 7 relationship types, semi-structured pattern cases) |
| **Strength** | Sub-4ms indexed lookups, `$facet` / `$out` BI aggregations, horizontal sharding | Constant-time hop traversal, native cycle detection, in-memory GDS algorithms |

---

## 2. High-Level End-to-End Architecture

```mermaid
flowchart TB
    subgraph RAW["1. Raw Data Layer (14.58M Raw Rows)"]
        R1["IBM AML HI-Small\nHI-Small_Trans.csv (5.08M)\nHI-Small_accounts.csv (518K)\nHI-Small_Patterns.txt (370 blocks)"]
        R2["SAML-D Cross-Border\nSAML-D.csv (9.50M)\n18 Countries / 28 Typologies"]
        R3["FX Lookup Table\ncurrency-rates.csv (162 ISO)\n+ Documented BTC Rate"]
    end

    subgraph ETL["2. Streaming ETL & Cleaning Layer (Hassine — Python + Pandas)"]
        E1["etl/clean_datasets.py\n- Fix duplicate Account col\n- Stratified 500K + 500K slice\n- Retain 100% laundering (15,050)\n- Map 25 currency names -> ISO\n- Normalize USD = amt / rate\n- Parse 370 pattern blocks\n- Prefix SAML_ account namespace"]
    end

    subgraph STORAGE["3. Polyglot Persistence Layer (Docker Compose)"]
        subgraph MONGO["MongoDB 7.0 (Host 27018 -> 27017) — Bess"]
            M1["transactions (1,000,000 docs)"]
            M2["transactions_ts (1,000,000 TS)"]
            M3["accounts (640,703 embedded)"]
            M4["fx_rates (163 docs)"]
            M5["laundering_cases (370 docs)"]
            M6["bi_* materialized ($out)"]
        end

        subgraph NEO["Neo4j 5 + APOC + GDS (7474 / 7687) — Mouadh"]
            N1[":Account (640,703) + GDS scores"]
            N2[":Entity (148,089) & :Bank (14,300)"]
            N3[":Country (18) & :CORRIDOR_TO (314)"]
            N4["[:TRANSFERRED_TO] (658,394)"]
            N5["Reified :Transaction (18,259)\n& :LaunderingCase (370)"]
        end
    end

    subgraph API["4. Unified Polyglot API & Benchmark Layer (Badr — FastAPI)"]
        A1["api/main.py (Port 8000)\nPyMongo + Neo4j Bolt Driver"]
        A2["benchmarks/run_benchmarks.py\nMongoDB vs Neo4j Suite"]
        A3["tests/test_polyglot.py\nETL = Mongo = Neo4j Parity"]
    end

    subgraph UI["5. Presentation & Exploration Layer"]
        U1["Streamlit 4-Page BI Dashboard (Port 8501)\n1. Executive KPIs | 2. Fraud Rings\n3. Account 360° | 4. Benchmarks"]
        U2["Neo4j Browser (7474) & Bloom Perspective"]
        U3["Mongo Express (8081)"]
    end

    R1 & R2 & R3 --> E1
    E1 -->|"JSONL (data/clean/mongo)"| MONGO
    E1 -->|"Node/Edge CSV (data/clean/neo4j)"| NEO
    MONGO <--> A1
    NEO <--> A1
    MONGO <--> A2
    NEO <--> A2
    A1 --> U1
    NEO --> U2
    MONGO --> U3
```

---

## 3. Container & Network Topology (`docker-compose.yml`)

| Container | Image | Host Port → Container Port | Volumes / Mounts | Purpose |
|---|---|---|---|---|
| `aml_mongodb` | `mongo:7.0` | `27018:27017` *(avoids Windows host MongoDB on 27017)* | `mongo_data:/data/db`, `./data/clean/mongo:/data/import:ro`, `./mongo:/scripts/mongo:ro`, `./backups:/backups` | Primary document store + Time-Series + `$jsonSchema` |
| `aml_mongo_express` | `mongo-express:latest` | `8081:8081` | Connects internally via `mongodb:27017` | Web UI for inspecting BSON collections & indexes |
| `aml_neo4j` | `neo4j:5-community` | `7474:7474` (HTTP), `7687:7687` (Bolt) | `neo4j_data:/data`, `neo4j_logs:/logs`, `./data/clean/neo4j:/var/lib/neo4j/import` *(rw for entrypoint `chown`)*, `./neo4j:/scripts/neo4j:ro` | Native graph DB with APOC + GDS 2.13.16 (`heap 1G–2G`, `pagecache 1G`) |

---

## 4. MongoDB Document Architecture (Chapter 2)

### Embedding vs. Referencing Decision Matrix

| Relationship | Cardinality | Strategy | Collection & Justification |
|---|---|---|---|
| `Account` → `Bank` | `1..1` | **Embed** | `accounts.bank: {bank_id, bank_name}` — avoids join on every account profile read |
| `Account` → `Entity` | `1..1` | **Embed** | `accounts.entity: {entity_id, entity_name, entity_type}` — bounded metadata |
| `Account` → `tx_stats` | `1..1` | **Embed** | Pre-computed `{out_count, in_count, laundering_count}` for instant risk badges |
| `LaunderingCase` → `Steps` | `1..few` (2–30) | **Embed** | `laundering_cases.steps[]` — small bounded array queried atomically via `$unwind` |
| `Account` → `Transactions` | `1..huge` | **Reference** | Dedicated `transactions` collection (`from_account`, `to_account`) — prevents breaching the **16 MB BSON limit** |
| `Transaction` → `FX Rate` | `N..1` | **Reference** | `payment_currency` joins `fx_rates.currency` via `$lookup` for auditable FX conversion |

### Sharding Key & Indexing Design
- **Sharding Key Recommendation**: `{ from_bank_id: 1, timestamp: 1 }`
  - High cardinality bank prefix prevents monotonically-increasing timestamp hotspots while routing bank-level AML queries to a single shard.
- **Production Compound Indexes** (`mongo/indexes_explain.js`):
  - `idx_tx_id_unique`: `{ tx_id: 1 }` (unique)
  - `idx_from_acc_laund_ts`: `{ from_account: 1, is_laundering: 1, timestamp: -1 }`
  - `idx_to_acc_ts`: `{ to_account: 1, timestamp: -1 }`
  - `idx_bank_laund_ts_amt`: `{ from_bank_id: 1, is_laundering: 1, timestamp: -1, amount_usd: -1 }`
  - `idx_src_cb_laund_amt`: `{ source: 1, is_cross_border: 1, is_laundering: 1, amount_usd: -1 }`
  - `idx_currency`: `{ payment_currency: 1 }`
  - On `accounts`: `idx_account_id` (unique), `idx_bank_id`, `idx_entity_id`, `idx_acc_laund_cnt`.
- **Native Time-Series Collection (`transactions_ts`)**:
  - `timeField: "timestamp"`, `metaField: "meta"` (`source`, `from_bank_id`, `payment_currency`, `payment_format`, `is_laundering`), `granularity: "minutes"`. Compressed internally into `system.buckets.transactions_ts` (`256,142` buckets for `1,000,000` events).

---

## 5. Neo4j Property Graph Architecture (Chapter 5)

### 6-Step Graph Model & Dual Representation

```mermaid
graph LR
    E["(:Entity)\nentity_id [UNIQUE]\nentity_name, entity_type"] -->|":OWNS"| A1["(:Account)\naccount_id [UNIQUE]\nsource, country, is_suspicious\npagerank, wcc_id, louvain_community"]
    A1 -->|":HELD_AT"| B["(:Bank)\nbank_id [UNIQUE]\nbank_name"]
    A1 -->|":LOCATED_IN"| C1["(:Country)\nname [UNIQUE]"]
    A1 -->|":TRANSFERRED_TO\ntx_count, total_usd\nlaundering_count, is_laundering"| A2["(:Account)"]
    A1 -->|":SENT"| T["(:Transaction) [Reified]\ntx_id [UNIQUE], timestamp\namount_usd, laundering_type"]
    T -->|":RECEIVED_BY"| A2
    T -->|":PART_OF\nstep_no"| LC["(:LaunderingCase)\ncase_id [UNIQUE]\npattern_type, total_usd"]
    C1 -->|":CORRIDOR_TO\ntx_count, laundering_rate\ntotal_usd"| C2["(:Country)"]
```

### Anti-Pattern Avoidance & Reification
1. **No Transaction Arrays in Properties**: Storing transfer histories inside `:Account` properties prevents traversal indexing and blows up memory.
2. **No Lumped Entity/Account/Bank Nodes**: Separating `:Entity`, `:Account`, and `:Bank` enables beneficial-ownership queries (e.g., `Partnership #2370` owning 152 accounts with 9 suspicious).
3. **Dual Representation (Performance + Auditability)**:
   - **Aggregated Weighted Graph (`[:TRANSFERRED_TO]`)**: Collapses 1,000,000 raw transactions into **658,394** weighted directed edges — ideal for 3–5 hop Cypher cycle queries and in-memory GDS projection (`aml_flow_graph`).
   - **Reified Suspicious Subgraph (`:Transaction` + `:LaunderingCase`)**: Mirrors the Course Ch. 5 `ENVOIE_MAIL → Mail` reification pattern for all **15,050** laundering transactions and **3,209** ground-truth pattern steps, enabling step-by-step forensic playback in Streamlit PyVis and Neo4j Bloom.

---

## 6. Polyglot Request Flow (Account 360° Sequence)

```mermaid
sequenceDiagram
    actor Analyst as AML Analyst (Streamlit)
    participant API as FastAPI (api/main.py)
    participant Mongo as MongoDB 7 (PyMongo)
    participant Neo as Neo4j 5 (Bolt)

    Analyst->>API: GET /account/81121FAB0
    par Document Profile & History
        API->>Mongo: db.accounts.findOne({account_id})
        Mongo-->>API: Embedded Bank, Entity, tx_stats
        API->>Mongo: db.transactions.find($or from/to).sort(ts:-1).limit(30)
        Mongo-->>API: 30 Most Recent Transactions (IXSCAN)
    and Graph Intelligence & Ego Network
        API->>Neo: MATCH (a:Account {account_id}) RETURN pagerank, wcc_id, louvain
        Neo-->>API: GDS Risk Scores (PageRank 16.91, WCC 0, Louvain 16602)
        API->>Neo: MATCH (a)-[r:TRANSFERRED_TO]-(n) RETURN ego subgraph LIMIT 40
        Neo-->>API: Counterparty Nodes & Weighted Edges
    end
    API-->>Analyst: Unified JSON (MongoDB Profile + Neo4j GDS + Ego Graph)
```
