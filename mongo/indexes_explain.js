// Bess's Pillar — Compound Index Optimization & explain("executionStats") Audit ("Un Plus")
// Measures BEFORE (COLLSCAN) vs AFTER (IXSCAN) latency and docs examined across 3 key AML queries.

print("=== Dropping non-_id indexes on transactions for clean BEFORE baseline ===");
db.transactions.dropIndexes();
db.accounts.dropIndexes();

function measureQuery(label, filter, sortSpec) {
  const cursor = sortSpec
    ? db.transactions.find(filter).sort(sortSpec).limit(50)
    : db.transactions.find(filter).limit(50);
  const exp = cursor.explain("executionStats");
  const stats = exp.executionStats;
  const stage = JSON.stringify(exp.queryPlanner.winningPlan).includes("IXSCAN") ? "IXSCAN" : "COLLSCAN";
  return {
    query: label,
    plan: stage,
    ms: stats.executionTimeMillis,
    docsExamined: stats.totalDocsExamined,
    keysExamined: stats.totalKeysExamined,
    nReturned: stats.nReturned
  };
}

const sampleAcc = db.transactions.findOne({ is_laundering: 1 }).from_account;
const sampleBank = db.transactions.findOne({ source: "IBM_HI_SMALL", is_laundering: 1 }).from_bank_id;

const q1Filter = { from_account: sampleAcc, is_laundering: 1 };
const q2Filter = { from_bank_id: sampleBank, is_laundering: 1, amount_usd: { $gt: 1000 } };
const q3Filter = { source: "SAML_D", is_cross_border: true, is_laundering: 1 };

print("\n--- BEFORE INDEXING ---");
const before = [
  measureQuery("Q1: Account laundering lookup", q1Filter, { timestamp: -1 }),
  measureQuery("Q2: Bank + laundering + amount > $1k", q2Filter, { timestamp: -1 }),
  measureQuery("Q3: SAML-D cross-border laundering", q3Filter, { amount_usd: -1 })
];
printjson(before);

print("\n=== Creating Production Compound Indexes ===");
db.transactions.createIndex({ tx_id: 1 }, { unique: true, name: "idx_tx_id_unique" });
db.transactions.createIndex({ from_account: 1, is_laundering: 1, timestamp: -1 }, { name: "idx_from_acc_laund_ts" });
db.transactions.createIndex({ to_account: 1, timestamp: -1 }, { name: "idx_to_acc_ts" });
db.transactions.createIndex({ from_bank_id: 1, is_laundering: 1, timestamp: -1, amount_usd: -1 }, { name: "idx_bank_laund_ts_amt" });
db.transactions.createIndex({ source: 1, is_cross_border: 1, is_laundering: 1, amount_usd: -1 }, { name: "idx_src_cb_laund_amt" });
db.transactions.createIndex({ payment_currency: 1 }, { name: "idx_currency" });

db.accounts.createIndex({ account_id: 1 }, { unique: true, name: "idx_account_id" });
db.accounts.createIndex({ "bank.bank_id": 1 }, { name: "idx_bank_id" });
db.accounts.createIndex({ "entity.entity_id": 1 }, { name: "idx_entity_id" });
db.accounts.createIndex({ "tx_stats.laundering_count": -1 }, { name: "idx_acc_laund_cnt" });

print("\n--- AFTER COMPOUND INDEXING ---");
const after = [
  measureQuery("Q1: Account laundering lookup", q1Filter, { timestamp: -1 }),
  measureQuery("Q2: Bank + laundering + amount > $1k", q2Filter, { timestamp: -1 }),
  measureQuery("Q3: SAML-D cross-border laundering", q3Filter, { amount_usd: -1 })
];
printjson(after);

print("\n=== BEFORE vs AFTER SUMMARY ===");
for (let i = 0; i < before.length; i++) {
  const b = before[i];
  const a = after[i];
  const speedup = a.ms > 0 ? (b.ms / a.ms).toFixed(1) + "x" : ">100x (0ms)";
  print(`${b.query} | BEFORE: ${b.plan} ${b.ms}ms (${b.docsExamined} docs) -> AFTER: ${a.plan} ${a.ms}ms (${a.docsExamined} docs) | Speedup: ${speedup}`);
}
