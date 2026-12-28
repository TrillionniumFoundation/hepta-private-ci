function reduceMatched161Review(raw, sha256Text) {
  const expected = "8b4d3b34d9e3ccce955288b8048c588667283069776480e80cc9618e941b6a6c";
  if (raw.length !== 268058 || [...raw].some(c => c.charCodeAt(0) > 127) || sha256Text(raw) !== expected)
    throw new Error("Complete ASCII audit REVIEW identity mismatch");
  const original = JSON.parse(raw);
  if (original.status !== "PASS_INDEPENDENT_SAVED_EVIDENCE_AUDIT")
    throw new Error("Audit is not PASS");
  const { per_world_BP4_vs_A3, ...aggregateFields } = original;
  if (!Array.isArray(per_world_BP4_vs_A3) || per_world_BP4_vs_A3.length !== 161)
    throw new Error("Unexpected per-world result row count");
  return JSON.stringify({ ...aggregateFields, aggregate_reduction: {
    kind: "Aggregate view: omit only 161 per-world result rows; original REVIEW.json is published separately",
    original_REVIEW_bytes: 268058,
    original_REVIEW_sha256: expected,
    original_OUTPUT_MANIFEST_sha256: "abcbe76407d5eaaadf8b3265b64b14b91050d6d438049c096009c02128e71f06",
    original_READ_LEDGER_bytes: 781282,
    original_READ_LEDGER_sha256: "4b8102052fcca5057438a0b3dad203b5475a63dbb8b93cdc5ef6e8b40f6d009b",
    new_Actor: 0, new_training: 0, new_policy_value_DP: 0, new_solver: 0, new_worlds: 0,
    execution: "Pure JavaScript functions tool after whole-review and every-chunk SHA256 checks"
  }}, null, 2) + "\n";
}
