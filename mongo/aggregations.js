// Bess's Pillar — 9 Analytical BI Aggregation Pipelines (Course Ch. 4 + "Un Plus")
// Covers: $match, $project (date/math/string ops), $unwind, $group, $sort, $skip, $limit,
//         $lookup (with fx_rates), $facet (multi-KPI dashboard), and $out (materialized snapshots).

print("=== Pipeline 1: Live $lookup FX Normalization + USD Volume by Payment Format ===");
const p1 = db.transactions.aggregate([
  {
    $lookup: {
      from: "fx_rates",
      localField: "payment_currency",
      foreignField: "currency",
      as: "fx"
    }
  },
  { $unwind: "$fx" },
  {
    $project: {
      payment_format: { $toUpper: "$payment_format" },
      is_laundering: 1,
      live_usd: { $round: [{ $divide: ["$amount_paid", "$fx.rate_per_usd"] }, 2] }
    }
  },
  {
    $group: {
      _id: "$payment_format",
      tx_count: { $sum: 1 },
      laundering_count: { $sum: "$is_laundering" },
      total_usd: { $sum: "$live_usd" },
      avg_usd: { $avg: "$live_usd" }
    }
  },
  {
    $project: {
      _id: 0,
      payment_format: "$_id",
      tx_count: 1,
      laundering_count: 1,
      laundering_rate_pct: { $round: [{ $multiply: [{ $divide: ["$laundering_count", "$tx_count"] }, 100] }, 3] },
      total_usd: { $round: ["$total_usd", 2] },
      avg_usd: { $round: ["$avg_usd", 2] }
    }
  },
  { $sort: { total_usd: -1 } },
  { $out: "bi_payment_format_kpis" }
]);
print("Materialized bi_payment_format_kpis:", db.bi_payment_format_kpis.countDocuments(), "rows");
printjson(db.bi_payment_format_kpis.find().limit(5).toArray());

print("\n=== Pipeline 2: Hourly Transaction Velocity & Laundering Bursts ($project date ops) ===");
db.transactions.aggregate([
  {
    $project: {
      hour_of_day: { $hour: "$timestamp" },
      day_of_week: { $dayOfWeek: "$timestamp" },
      amount_usd: 1,
      is_laundering: 1
    }
  },
  {
    $group: {
      _id: "$hour_of_day",
      tx_count: { $sum: 1 },
      laundering_count: { $sum: "$is_laundering" },
      total_usd: { $sum: "$amount_usd" }
    }
  },
  {
    $project: {
      _id: 0,
      hour: "$_id",
      tx_count: 1,
      laundering_count: 1,
      laundering_rate_pct: { $round: [{ $multiply: [{ $divide: ["$laundering_count", "$tx_count"] }, 100] }, 3] },
      total_usd: { $round: ["$total_usd", 2] }
    }
  },
  { $sort: { hour: 1 } },
  { $out: "bi_hourly_velocity" }
]);
print("Materialized bi_hourly_velocity:", db.bi_hourly_velocity.countDocuments(), "hours");

print("\n=== Pipeline 3: Cross-Border Corridor Risk Ranking (SAML-D) ===");
db.transactions.aggregate([
  { $match: { source: "SAML_D", is_cross_border: true } },
  {
    $project: {
      corridor: { $concat: ["$sender_country", " -> ", "$receiver_country"] },
      sender_country: 1,
      receiver_country: 1,
      amount_usd: 1,
      is_laundering: 1
    }
  },
  {
    $group: {
      _id: "$corridor",
      sender_country: { $first: "$sender_country" },
      receiver_country: { $first: "$receiver_country" },
      tx_count: { $sum: 1 },
      laundering_count: { $sum: "$is_laundering" },
      total_usd: { $sum: "$amount_usd" }
    }
  },
  { $match: { tx_count: { $gte: 20 } } },
  {
    $project: {
      _id: 0,
      corridor: "$_id",
      sender_country: 1,
      receiver_country: 1,
      tx_count: 1,
      laundering_count: 1,
      laundering_rate_pct: { $round: [{ $multiply: [{ $divide: ["$laundering_count", "$tx_count"] }, 100] }, 2] },
      total_usd: { $round: ["$total_usd", 2] }
    }
  },
  { $sort: { laundering_rate_pct: -1, laundering_count: -1 } },
  { $out: "bi_corridor_risk" }
]);
print("Top 5 high-risk cross-border corridors:");
printjson(db.bi_corridor_risk.find().limit(5).toArray());

print("\n=== Pipeline 4: Top High-Risk Banks (IBM AML + $lookup bank name from accounts) ===");
db.transactions.aggregate([
  { $match: { source: "IBM_HI_SMALL" } },
  {
    $group: {
      _id: "$from_bank_id",
      tx_count: { $sum: 1 },
      laundering_count: { $sum: "$is_laundering" },
      total_usd: { $sum: "$amount_usd" },
      laundering_usd: { $sum: { $cond: [{ $eq: ["$is_laundering", 1] }, "$amount_usd", 0] } }
    }
  },
  { $match: { laundering_count: { $gte: 5 } } },
  {
    $project: {
      _id: 0,
      bank_id: "$_id",
      tx_count: 1,
      laundering_count: 1,
      laundering_rate_pct: { $round: [{ $multiply: [{ $divide: ["$laundering_count", "$tx_count"] }, 100] }, 2] },
      total_usd: { $round: ["$total_usd", 2] },
      laundering_usd: { $round: ["$laundering_usd", 2] }
    }
  },
  { $sort: { laundering_count: -1 } },
  { $limit: 25 },
  { $out: "bi_bank_risk" }
]);
print("Materialized bi_bank_risk (top 25):", db.bi_bank_risk.countDocuments());

print("\n=== Pipeline 5: SAML-D Laundering Typology Breakdown ($match + $group + $skip/$limit pagination) ===");
const typologies = db.transactions.aggregate([
  { $match: { source: "SAML_D", is_laundering: 1 } },
  {
    $group: {
      _id: "$laundering_type",
      tx_count: { $sum: 1 },
      total_usd: { $sum: "$amount_usd" },
      avg_usd: { $avg: "$amount_usd" }
    }
  },
  { $sort: { tx_count: -1 } },
  { $skip: 0 },
  { $limit: 10 },
  {
    $project: {
      _id: 0,
      typology: "$_id",
      tx_count: 1,
      total_usd: { $round: ["$total_usd", 2] },
      avg_usd: { $round: ["$avg_usd", 2] }
    }
  }
]).toArray();
printjson(typologies);

print("\n=== Pipeline 6: $unwind Embedded Laundering Case Steps (Pattern Volume & Currency Mix) ===");
const patternStats = db.laundering_cases.aggregate([
  { $unwind: "$steps" },
  {
    $group: {
      _id: "$pattern_type",
      case_count: { $addToSet: "$case_id" },
      step_count: { $sum: 1 },
      total_usd: { $sum: "$steps.amount_usd" },
      currencies: { $addToSet: "$steps.payment_currency" }
    }
  },
  {
    $project: {
      _id: 0,
      pattern_type: "$_id",
      case_count: { $size: "$case_count" },
      step_count: 1,
      total_usd: { $round: ["$total_usd", 2] },
      currency_count: { $size: "$currencies" }
    }
  },
  { $sort: { case_count: -1 } }
]).toArray();
printjson(patternStats);

print("\n=== Pipeline 7: Currency Risk Profile (Multi-Currency Concentration) ===");
const currencyRisk = db.transactions.aggregate([
  {
    $group: {
      _id: "$payment_currency",
      tx_count: { $sum: 1 },
      laundering_count: { $sum: "$is_laundering" },
      total_usd: { $sum: "$amount_usd" }
    }
  },
  {
    $project: {
      _id: 0,
      currency: "$_id",
      tx_count: 1,
      laundering_count: 1,
      laundering_rate_pct: { $round: [{ $multiply: [{ $divide: ["$laundering_count", "$tx_count"] }, 100] }, 3] },
      total_usd: { $round: ["$total_usd", 2] }
    }
  },
  { $sort: { total_usd: -1 } },
  { $limit: 10 }
]).toArray();
printjson(currencyRisk);

print("\n=== Pipeline 8: Executive Multi-KPI Snapshot via $facet + $out (bi_kpi_snapshots) ===");
db.transactions.aggregate([
  {
    $facet: {
      overall: [
        {
          $group: {
            _id: null,
            total_transactions: { $sum: 1 },
            laundering_transactions: { $sum: "$is_laundering" },
            total_volume_usd: { $sum: "$amount_usd" },
            laundering_volume_usd: { $sum: { $cond: [{ $eq: ["$is_laundering", 1] }, "$amount_usd", 0] } },
            cross_border_count: { $sum: { $cond: ["$is_cross_border", 1, 0] } }
          }
        }
      ],
      by_source: [
        {
          $group: {
            _id: "$source",
            tx_count: { $sum: 1 },
            laundering_count: { $sum: "$is_laundering" },
            total_usd: { $sum: "$amount_usd" }
          }
        }
      ],
      top_currencies: [
        { $group: { _id: "$payment_currency", total_usd: { $sum: "$amount_usd" }, tx_count: { $sum: 1 } } },
        { $sort: { total_usd: -1 } },
        { $limit: 8 }
      ]
    }
  },
  {
    $project: {
      snapshot_at: new Date(),
      overall: { $arrayElemAt: ["$overall", 0] },
      by_source: 1,
      top_currencies: 1
    }
  },
  { $out: "bi_kpi_snapshots" }
]);
print("Materialized bi_kpi_snapshots:");
printjson(db.bi_kpi_snapshots.findOne());

print("\n=== Pipeline 9: Time-Series Daily Rollup on transactions_ts (Native Time-Series) ===");
const tsDaily = db.transactions_ts.aggregate([
  { $match: { "meta.source": "IBM_HI_SMALL" } },
  {
    $group: {
      _id: { $dateToString: { format: "%Y-%m-%d", date: "$timestamp" } },
      tx_count: { $sum: 1 },
      laundering_count: { $sum: "$meta.is_laundering" },
      total_usd: { $sum: "$amount_usd" }
    }
  },
  { $sort: { _id: 1 } },
  { $limit: 10 }
]).toArray();
print("First 10 IBM days from native Time-Series collection:");
printjson(tsDaily);
