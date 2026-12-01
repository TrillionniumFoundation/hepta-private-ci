"use strict";

// Metadata preflight only. This module never loads data, fits a model, or
// consumes a holdout. Native source owners must still admit every binding.
const SUBJECT = "e6325ee1040e3ada1a5424e502e4b840edb8b941";
const OLD_INPUTS = new Set([
  "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22",
  "a7229c5b6dc2a0fd6c4c872cd3577f3e5b893f44f5f1fe4336e6a9d692997dd3",
  "87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d",
  "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd",
]);
const ARMS = [
  "selector",
  "flat_full",
  "flat_mask_matched",
  "ensemble",
  "direct",
];
const BINDINGS = [
  "dataset_and_license",
  "task_group_manifest",
  "semantic_or_structured_encoder",
  "actual_parent_and_upstream_artifacts",
  "feature_matched_flat_native_controls",
  "capacity_fair_ensemble_recipe",
  "native_task_and_paired_cost_evaluator",
  "primary_metric_thresholds_and_multiplicity",
  "independent_new_final_owner",
  "full_cost_and_failure_retention_runner",
];

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function inspectProtocol(protocol) {
  const invalid = [];
  const missing = [];
  if (!isRecord(protocol)) {
    invalid.push("protocol must be an object");
    protocol = {};
  }
  if (protocol.schema !== "hepta.cell-edge-comparison.preflight.v1") {
    invalid.push("unsupported protocol schema");
  }
  if (protocol.subject?.commit !== SUBJECT) {
    invalid.push("subject differs from the reviewed numerical source");
  }
  const caps = protocol.source_limits;
  if (
    caps?.maximum_feature_width !== 64 ||
    caps?.maximum_rows_per_fit !== 256 ||
    caps?.maximum_action_width !== 16 ||
    protocol.new_protocol_maximum_distinct_training_rows_across_all_stages !==
      256
  ) {
    invalid.push("reviewed feature, row or action budget differs");
  }
  const arms = protocol.comparison_arms;
  if (
    !Array.isArray(arms) ||
    !arms.every((arm) => isRecord(arm) && typeof arm.id === "string")
  ) {
    invalid.push("comparison_arms must be an array of named objects");
  } else if (
    JSON.stringify(arms.map((arm) => arm.id)) !== JSON.stringify(ARMS)
  ) {
    invalid.push("required equivalent and diagnostic arms differ");
  }
  for (const key of BINDINGS) {
    if (protocol.required_bindings?.[key] == null) {
      missing.push("required_bindings." + key);
    }
  }
  for (const key of [
    "lambda_and_price_schedule",
    "lambda_with_n_rule",
    "duplicate_and_cluster_weighting",
    "task_target_mapping_and_units",
  ]) {
    if (protocol.objective?.[key] == null) missing.push("objective." + key);
  }
  for (const key of [
    "unit_of_analysis",
    "parent_and_upstream_training",
    "adaptation_training",
    "candidate_selection",
    "old_task_retention",
    "one_time_final",
  ]) {
    if (protocol.allocation?.[key] == null) missing.push("allocation." + key);
  }
  const data = protocol.required_bindings?.dataset_and_license;
  // Renaming row IDs cannot remove the original source or archive identity.
  if (data != null) {
    if (
      !isRecord(data) ||
      !Array.isArray(data.source_sha256) ||
      data.source_sha256.length === 0
    ) {
      invalid.push("dataset source_sha256 must be a nonempty array");
    } else {
      for (const digest of data.source_sha256) {
        if (typeof digest !== "string" || !/^[0-9a-f]{64}$/.test(digest)) {
          invalid.push(
            "source digest must be 64 lowercase hexadecimal characters",
          );
        } else if (OLD_INPUTS.has(digest)) {
          invalid.push("previous digits input is excluded");
        }
      }
    }
  }
  for (const key of [
    "all_fit_attempts",
    "failed_and_unselected_attempts",
    "upstream_and_parent_training",
    "source_and_executable_custody",
    "cold_and_warm_separate",
    "cpu_wall_peak_rss_separate",
  ]) {
    if (protocol.accounting?.[key] !== true) {
      invalid.push("required cost/custody category differs: " + key);
    }
  }
  return {
    schema: "hepta.cell-edge-comparison.metadata-preflight-result.v1",
    status: invalid.length
      ? "invalid_registration_metadata"
      : missing.length
        ? "blocked_pre_registration"
        : "requires_native_owner_admission",
    subject: SUBJECT,
    invalid,
    missing,
    metadata_only: true,
    training_runs: 0,
    final_reads: 0,
    scientific_execution_permitted: false,
    authority: "DENY_ALL",
  };
}

module.exports = { inspectProtocol };

if (require.main === module) {
  const fs = require("node:fs");
  const path = require("node:path");
  const protocol = JSON.parse(
    fs.readFileSync(path.join(__dirname, "PROTOCOL.json"), "utf8"),
  );
  const result = inspectProtocol(protocol);
  process.stdout.write(JSON.stringify(result, null, 2) + "\n");
  // No metadata-only state is an authorization to run or release final data.
  process.exitCode = result.invalid.length ? 2 : result.missing.length ? 3 : 4;
}
