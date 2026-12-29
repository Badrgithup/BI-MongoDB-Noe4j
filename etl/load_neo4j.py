"""
Hassine's Pillar — Neo4j LOAD CSV Batched Loader
Creates uniqueness constraints & indexes, wipes previous graph, and loads all
Nodes and Relationships from /var/lib/neo4j/import (mounted from data/clean/neo4j/).
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASS = os.getenv("NEO4J_PASS", "aml_neo4j_2026")


CONSTRAINTS = [
    "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE",
    "CREATE CONSTRAINT bank_id_unique IF NOT EXISTS FOR (b:Bank) REQUIRE b.bank_id IS UNIQUE",
    "CREATE CONSTRAINT account_id_unique IF NOT EXISTS FOR (a:Account) REQUIRE a.account_id IS UNIQUE",
    "CREATE CONSTRAINT country_name_unique IF NOT EXISTS FOR (c:Country) REQUIRE c.name IS UNIQUE",
    "CREATE CONSTRAINT tx_id_unique IF NOT EXISTS FOR (t:Transaction) REQUIRE t.tx_id IS UNIQUE",
    "CREATE CONSTRAINT case_id_unique IF NOT EXISTS FOR (l:LaunderingCase) REQUIRE l.case_id IS UNIQUE",
    "CREATE INDEX account_suspicious_idx IF NOT EXISTS FOR (a:Account) ON (a.is_suspicious)",
    "CREATE INDEX account_source_idx IF NOT EXISTS FOR (a:Account) ON (a.source)",
    "CREATE INDEX tx_laundering_idx IF NOT EXISTS FOR (t:Transaction) ON (t.is_laundering)",
    "CREATE INDEX case_pattern_idx IF NOT EXISTS FOR (l:LaunderingCase) ON (l.pattern_type)",
]

LOAD_STEPS = [
    ("Clearing existing graph", """
        CALL {
            MATCH (n)
            DETACH DELETE n
        } IN TRANSACTIONS OF 20000 ROWS
    """),
    ("Loading :Country nodes", """
        LOAD CSV WITH HEADERS FROM 'file:///countries.csv' AS row
        CREATE (:Country {name: row.name})
    """),
    ("Loading :Bank nodes", """
        LOAD CSV WITH HEADERS FROM 'file:///banks.csv' AS row
        CALL {
            WITH row
            CREATE (:Bank {bank_id: row.bank_id, bank_name: row.bank_name})
        } IN TRANSACTIONS OF 10000 ROWS
    """),
    ("Loading :Entity nodes", """
        LOAD CSV WITH HEADERS FROM 'file:///entities.csv' AS row
        CALL {
            WITH row
            CREATE (:Entity {
                entity_id: row.entity_id,
                entity_name: row.entity_name,
                entity_type: row.entity_type
            })
        } IN TRANSACTIONS OF 10000 ROWS
    """),
    ("Loading :Account nodes", """
        LOAD CSV WITH HEADERS FROM 'file:///accounts.csv' AS row
        CALL {
            WITH row
            CREATE (:Account {
                account_id: row.account_id,
                source: row.source,
                country: CASE WHEN row.country = '' THEN null ELSE row.country END,
                is_suspicious: row.is_suspicious = 'true',
                laundering_count: toInteger(row.laundering_count)
            })
        } IN TRANSACTIONS OF 20000 ROWS
    """),
    ("Loading :LaunderingCase nodes", """
        LOAD CSV WITH HEADERS FROM 'file:///cases.csv' AS row
        CREATE (:LaunderingCase {
            case_id: row.case_id,
            pattern_type: row.pattern_type,
            pattern_detail: row.pattern_detail,
            step_count: toInteger(row.step_count),
            total_usd: toFloat(row.total_usd)
        })
    """),
    ("Linking (:Entity)-[:OWNS]->(:Account)", """
        LOAD CSV WITH HEADERS FROM 'file:///rel_owns.csv' AS row
        CALL {
            WITH row
            MATCH (e:Entity {entity_id: row.entity_id})
            MATCH (a:Account {account_id: row.account_id})
            CREATE (e)-[:OWNS]->(a)
        } IN TRANSACTIONS OF 20000 ROWS
    """),
    ("Linking (:Account)-[:HELD_AT]->(:Bank)", """
        LOAD CSV WITH HEADERS FROM 'file:///rel_held_at.csv' AS row
        CALL {
            WITH row
            MATCH (a:Account {account_id: row.account_id})
            MATCH (b:Bank {bank_id: row.bank_id})
            CREATE (a)-[:HELD_AT]->(b)
        } IN TRANSACTIONS OF 20000 ROWS
    """),
    ("Linking (:Account)-[:LOCATED_IN]->(:Country)", """
        LOAD CSV WITH HEADERS FROM 'file:///rel_located_in.csv' AS row
        CALL {
            WITH row
            MATCH (a:Account {account_id: row.account_id})
            MATCH (c:Country {name: row.country})
            CREATE (a)-[:LOCATED_IN]->(c)
        } IN TRANSACTIONS OF 20000 ROWS
    """),
    ("Creating weighted (:Account)-[:TRANSFERRED_TO]->(:Account) edges", """
        LOAD CSV WITH HEADERS FROM 'file:///rel_transferred_to.csv' AS row
        CALL {
            WITH row
            MATCH (a:Account {account_id: row.from_account})
            MATCH (b:Account {account_id: row.to_account})
            CREATE (a)-[:TRANSFERRED_TO {
                tx_count: toInteger(row.tx_count),
                total_usd: toFloat(row.total_usd),
                laundering_count: toInteger(row.laundering_count),
                is_laundering: row.is_laundering = 'true',
                source: row.source
            }]->(b)
        } IN TRANSACTIONS OF 20000 ROWS
    """),
    ("Creating reified :Transaction nodes (suspicious subgraph)", """
        LOAD CSV WITH HEADERS FROM 'file:///suspicious_txs.csv' AS row
        CALL {
            WITH row
            MATCH (a:Account {account_id: row.from_account})
            MATCH (b:Account {account_id: row.to_account})
            CREATE (t:Transaction {
                tx_id: row.tx_id,
                source: row.source,
                timestamp: datetime(row.timestamp),
                amount_usd: toFloat(row.amount_usd),
                payment_currency: row.payment_currency,
                payment_format: row.payment_format,
                is_laundering: toInteger(row.is_laundering),
                laundering_type: row.laundering_type
            })
            CREATE (a)-[:SENT]->(t)-[:RECEIVED_BY]->(b)
        } IN TRANSACTIONS OF 5000 ROWS
    """),
    ("Linking :LaunderingCase ground-truth steps", """
        LOAD CSV WITH HEADERS FROM 'file:///rel_case_steps.csv' AS row
        CALL {
            WITH row
            MATCH (c:LaunderingCase {case_id: row.case_id})
            MATCH (a:Account {account_id: row.from_account})
            MATCH (b:Account {account_id: row.to_account})
            MERGE (t:Transaction {tx_id: row.tx_id})
            ON CREATE SET
                t.source = 'IBM_PATTERN',
                t.timestamp = datetime(row.timestamp),
                t.amount_usd = toFloat(row.amount_usd),
                t.payment_currency = row.payment_currency,
                t.payment_format = row.payment_format,
                t.is_laundering = 1,
                t.laundering_type = c.pattern_type
            MERGE (a)-[:SENT]->(t)
            MERGE (t)-[:RECEIVED_BY]->(b)
            MERGE (t)-[:PART_OF {step_no: toInteger(row.step_no)}]->(c)
        } IN TRANSACTIONS OF 2000 ROWS
    """),
    ("Creating (:Country)-[:CORRIDOR_TO]->(:Country) edges", """
        LOAD CSV WITH HEADERS FROM 'file:///rel_corridors.csv' AS row
        MATCH (s:Country {name: row.sender_country})
        MATCH (r:Country {name: row.receiver_country})
        CREATE (s)-[:CORRIDOR_TO {
            tx_count: toInteger(row.tx_count),
            laundering_count: toInteger(row.laundering_count),
            total_usd: toFloat(row.total_usd),
            laundering_rate: toFloat(row.laundering_rate)
        }]->(r)
    """),
]


def main() -> None:
    t0 = time.time()
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))

    with driver.session() as session:
        print("[0] Ensuring constraints and indexes...")
        for stmt in CONSTRAINTS:
            session.run(stmt).consume()

        for idx, (label, cypher) in enumerate(LOAD_STEPS, start=1):
            step_t0 = time.time()
            print(f"[{idx}/{len(LOAD_STEPS)}] {label}...")
            # CALL { ... } IN TRANSACTIONS requires implicit (auto-commit) transactions
            session.run(cypher).consume()
            print(f"      Done in {time.time() - step_t0:.1f}s")

        # Summary counts
        res = session.run("""
            MATCH (n)
            RETURN labels(n)[0] AS label, count(n) AS cnt
            ORDER BY cnt DESC
        """)
        print("\nNeo4j Node Counts:")
        for r in res:
            print(f"  :{r['label']}: {r['cnt']:,}")

    driver.close()
    print(f"\nNeo4j load complete in {time.time() - t0:.1f}s.")


if __name__ == "__main__":
    main()
