# Schemas & Data Contract (`schemas_contract.md`)

> **Phase 1 Freeze** — Shared contract signed off across all 4 pillars (Hassine, Bess, Mouadh, Badr).
> All ETL outputs, MongoDB collections, Neo4j graph labels/relationships, FastAPI endpoints, benchmarks, and Streamlit views strictly adhere to this specification.

---

## 1. Source Datasets & Sampling Policy

| Source | Raw File | Raw Rows | Cleaned Working Slice | Laundering Rows Retained |
|---|---|---|---|---|
| **IBM AML (HI-Small)** | `HI-Small_Trans.csv` | 5,078,345 | 500,000 | **100%** (5,177) |
| **IBM AML Accounts** | `HI-Small_accounts.csv` | 518,574 | All linked accounts | 100% of accounts appearing in working slice + patterns |
| **IBM AML Patterns** | `HI-Small_Patterns.txt` | 370 blocks (3,209 rows) | 370 JSON cases | **100%** |
| **SAML-D** | `SAML-D.csv` | 9,504,852 | 500,000 | **100%** (9,873) |
| **FX Rates** | `currency-rates.csv` | 162 ISO currencies | 163 ISO currencies (+BTC) | N/A |

### Currency Normalization Policy
- `currency-rates.csv` reports `Value` = units of currency per **1 USD**. Therefore `amount_usd = amount / rate_per_usd`.
- Currency names from IBM AML and SAML-D are mapped deterministically to ISO-4217 codes (`US Dollar` → `USD`, `UK Pound`/`UK pounds` → `GBP`, `Euro` → `EUR`, `Dirham` → `AED`, `Yuan` → `CNY`, `Rupee` → `INR`, `Yen` → `JPY`, `Ruble` → `RUB`, `Shekel` → `ILS`, `Brazil Real` → `BRL`, `Saudi Riyal` → `SAR`, `Swiss Franc` → `CHF`, `Canadian Dollar` → `CAD`, `Australian Dollar` → `AUD`, `Mexican Peso` → `MXN`, `Turkish lira` → `TRY`, `Moroccan dirham` → `MAD`, `Naira` → `NGN`, `Pakistani rupee` → `PKR`, `Albanian lek` → `ALL`, `Bitcoin` → `BTC`).
- **Bitcoin (`BTC`)**: Absent from `currency-rates.csv`. Documented fixed reference rate for September 2022 (dataset window): `1 USD = 0.00005 BTC` (`1 BTC = $20,000 USD`), tagged `is_assumed_rate: true` in `fx_rates`.

---

## 2. MongoDB Schema Contract (Database: `aml_bi`)

### Modeling Justification (Chapter 2: Embedding vs. Referencing & Sharding)
- **Embed (`1..1` / `1..few`)**:
  - `accounts` embeds `bank: {bank_id, bank_name}` and `entity: {entity_id, entity_name}` because each account belongs to one bank and one owning entity.
  - `laundering_cases` embeds `steps: [...]` (small bounded array, 2–30 transactions per pattern block).
- **Reference (`1..huge`)**:
  - `transactions` is a dedicated collection referencing `from_account`, `to_account`, and `payment_currency` (joined to `fx_rates` via `$lookup`). Embedding transactions inside `accounts` would cause unbounded document growth and breach MongoDB's 16 MB BSON limit.
- **Recommended Sharding Key**: `{ from_bank_id: 1, timestamp: 1 }` (high cardinality, monotonic-write mitigation via bank prefix, aligns with bank-level AML monitoring queries).

### Collections

#### 2.1 `transactions` (1,000,000 documents: 500K IBM + 500K SAML-D)
```json
{
  "tx_id": "IBM_0000001",
  "source": "IBM_HI_SMALL",            // "IBM_HI_SMALL" | "SAML_D"
  "timestamp": "2022-09-01T00:20:00Z", // ISODate in MongoDB
  "from_bank_id": "010",
  "from_account": "8000EBD30",
  "to_bank_id": "010",
  "to_account": "8000EBD30",
  "amount_paid": 3697.34,
  "payment_currency": "USD",           // ISO code -> joins fx_rates.currency
  "amount_received": 3697.34,
  "receiving_currency": "USD",
  "amount_usd": 3697.34,               // Pre-normalized for fast BI + verified via $lookup
  "payment_format": "Reinvestment",
  "sender_country": null,              // Populated for SAML-D (e.g. "UK")
  "receiver_country": null,            // Populated for SAML-D (e.g. "UAE")
  "is_cross_border": false,
  "is_laundering": 0,                  // 0 | 1
  "laundering_type": null              // Populated for SAML-D (e.g. "Smurfing", "Cycle")
}
```

#### 2.2 `transactions_ts` (Native MongoDB Time-Series Collection — "Un Plus")
- `timeField: "timestamp"`, `metaField: "meta"`, `granularity: "minutes"`
- `meta: { source, from_bank_id, payment_currency, payment_format, is_laundering }`
- Measurements: `amount_usd`, `amount_paid`, `from_account`, `to_account`.

#### 2.3 `accounts` (Embedded Bank + Entity Metadata)
```json
{
  "_id": "8000EBD30",
  "account_id": "8000EBD30",
  "source": "IBM_HI_SMALL",
  "bank": {
    "bank_id": "010",
    "bank_name": "National Bank #10"
  },
  "entity": {
    "entity_id": "800D8CCF0",
    "entity_name": "Corporation #41344",
    "entity_type": "Corporation"
  },
  "country": null,
  "risk_flags": [],
  "tx_stats": {
    "out_count": 12,
    "in_count": 8,
    "laundering_count": 0
  }
}
```

#### 2.4 `fx_rates` (163 documents)
```json
{
  "_id": "EUR",
  "currency": "EUR",
  "rate_per_usd": 0.942866,
  "usd_per_unit": 1.060596,
  "is_assumed_rate": false
}
```

#### 2.5 `laundering_cases` (370 documents parsed from `HI-Small_Patterns.txt`)
```json
{
  "_id": "CASE_0001",
  "case_id": "CASE_0001",
  "pattern_type": "CYCLE",
  "pattern_detail": "Max 4 hops",
  "step_count": 4,
  "total_usd": 45210.50,
  "involved_accounts": ["8001...", "8002..."],
  "steps": [
    {
      "step_no": 1,
      "timestamp": "2022-09-01T02:38:00Z",
      "from_bank_id": "001812",
      "from_account": "80279F810",
      "to_bank_id": "0110",
      "to_account": "8000A94C0",
      "amount_paid": 10154.74,
      "payment_currency": "AUD",
      "amount_usd": 6456.09,
      "payment_format": "ACH"
    }
  ]
}
```

#### 2.6 `bi_kpi_snapshots` (Materialized via `$out`)
Generated by `mongo/aggregations.js` storing daily/corridor/payment-format KPI rollups for instant dashboard reads.

---

## 3. Neo4j Graph Schema Contract (Chapter 5: 6-Step Modeling & Reification)

### Node Labels & Properties
| Label | Unique Key | Properties |
|---|---|---|
| `:Entity` | `entity_id` | `entity_name`, `entity_type` |
| `:Bank` | `bank_id` | `bank_name` |
| `:Account` | `account_id` | `source`, `country`, `is_suspicious` (bool), `pagerank` (GDS), `wcc_id` (GDS), `louvain_community` (GDS) |
| `:Country` | `name` | `name` (18 SAML-D jurisdictions) |
| `:Transaction` | `tx_id` | `timestamp`, `amount_usd`, `payment_currency`, `payment_format`, `source`, `is_laundering`, `laundering_type` *(Reified nodes for all laundering transactions & suspicious subgraphs)* |
| `:LaunderingCase` | `case_id` | `pattern_type`, `pattern_detail`, `step_count`, `total_usd` |

### Relationship Types & Properties
| Pattern | Properties | Purpose |
|---|---|---|
| `(:Entity)-[:OWNS]->(:Account)` | — | Beneficial ownership |
| `(:Account)-[:HELD_AT]->(:Bank)` | — | Bank custody |
| `(:Account)-[:LOCATED_IN]->(:Country)` | — | SAML-D jurisdiction |
| `(:Account)-[:TRANSFERRED_TO]->(:Account)` | `tx_count`, `total_usd`, `laundering_count`, `is_laundering`, `source` | Aggregated weighted flow graph for fast multi-hop Cypher & GDS |
| `(:Account)-[:SENT]->(:Transaction)-[:RECEIVED_BY]->(:Account)` | — | Reified suspicious transaction graph (Course Ch. 5 `ENVOIE_MAIL` → `Mail` evolution) |
| `(:Transaction)-[:PART_OF]->(:LaunderingCase)` | `step_no` | Ground-truth pattern case membership |
| `(:Country)-[:CORRIDOR_TO]->(:Country)` | `tx_count`, `laundering_count`, `total_usd`, `laundering_rate` | Cross-border jurisdiction corridor rollup (SAML-D) |
