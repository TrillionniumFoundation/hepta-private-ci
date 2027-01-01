"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const crypto = require("node:crypto");

const [sourcePath, observationPath] = process.argv.slice(2);
const raw = fs.readFileSync(sourcePath);
const sourceHash = crypto.createHash("sha256").update(raw).digest("hex");
if (raw.length !== 7616 || sourceHash !== "ff099033c8c6828d47bdcd70f5d2e3d3e966c17b361f77b31cda9acee28bdeab") {
  throw new Error("SOURCE_PIN");
}
const start = process.hrtime.bigint();
const cpuStart = process.cpuUsage();
let result;
let entryAttempted = false;
let entryReturned = false;
try {
  entryAttempted = true;
  result = vm.runInNewContext(raw.toString("utf8") + "\nverifyFirstHitZeroCountV1();\n", Object.create(null), {
    filename: "zero_hit_integer_reference_v1.js",
    timeout: 15000,
    contextCodeGeneration: { strings: false, wasm: false }
  });
  entryReturned = true;
} catch (error) {
  result = { schema: "pft.first_hit.owner-execution-exception.v1", status: "not_established",
    error_name: error && typeof error.name === "string" ? error.name : "UnknownError" };
}
const output = JSON.stringify(result) + "\n";
const size = Buffer.byteLength(output, "utf8");
if (size > 16384) throw new Error("REFERENCE_OUTPUT_CAP");
const cpu = process.cpuUsage(cpuStart);
const observation = {
  schema: "pft.first_hit.node-observation.v1",
  node: process.version,
  versions: process.versions,
  exec_argv: process.execArgv,
  source_bytes: raw.length,
  source_sha256: sourceHash,
  entry_attempted: entryAttempted,
  entry_returned: entryReturned,
  entry_invocation_cap: 1,
  reference_status: result.status,
  reference_output_bytes: size,
  reference_output_sha256: crypto.createHash("sha256").update(output).digest("hex"),
  reference_interval_wall_seconds: Number(process.hrtime.bigint() - start) / 1e9,
  reference_interval_cpu_microseconds: cpu,
  process_memory_at_observation: process.memoryUsage(),
  cutoff: "After reference return and output encoding, before observation write and stdout; whole child wait4 is separate.",
  model_calls: 0,
  samples_drawn: 0
};
fs.writeFileSync(observationPath, JSON.stringify(observation, null, 2) + "\n", {flag: "wx", mode: 0o600});
const bytes = Buffer.from(output);
let sent = 0;
while (sent < bytes.length) sent += fs.writeSync(1, bytes, sent, bytes.length - sent);
process.exitCode = entryReturned && result.status === "completed_passed" ? 0 : 1;
