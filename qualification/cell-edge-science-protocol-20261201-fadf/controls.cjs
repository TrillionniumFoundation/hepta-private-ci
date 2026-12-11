"use strict";

const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { inspectProtocol } = require(process.argv[2] || "./preflight.cjs");
const original = JSON.parse(
  fs.readFileSync(path.join(__dirname, "PROTOCOL.json"), "utf8"),
);
const oldInputs = [
  [
    "raw_1797",
    "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22",
  ],
  [
    "processed_3823",
    "a7229c5b6dc2a0fd6c4c872cd3577f3e5b893f44f5f1fe4336e6a9d692997dd3",
  ],
  [
    "consumed_archive",
    "87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d",
  ],
  [
    "raw_3823",
    "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd",
  ],
];
const cases = [];
function check(name, protocol, status, extra = () => {}) {
  try {
    const result = inspectProtocol(protocol);
    assert.equal(result.status, status);
    assert.equal(result.scientific_execution_permitted, false);
    assert.equal(result.authority, "DENY_ALL");
    assert.equal(result.training_runs, 0);
    assert.equal(result.final_reads, 0);
    extra(result);
    cases.push({ name, status: "passed" });
  } catch (error) {
    cases.push({ name, status: "failed", error: String(error) });
  }
}
function dataset(source_sha256) {
  const protocol = structuredClone(original);
  protocol.required_bindings.dataset_and_license = { source_sha256 };
  return protocol;
}
check(
  "published_protocol_stays_blocked",
  original,
  "blocked_pre_registration",
  (result) => {
    assert.equal(result.missing.length, 20);
    assert.deepEqual(result.invalid, []);
  },
);
for (const [name, digest] of oldInputs) {
  check(
    "exclude_" + name,
    dataset([digest]),
    "invalid_registration_metadata",
    (result) => {
      assert.ok(result.invalid.includes("previous digits input is excluded"));
    },
  );
}
check(
  "digest_string_is_not_an_array",
  dataset(oldInputs[0][1]),
  "invalid_registration_metadata",
);
const wrongArms = structuredClone(original);
wrongArms.comparison_arms = {};
check(
  "non_array_arms_return_invalid",
  wrongArms,
  "invalid_registration_metadata",
);
check(
  "noncanonical_digest_returns_invalid",
  dataset(["A".repeat(64)]),
  "invalid_registration_metadata",
);
check("null_protocol_returns_invalid", null, "invalid_registration_metadata");
const unknown = structuredClone(original);
for (const key of Object.keys(unknown.required_bindings))
  unknown.required_bindings[key] = {};
unknown.required_bindings.dataset_and_license = {
  source_sha256: [
    crypto
      .createHash("sha256")
      .update("authored metadata control; no dataset")
      .digest("hex"),
  ],
};
for (const key of Object.keys(unknown.objective)) {
  if (unknown.objective[key] === null) unknown.objective[key] = {};
}
for (const key of Object.keys(unknown.allocation)) {
  if (unknown.allocation[key] === null) unknown.allocation[key] = {};
}
check(
  "metadata_presence_never_admits_unknown_bindings",
  unknown,
  "requires_native_owner_admission",
);
const failed = cases.filter((row) => row.status === "failed").length;
process.stdout.write(
  JSON.stringify(
    {
      scope:
        "in-memory protocol metadata controls; no dataset/model/final execution",
      cases,
      passed: cases.length - failed,
      failed,
    },
    null,
    2,
  ) + "\n",
);
process.exitCode = failed ? 1 : 0;
