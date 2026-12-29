// Mouadh's Pillar — 10 Cypher AML Detection & Graph Intelligence Queries (Course Ch. 5)
// Covers: MATCH, OPTIONAL MATCH, WITH, UNWIND, COLLECT, 3-to-5 hop Cycles,
//         Fan-Out, Fan-In, Scatter-Gather, Reified :Transaction Subgraphs, SAML-D Corridors.

// Q1: 3-Hop Laundering Cycles (A -> B -> C -> A)
MATCH p = (a:Account)-[r1:TRANSFERRED_TO]->(b:Account)-[r2:TRANSFERRED_TO]->(c:Account)-[r3:TRANSFERRED_TO]->(a)
WHERE a.account_id < b.account_id AND a.account_id < c.account_id
  AND (r1.is_laundering OR r2.is_laundering OR r3.is_laundering)
RETURN a.account_id AS start_account,
       [n IN nodes(p) | n.account_id] AS cycle_accounts,
       round(r1.total_usd + r2.total_usd + r3.total_usd, 2) AS cycle_usd
ORDER BY cycle_usd DESC
LIMIT 15;

// Q2: 3-to-5 Hop Suspicious Cycles (Variable-Length Pattern)
MATCH p = (a:Account {is_suspicious: true})-[:TRANSFERRED_TO*3..5]->(a)
WHERE ALL(r IN relationships(p) WHERE r.is_laundering = true)
RETURN a.account_id AS origin,
       length(p) AS hops,
       [n IN nodes(p) | n.account_id] AS ring_members,
       round(reduce(s = 0.0, r IN relationships(p) | s + r.total_usd), 2) AS ring_usd
ORDER BY hops DESC, ring_usd DESC
LIMIT 15;

// Q3: Fan-Out Detection (Smurfing / Layering Distributor: 1 -> Many suspicious targets)
MATCH (src:Account)-[r:TRANSFERRED_TO {is_laundering: true}]->(dst:Account)
WITH src, count(DISTINCT dst) AS fan_out_degree, sum(r.total_usd) AS total_out_usd, collect(dst.account_id)[0..5] AS sample_targets
WHERE fan_out_degree >= 4
OPTIONAL MATCH (e:Entity)-[:OWNS]->(src)-[:HELD_AT]->(b:Bank)
RETURN src.account_id AS distributor,
       e.entity_name AS owner,
       b.bank_name AS bank,
       fan_out_degree,
       round(total_out_usd, 2) AS total_out_usd,
       sample_targets
ORDER BY fan_out_degree DESC, total_out_usd DESC
LIMIT 15;

// Q4: Fan-In Detection (Collection / Consolidation Hub: Many -> 1 suspicious collector)
MATCH (src:Account)-[r:TRANSFERRED_TO {is_laundering: true}]->(hub:Account)
WITH hub, count(DISTINCT src) AS fan_in_degree, sum(r.total_usd) AS total_in_usd, collect(src.account_id)[0..5] AS sample_sources
WHERE fan_in_degree >= 4
OPTIONAL MATCH (e:Entity)-[:OWNS]->(hub)-[:HELD_AT]->(b:Bank)
RETURN hub.account_id AS collector_hub,
       e.entity_name AS owner,
       b.bank_name AS bank,
       fan_in_degree,
       round(total_in_usd, 2) AS total_in_usd,
       sample_sources
ORDER BY fan_in_degree DESC, total_in_usd DESC
LIMIT 15;

// Q5: Scatter-Gather Pattern (Source -> Multiple Intermediaries -> Single Collector)
MATCH (src:Account)-[r1:TRANSFERRED_TO {is_laundering: true}]->(mid:Account)-[r2:TRANSFERRED_TO {is_laundering: true}]->(dst:Account)
WHERE src <> dst AND src <> mid AND mid <> dst
WITH src, dst, count(DISTINCT mid) AS intermediary_count,
     collect(DISTINCT mid.account_id)[0..5] AS intermediaries,
     round(sum(r1.total_usd + r2.total_usd), 2) AS total_flow_usd
WHERE intermediary_count >= 2
RETURN src.account_id AS scatter_origin,
       dst.account_id AS gather_destination,
       intermediary_count,
       intermediaries,
       total_flow_usd
ORDER BY intermediary_count DESC, total_flow_usd DESC
LIMIT 15;

// Q6: Cross-Border High-Risk Corridors (SAML-D :Country graph)
MATCH (s:Country)-[c:CORRIDOR_TO]->(r:Country)
WHERE s <> r AND c.tx_count >= 20
RETURN s.name AS sender_country,
       r.name AS receiver_country,
       c.tx_count AS tx_count,
       c.laundering_count AS laundering_count,
       round(c.laundering_rate * 100, 2) AS laundering_rate_pct,
       round(c.total_usd, 2) AS total_usd
ORDER BY laundering_rate_pct DESC, laundering_count DESC
LIMIT 15;

// Q7: Reified :Transaction & :LaunderingCase Ground-Truth Audit (Ch. 5 Reification)
MATCH (c:LaunderingCase)<-[st:PART_OF]-(t:Transaction)
MATCH (src:Account)-[:SENT]->(t)-[:RECEIVED_BY]->(dst:Account)
WITH c, count(t) AS steps, sum(t.amount_usd) AS case_usd,
     collect(DISTINCT src.account_id) + collect(DISTINCT dst.account_id) AS raw_accts
UNWIND raw_accts AS acc
WITH c, steps, case_usd, collect(DISTINCT acc) AS unique_accounts
RETURN c.case_id AS case_id,
       c.pattern_type AS pattern_type,
       steps,
       size(unique_accounts) AS accounts_involved,
       round(case_usd, 2) AS case_usd
ORDER BY case_usd DESC
LIMIT 15;

// Q8: Multi-Account Entities Involved in Laundering (Beneficial Ownership Risk)
MATCH (e:Entity)-[:OWNS]->(a:Account)
WITH e, count(a) AS total_accounts,
     sum(CASE WHEN a.is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts,
     sum(a.laundering_count) AS total_laundering_txs
WHERE suspicious_accounts >= 2
RETURN e.entity_id, e.entity_name, e.entity_type,
       total_accounts, suspicious_accounts, total_laundering_txs
ORDER BY total_laundering_txs DESC
LIMIT 15;

// Q9: Bank-to-Bank Suspicious Flow Exposure
MATCH (b1:Bank)<-[:HELD_AT]-(a1:Account)-[r:TRANSFERRED_TO {is_laundering: true}]->(a2:Account)-[:HELD_AT]->(b2:Bank)
WHERE b1 <> b2
RETURN b1.bank_name AS from_bank,
       b2.bank_name AS to_bank,
       count(r) AS suspicious_links,
       round(sum(r.total_usd), 2) AS total_usd
ORDER BY suspicious_links DESC, total_usd DESC
LIMIT 15;

// Q10: Cypher CRUD Demonstration (Create, Read, Update, Delete temporary alert node)
MERGE (a:Account {account_id: 'CYPHER_DEMO_ACC'})
SET a.source = 'DEMO', a.is_suspicious = true, a.laundering_count = 1
WITH a
MATCH (x:Account {account_id: 'CYPHER_DEMO_ACC'})
DETACH DELETE x;
