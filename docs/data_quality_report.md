# Data Quality & ETL Report (Hassine's Pillar)

Generated: `2026-12-29T20:44:19.104175+00:00` | Runtime: `131.9s`

## 1. Source Ingestion & Sampling Summary
| Dataset | Raw Rows | Raw Laundering Rows | Cleaned Slice | Laundering Retained |
|---|---:|---:|---:|---:|
| IBM AML (`HI-Small_Trans.csv`) | 5,078,345 | 5,177 | 500,000 | **5,177 (100%)** |
| SAML-D (`SAML-D.csv`) | 9,504,852 | 9,873 | 500,000 | **9,873 (100%)** |
| **Combined Unified Transactions** | **14,583,197** | **15,050** | **1,000,000** | **15,050 (100%)** |

## 2. Data Quality Fixes Applied
1. **Duplicate `Account` column in IBM AML**: Renamed column 3 → `from_account` and column 5 → `to_account`.
2. **Currency Name → ISO-4217 Normalization**: Mapped 25 heterogeneous currency names across IBM AML (15) and SAML-D (13) to standard ISO codes matching `currency-rates.csv`.
3. **FX Direction & USD Normalization**: Verified `currency-rates.csv` stores units per 1 USD (`EUR = 0.9429`, `JPY = 149.84`), computing `amount_usd = amount_paid / rate_per_usd`.
4. **Bitcoin (`BTC`) Handling**: `BTC` is absent from `currency-rates.csv`. Applied a documented Sept 2022 reference rate (`1 USD = 5e-05 BTC`, i.e., `$20,000/BTC`, flagged `is_assumed_rate: true` in `fx_rates`). Affected IBM rows in slice: `14,371`.
5. **Ground-Truth Pattern Parsing**: Parsed `HI-Small_Patterns.txt` into `370` structured `laundering_cases` documents (`3,209` embedded steps) with 100% account join match against `HI-Small_accounts.csv`.
6. **Account Namespace Isolation**: Prefixed SAML-D numeric accounts with `SAML_` to guarantee zero ID collisions with IBM hexadecimal accounts.

## 3. Target Output Counts (Baseline for Consistency Tests)
- **MongoDB (`data/clean/mongo/`)**:
  - `transactions.jsonl`: `1,000,000` docs (Total USD Volume: `$181,954,723,471.81`)
  - `accounts.jsonl`: `640,703` docs
  - `fx_rates.jsonl`: `163` docs
  - `laundering_cases.jsonl`: `370` docs
- **Neo4j (`data/clean/neo4j/`)**:
  - `:Account`: `640,703`
  - `:Entity`: `148,089`
  - `:Bank`: `14,300`
  - `:Country`: `18`
  - `[:TRANSFERRED_TO]`: `658,394`
  - Reified `:Transaction` (laundering): `15,050`
  - `:LaunderingCase`: `370`
  - `[:CORRIDOR_TO]`: `314`
