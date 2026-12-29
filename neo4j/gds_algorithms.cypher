// Mouadh's Pillar — Neo4j Graph Data Science (GDS) Pipeline ("Un Plus")
// Projects the (:Account)-[:TRANSFERRED_TO]->(:Account) graph, runs:
//   1. PageRank (identifies central money-mule hubs)
//   2. Weakly Connected Components - WCC (isolates distinct laundering rings)
//   3. Louvain Modularity (discovers dense collusion communities)
// Writes results back onto :Account nodes as persistent analytical risk properties.

// 0. Drop existing projection if re-running
CALL gds.graph.drop('aml_flow_graph', false) YIELD graphName;

// 1. Project Account -> TRANSFERRED_TO -> Account graph with USD weight
CALL gds.graph.project(
  'aml_flow_graph',
  'Account',
  {
    TRANSFERRED_TO: {
      orientation: 'NATURAL',
      properties: {
        total_usd: { defaultValue: 1.0 },
        tx_count: { defaultValue: 1.0 }
      }
    }
  }
)
YIELD graphName, nodeCount, relationshipCount, projectMillis;

// 2. PageRank (weighted by total_usd) -> write `pagerank` property to :Account
CALL gds.pageRank.write('aml_flow_graph', {
  maxIterations: 20,
  dampingFactor: 0.85,
  relationshipWeightProperty: 'total_usd',
  writeProperty: 'pagerank'
})
YIELD nodePropertiesWritten, ranIterations, computeMillis;

// 3. Weakly Connected Components (WCC) -> write `wcc_id` property to :Account
CALL gds.wcc.write('aml_flow_graph', {
  writeProperty: 'wcc_id'
})
YIELD componentCount, nodePropertiesWritten, computeMillis;

// 4. Louvain Community Detection -> write `louvain_community` property to :Account
CALL gds.louvain.write('aml_flow_graph', {
  relationshipWeightProperty: 'total_usd',
  writeProperty: 'louvain_community'
})
YIELD communityCount, modularity, nodePropertiesWritten, computeMillis;

// 5. Create indexes on GDS properties for fast BI dashboard queries
CREATE INDEX account_pagerank_idx IF NOT EXISTS FOR (a:Account) ON (a.pagerank);
CREATE INDEX account_wcc_idx IF NOT EXISTS FOR (a:Account) ON (a.wcc_id);
CREATE INDEX account_louvain_idx IF NOT EXISTS FOR (a:Account) ON (a.louvain_community);

// 6. Top 10 Suspicious Mule Accounts by PageRank
MATCH (a:Account {is_suspicious: true})
OPTIONAL MATCH (e:Entity)-[:OWNS]->(a)-[:HELD_AT]->(b:Bank)
RETURN a.account_id AS account_id,
       a.source AS source,
       e.entity_name AS entity,
       b.bank_name AS bank,
       round(a.pagerank, 4) AS pagerank,
       a.wcc_id AS wcc_ring,
       a.louvain_community AS community,
       a.laundering_count AS laundering_txs
ORDER BY a.pagerank DESC
LIMIT 10;

// 7. Largest Suspicious Louvain Collusion Communities
MATCH (a:Account)
WHERE a.louvain_community IS NOT NULL
WITH a.louvain_community AS community_id,
     count(a) AS members,
     sum(CASE WHEN a.is_suspicious THEN 1 ELSE 0 END) AS suspicious_members,
     sum(a.laundering_count) AS total_laundering_txs
WHERE suspicious_members >= 3
RETURN community_id, members, suspicious_members, total_laundering_txs,
       round(toFloat(suspicious_members) / members * 100, 2) AS suspicious_pct
ORDER BY suspicious_members DESC, total_laundering_txs DESC
LIMIT 10;

// 8. Drop in-memory projection to free RAM after write-back
CALL gds.graph.drop('aml_flow_graph', false) YIELD graphName;
