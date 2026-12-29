// Bess's Pillar — MongoDB $jsonSchema Validation (Course Ch. 2 + "Un Plus")
// Run via: docker exec -i aml_mongodb mongosh -u aml_admin -p aml_secret_2026 --authenticationDatabase admin aml_bi < mongo/schemas.js

print("=== Applying $jsonSchema validators to aml_bi collections ===");

// 1. transactions validator
db.runCommand({
  collMod: "transactions",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tx_id", "source", "timestamp", "from_account", "to_account", "amount_paid", "payment_currency", "amount_usd", "is_laundering"],
      properties: {
        tx_id: { bsonType: "string", description: "Unique transaction ID" },
        source: { enum: ["IBM_HI_SMALL", "SAML_D"] },
        timestamp: { bsonType: "date" },
        from_account: { bsonType: "string" },
        to_account: { bsonType: "string" },
        amount_paid: { bsonType: ["double", "int", "decimal"], minimum: 0 },
        payment_currency: { bsonType: "string", minLength: 3, maxLength: 3 },
        amount_usd: { bsonType: ["double", "int", "decimal"], minimum: 0 },
        is_laundering: { enum: [0, 1] }
      }
    }
  },
  validationLevel: "moderate",
  validationAction: "error"
});
print("[OK] transactions $jsonSchema applied.");

// 2. accounts validator (demonstrates 1..1 embedding of bank & entity)
db.runCommand({
  collMod: "accounts",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["account_id", "source", "bank", "entity", "tx_stats"],
      properties: {
        account_id: { bsonType: "string" },
        source: { enum: ["IBM_HI_SMALL", "SAML_D"] },
        bank: {
          bsonType: "object",
          required: ["bank_id", "bank_name"],
          properties: {
            bank_id: { bsonType: "string" },
            bank_name: { bsonType: "string" }
          }
        },
        entity: {
          bsonType: "object",
          required: ["entity_id", "entity_name"],
          properties: {
            entity_id: { bsonType: "string" },
            entity_name: { bsonType: "string" }
          }
        },
        risk_flags: { bsonType: "array", items: { bsonType: "string" } }
      }
    }
  },
  validationLevel: "moderate",
  validationAction: "error"
});
print("[OK] accounts $jsonSchema applied.");

// 3. fx_rates validator
db.runCommand({
  collMod: "fx_rates",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["currency", "rate_per_usd", "usd_per_unit"],
      properties: {
        currency: { bsonType: "string", minLength: 3, maxLength: 3 },
        rate_per_usd: { bsonType: ["double", "int"], minimum: 0, exclusiveMinimum: true },
        usd_per_unit: { bsonType: ["double", "int"], minimum: 0, exclusiveMinimum: true }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
print("[OK] fx_rates $jsonSchema applied.");

// 4. laundering_cases validator (1..few embedded steps array)
db.runCommand({
  collMod: "laundering_cases",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["case_id", "pattern_type", "step_count", "steps"],
      properties: {
        case_id: { bsonType: "string" },
        pattern_type: { bsonType: "string" },
        step_count: { bsonType: "int", minimum: 1 },
        steps: { bsonType: "array", minItems: 1 }
      }
    }
  },
  validationLevel: "moderate",
  validationAction: "error"
});
print("[OK] laundering_cases $jsonSchema applied.");

// 5. Negative test: prove schema rejects invalid document
print("\n=== Validation Enforcement Proof (Negative Test) ===");
try {
  db.transactions.insertOne({
    tx_id: "INVALID_TEST",
    source: "UNKNOWN_SRC",
    amount_paid: -500,
    is_laundering: 99
  });
  print("[FAIL] Invalid doc was unexpectedly accepted!");
} catch (e) {
  print("[PASS] Schema rejected invalid transaction as expected:", e.codeName || e.message);
}
