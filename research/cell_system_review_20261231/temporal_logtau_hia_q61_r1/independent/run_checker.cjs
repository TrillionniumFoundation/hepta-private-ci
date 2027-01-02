"use strict";
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const vm = require("node:vm");
const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, "MANIFEST.json"), "utf8"));
for (const artifact of manifest.artifacts) {
  const bytes = fs.readFileSync(path.join(__dirname, artifact.name));
  const hash = crypto.createHash("sha256").update(bytes).digest("hex");
  if (bytes.length !== artifact.bytes || hash !== artifact.sha256) {
    throw new Error("Frozen artifact mismatch: " + artifact.name);
  }
}
const source = fs.readFileSync(path.join(__dirname, "check_log_tau_v3_v4.js"), "utf8");
const result = vm.runInNewContext(source + "\ncheckTemporalLogTauV3V4();", {}, {
  filename: "check_log_tau_v3_v4.js",
  timeout: 60000
});
result.execution = "Node.js BigInt exact integer and reduced rational arithmetic; replay of the frozen finite checker";
result.reference_result_sha256 = "aac115c2b2da5750ad55fa0e6b8fa3a11011352834c69f1dba98a6b481e3ee75";
result.replay_is_new_independent_sample = false;
process.stdout.write(JSON.stringify(result, null, 2) + "\n");
