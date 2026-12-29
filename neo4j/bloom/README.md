# Neo4j Bloom Live Defense Guide (Mouadh's Pillar)

Because Neo4j Bloom is a visual tool bundled with **Neo4j Desktop** (or Aura), it runs outside Docker against our Dockerized Neo4j database (`bolt://localhost:7687`).

## Quick Setup for Live Defense
1. Open **Neo4j Desktop** → **Add Remote Connection** → `bolt://localhost:7687` (`neo4j` / `aml_neo4j_2026`).
2. Launch **Neo4j Bloom** on that connection.
3. Click **Perspective** → **Import** → select `neo4j/bloom/aml_bloom_perspective.json`.
4. Use the 4 saved Search Phrases during the defense:
   - `Show 3-Hop Laundering Cycles`
   - `Inspect Laundering Case CASE_0001`
   - `Top Mule Hub Ego Network <account_id>`
   - `High-Risk Country Corridors`
5. Apply rule-based styling: `Account.is_suspicious = true` → Red + sized by `pagerank`.
