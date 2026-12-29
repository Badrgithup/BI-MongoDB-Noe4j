// Mouadh's Pillar — Neo4j Uniqueness Constraints & Indexes (Course Ch. 5)
CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE;
CREATE CONSTRAINT bank_id_unique IF NOT EXISTS FOR (b:Bank) REQUIRE b.bank_id IS UNIQUE;
CREATE CONSTRAINT account_id_unique IF NOT EXISTS FOR (a:Account) REQUIRE a.account_id IS UNIQUE;
CREATE CONSTRAINT country_name_unique IF NOT EXISTS FOR (c:Country) REQUIRE c.name IS UNIQUE;
CREATE CONSTRAINT tx_id_unique IF NOT EXISTS FOR (t:Transaction) REQUIRE t.tx_id IS UNIQUE;
CREATE CONSTRAINT case_id_unique IF NOT EXISTS FOR (l:LaunderingCase) REQUIRE l.case_id IS UNIQUE;

CREATE INDEX account_suspicious_idx IF NOT EXISTS FOR (a:Account) ON (a.is_suspicious);
CREATE INDEX account_source_idx IF NOT EXISTS FOR (a:Account) ON (a.source);
CREATE INDEX tx_laundering_idx IF NOT EXISTS FOR (t:Transaction) ON (t.is_laundering);
CREATE INDEX case_pattern_idx IF NOT EXISTS FOR (l:LaunderingCase) ON (l.pattern_type);

SHOW CONSTRAINTS;
SHOW INDEXES;
