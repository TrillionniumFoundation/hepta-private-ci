/** Synthetic functional qualification; never reads private receipts. */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { compareBytes } from "./verify_projection.mjs";

const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const original = Buffer.from('{"n":12471617059240518001,"path":"/synthetic/private/test"}\n');
const published = Buffer.from('{"n":12471617059240518000,"path":"/REDACTED_LOCAL_PATH"}\n');
const result = compareBytes(original, published, sha(original));
assert.equal(result.changes.length, 2);
assert.equal(result.changes[0].public_value, "12471617059240518000");
assert.equal(result.exact_public_bytes_after_leaf_replacement, true);
assert.equal(JSON.stringify(result).includes("/synthetic/private/test"), false);
assert.throws(() => compareBytes(original, published, "0".repeat(64)));
const duplicate = Buffer.from('{"x":1,"x":2}');
assert.throws(() => compareBytes(duplicate, duplicate, sha(duplicate)));
for (const prefix of ["\u00a0", "\ufeff"]) {
  const invalid = Buffer.from(prefix + '{"x":1}');
  assert.throws(() => compareBytes(invalid, invalid, sha(invalid)));
}
const sourceNames = ["verify_projection.mjs", "qualify_comparator.mjs"];
const receipt = {
  schema: "hepta.hcsn.q30.projection-comparator-checks.v1",
  recorded_at_utc: new Date().toISOString(),
  passed: true,
  checks: {
    large_integer_difference_detected: true,
    byte_projection_exact: true,
    original_value_omitted: true,
    wrong_identity_rejected: true,
    duplicate_key_rejected: true,
    nonstandard_nbsp_whitespace_rejected: true,
    nonstandard_bom_whitespace_rejected: true
  },
  sources: Object.fromEntries(sourceNames.map(name => [name,
    sha(readFileSync(new URL(name, import.meta.url)))])),
  environment: { node: process.version },
  private_originals_read: 0,
  native_q30_executions: 0,
  scope: "Synthetic comparator functional checks only; historical projections have separate evidence."
};
const destination = new URL("COMPARATOR_CHECKS.json", import.meta.url);
writeFileSync(fileURLToPath(destination), JSON.stringify(receipt, null, 2) + "\n", { flag: "wx" });
process.stdout.write(JSON.stringify({ passed: true, checks: Object.keys(receipt.checks).length }) + "\n");
