// Bess's Pillar — Complete MongoDB CRUD Showcase (Course Ch. 3)
// Covers: insertOne, insertMany, find ($gt, $in, $regex, $and, $or, dot notation),
//         updateOne/Many ($set, $inc, $push, $unset), deleteOne/Many.
// Leaves production collections untouched after cleanup.

print("=== 1. CREATE (insertOne & insertMany) ===");
db.accounts.deleteMany({ account_id: { $regex: /^DEMO_ACC_/ } });

db.accounts.insertOne({
  _id: "DEMO_ACC_001",
  account_id: "DEMO_ACC_001",
  source: "IBM_HI_SMALL",
  bank: { bank_id: "99901", bank_name: "Atlas Offshore Bank #1" },
  entity: { entity_id: "DEMO_ENT_001", entity_name: "Shell Holding #99", entity_type: "Corporation" },
  country: "UAE",
  risk_flags: ["INITIAL_ALERT"],
  tx_stats: { out_count: 5, in_count: 2, laundering_count: 1 }
});

db.accounts.insertMany([
  {
    _id: "DEMO_ACC_002",
    account_id: "DEMO_ACC_002",
    source: "SAML_D",
    bank: { bank_id: "BANK_MOROCCO", bank_name: "Morocco Regional Bank" },
    entity: { entity_id: "DEMO_ENT_002", entity_name: "Atlas Trading #2", entity_type: "Partnership" },
    country: "Morocco",
    risk_flags: [],
    tx_stats: { out_count: 12, in_count: 9, laundering_count: 0 }
  },
  {
    _id: "DEMO_ACC_003",
    account_id: "DEMO_ACC_003",
    source: "IBM_HI_SMALL",
    bank: { bank_id: "99902", bank_name: "Zurich Private Bank #7" },
    entity: { entity_id: "DEMO_ENT_003", entity_name: "Sole Prop #77", entity_type: "Sole Proprietorship" },
    country: "Switzerland",
    risk_flags: ["HIGH_VELOCITY"],
    tx_stats: { out_count: 45, in_count: 3, laundering_count: 4 }
  }
]);
print("Inserted 3 demo accounts.");

print("\n=== 2. READ (find with $gt, $in, $regex, $and, $or, dot notation) ===");
const highRiskTxs = db.transactions.find(
  {
    $and: [
      { is_laundering: 1 },
      { amount_usd: { $gt: 50000 } },
      { payment_currency: { $in: ["USD", "EUR", "GBP"] } }
    ]
  },
  { _id: 0, tx_id: 1, from_account: 1, to_account: 1, amount_usd: 1, payment_currency: 1, payment_format: 1 }
).sort({ amount_usd: -1 }).limit(5).toArray();
print("Top 5 high-value laundering transactions (> $50k in USD/EUR/GBP):");
printjson(highRiskTxs);

const corpAccounts = db.accounts.find(
  {
    $or: [
      { "entity.entity_name": { $regex: /^Corporation #/, $options: "i" } },
      { "bank.bank_name": { $regex: /Atlas Offshore/i } }
    ],
    "tx_stats.laundering_count": { $gt: 0 }
  },
  { _id: 0, account_id: 1, "bank.bank_name": 1, "entity.entity_name": 1, "tx_stats.laundering_count": 1 }
).limit(5).toArray();
print("Suspicious accounts matched via dot notation + $regex + $or:");
printjson(corpAccounts);

print("\n=== 3. UPDATE ($set, $inc, $push, $unset) ===");
db.accounts.updateOne(
  { account_id: "DEMO_ACC_001" },
  {
    $set: { "bank.bank_name": "Atlas Offshore Bank #1 (Flagged)", review_status: "ESCALATED" },
    $inc: { "tx_stats.laundering_count": 2 },
    $push: { risk_flags: "SAR_FILED" }
  }
);
print("After $set + $inc + $push:");
printjson(db.accounts.findOne({ account_id: "DEMO_ACC_001" }));

db.accounts.updateOne(
  { account_id: "DEMO_ACC_001" },
  { $unset: { review_status: "" } }
);
print("After $unset review_status -> field present?:", db.accounts.findOne({ account_id: "DEMO_ACC_001" }).review_status !== undefined);

print("\n=== 4. DELETE (deleteOne & deleteMany cleanup) ===");
const d1 = db.accounts.deleteOne({ account_id: "DEMO_ACC_001" });
const d2 = db.accounts.deleteMany({ account_id: { $in: ["DEMO_ACC_002", "DEMO_ACC_003"] } });
print("Cleaned up demo accounts:", d1.deletedCount + d2.deletedCount);
