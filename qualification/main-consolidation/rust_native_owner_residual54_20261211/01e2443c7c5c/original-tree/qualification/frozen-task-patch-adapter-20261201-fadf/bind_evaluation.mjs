import { DENY, digest, inspectRows, sha, testList } from "./task_schema.mjs";

export const EVALUATOR = Object.freeze({
  repository: "SWE-Gym/SWE-Bench-Fork",
  commit: "242429c188fcfd06aad13fce9a54d450470bf0ac",
  runner_sha256:
    "1a30bb6fccc61f90bfd4db0b1a4a499fcba4030d1fafa5a8dd5a4c71463ddda1",
  test_spec_sha256:
    "94207893a3dc148fc8d010d642bca3e94a6881be4f271265dd0c36fb562da749",
});
const isObject = (v) =>
  v !== null &&
  typeof v === "object" &&
  !Array.isArray(v) &&
  !Buffer.isBuffer(v);
const identifier = (v) =>
  typeof v === "string" && v.length > 0 && v !== "UNKNOWN";
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const scriptList = (v) =>
  Array.isArray(v) &&
  v.length > 0 &&
  v.every((x) => typeof x === "string" && x.length > 0);
const shaDescriptor = (v) =>
  typeof v === "string" && /^sha256:[0-9a-f]{64}$/.test(v);
const layerMediaTypes = new Set([
  "application/vnd.oci.image.layer.v1.tar",
  "application/vnd.oci.image.layer.v1.tar+gzip",
  "application/vnd.oci.image.layer.v1.tar+zstd",
]);
const specFields = [
  "instance_id",
  "repo",
  "version",
  "repo_script_list",
  "eval_script_list",
  "env_script_list",
  "arch",
  "FAIL_TO_PASS",
  "PASS_TO_PASS",
];

// This validates supplied bytes and their relationships. It never authenticates
// a producer/owner, runs an evaluator, or turns complete metadata into authority.
export function bindEvaluation(sourceBytes, rows, request) {
  const errors = [];
  const need = (ok, code) => {
    if (!ok) errors.push(code);
    return ok;
  };
  const finish = (binding = null) => ({
    ...DENY,
    scope: "binding-schema-only",
    metadata_schema_valid: errors.length === 0,
    status: errors.length
      ? "REFUSED_INVALID_BINDING"
      : "BOUND_METADATA_REQUIRES_NATIVE_OWNER",
    errors,
    binding,
    native_executions: 0,
    task_executions: 0,
    model_executions: 0,
    producer_authenticated: false,
    meter_owner_authenticated: false,
    physical_evaluation_verified: false,
    physical_costs_verified: false,
    unknown: [
      "row decoding provenance",
      "producer output provenance",
      "official TestSpec generation",
      "image availability and executed image",
      "independent meter owner and physical receipt",
    ],
  });
  if (
    !need(Buffer.isBuffer(sourceBytes), "SOURCE_BYTES_REQUIRED") ||
    !need(Array.isArray(rows) && rows.every(isObject), "TASK_ROWS_REQUIRED") ||
    !need(isObject(request), "REQUEST_OBJECT_REQUIRED")
  )
    return finish();
  const sourceSha = sha(sourceBytes);
  const inventory = inspectRows(rows, sourceSha);
  const matches = inventory.records.filter(
    (row) => row.instance_id === request.instance_id,
  );
  if (!need(matches.length === 1, "INSTANCE_ID_NOT_UNIQUE")) return finish();
  const record = matches[0];
  const task = rows[record.physical_row];
  if (!need(record.errors.length === 0, "TASK_SCHEMA_REFUSED")) return finish();
  need(request.source_sha256 === sourceSha, "SOURCE_SHA256_MISMATCH");
  need(request.physical_row === record.physical_row, "PHYSICAL_ROW_MISMATCH");
  need(
    request.task_row_sha256 === record.task_row_sha256,
    "TASK_ROW_SHA256_MISMATCH",
  );
  need(
    identifier(request.operation_id) && identifier(request.arm_id),
    "OPERATION_AND_ARM_REQUIRED",
  );
  need(
    task.instance_id === task.instance_id.toLowerCase() &&
      task.repo === task.repo.toLowerCase(),
    "IMPLICIT_TASK_NORMALIZATION_REFUSED",
  );

  const producer = isObject(request.producer) ? request.producer : {};
  need(
    producer.kind === "producer_patch_bytes" &&
      !Object.hasOwn(producer, "messages"),
    "PRODUCER_PATCH_REQUIRED",
  );
  need(
    identifier(producer.owner_id) && identifier(producer.receipt_id),
    "PRODUCER_IDENTITY_REQUIRED",
  );
  need(
    producer.operation_id === request.operation_id,
    "PRODUCER_OPERATION_MISMATCH",
  );
  const patch = Buffer.isBuffer(producer.patch_bytes)
    ? producer.patch_bytes
    : null;
  need(patch !== null && patch.length > 0, "PATCH_BYTES_REQUIRED");
  let patchText = "";
  try {
    if (patch)
      patchText = new TextDecoder("utf-8", { fatal: true }).decode(patch);
  } catch {
    need(false, "PATCH_UTF8_REQUIRED");
  }
  need(
    patchText.startsWith("diff --git ") && /^@@ /m.test(patchText),
    "UNIFIED_PATCH_HEADER_REQUIRED",
  );
  const patchSha = patch ? sha(patch) : null;
  need(
    producer.patch_sha256 === patchSha && patchSha !== null,
    "PATCH_SHA256_MISMATCH",
  );

  const evaluator = isObject(request.evaluator) ? request.evaluator : {};
  for (const [key, value] of Object.entries(EVALUATOR))
    need(evaluator[key] === value, `EVALUATOR_PIN_MISMATCH:${key}`);
  const spec = isObject(request.test_spec) ? request.test_spec : {};
  need(
    same(Object.keys(spec).sort(), [...specFields].sort()),
    "TEST_SPEC_FIELDS",
  );
  for (const key of ["instance_id", "repo", "version"])
    need(spec[key] === task[key], `TEST_SPEC_TASK_MISMATCH:${key}`);
  for (const key of ["FAIL_TO_PASS", "PASS_TO_PASS"]) {
    need(
      same(spec[key], testList(task[key]).values),
      `TEST_SPEC_TEST_ORDER_MISMATCH:${key}`,
    );
  }
  for (const key of [
    "repo_script_list",
    "env_script_list",
    "eval_script_list",
  ]) {
    need(scriptList(spec[key]), `TEST_SPEC_SCRIPT_LIST:${key}`);
  }
  const platform = new Map([
    ["x86_64", "linux/amd64"],
    ["arm64", "linux/arm64/v8"],
  ]).get(spec.arch);
  need(platform !== undefined, "TEST_SPEC_ARCH");
  const script = Buffer.isBuffer(request.eval_script_bytes)
    ? request.eval_script_bytes
    : null;
  const expectedScript = scriptList(spec.eval_script_list)
    ? Buffer.from(
        ["#!/bin/bash", "set -xo pipefail", ...spec.eval_script_list].join(
          "\n",
        ) + "\n",
      )
    : null;
  need(
    script !== null && expectedScript !== null && script.equals(expectedScript),
    "EVAL_SCRIPT_BYTES_MISMATCH",
  );
  const specSha = digest(
    "hepta.test-spec.v1",
    specFields.map((key) => [key, spec[key]]),
  );
  need(request.test_spec_sha256 === specSha, "TEST_SPEC_SHA256_MISMATCH");
  need(
    request.test_patch_sha256 === record.test_patch_sha256,
    "TASK_TEST_PATCH_MISMATCH",
  );
  need(request.base_commit === task.base_commit, "BASE_COMMIT_MISMATCH");

  const image = isObject(request.image) ? request.image : {};
  const readJsonBytes = (bytes, code) => {
    if (!Buffer.isBuffer(bytes)) {
      need(false, code);
      return {};
    }
    try {
      const value = JSON.parse(
        new TextDecoder("utf-8", { fatal: true }).decode(bytes),
      );
      if (need(isObject(value), code)) return value;
    } catch {
      need(false, code);
    }
    return {};
  };
  const manifest = readJsonBytes(
    image.manifest_bytes,
    "OCI_MANIFEST_BYTES_REQUIRED",
  );
  const config = readJsonBytes(image.config_bytes, "OCI_CONFIG_BYTES_REQUIRED");
  const imageSha = Buffer.isBuffer(image.manifest_bytes)
    ? sha(image.manifest_bytes)
    : null;
  need(
    typeof image.reference === "string" &&
      /^[^\s@]+@sha256:[0-9a-f]{64}$/.test(image.reference) &&
      image.reference.endsWith(`@sha256:${imageSha}`),
    "IMMUTABLE_OCI_REFERENCE_REQUIRED",
  );
  need(
    manifest.schemaVersion === 2 &&
      manifest.mediaType === "application/vnd.oci.image.manifest.v1+json" &&
      Array.isArray(manifest.layers),
    "DIRECT_OCI_MANIFEST_REQUIRED",
  );
  need(
    Array.isArray(manifest.layers) &&
      manifest.layers.every(
        (layer) =>
          isObject(layer) &&
          layerMediaTypes.has(layer.mediaType) &&
          shaDescriptor(layer.digest) &&
          Number.isSafeInteger(layer.size) &&
          layer.size >= 0,
      ),
    "OCI_LAYER_DESCRIPTOR",
  );
  need(
    isObject(config.rootfs) &&
      config.rootfs.type === "layers" &&
      Array.isArray(config.rootfs.diff_ids) &&
      config.rootfs.diff_ids.every(shaDescriptor) &&
      Array.isArray(manifest.layers) &&
      config.rootfs.diff_ids.length === manifest.layers.length,
    "OCI_ROOTFS_LAYER_MISMATCH",
  );
  need(
    isObject(manifest.config) &&
      Buffer.isBuffer(image.config_bytes) &&
      manifest.config.mediaType ===
        "application/vnd.oci.image.config.v1+json" &&
      manifest.config.digest === `sha256:${sha(image.config_bytes)}` &&
      manifest.config.size === image.config_bytes.length,
    "OCI_CONFIG_BINDING_MISMATCH",
  );
  need(
    image.platform === platform &&
      config.os === "linux" &&
      config.architecture === { x86_64: "amd64", arm64: "arm64" }[spec.arch] &&
      (spec.arch !== "arm64" || config.variant === "v8"),
    "OCI_PLATFORM_MISMATCH",
  );

  const meter = isObject(request.meter) ? request.meter : {};
  need(
    identifier(meter.owner_id) && meter.owner_id !== producer.owner_id,
    "INDEPENDENT_METER_OWNER_REQUIRED",
  );
  const receipt = readJsonBytes(
    meter.receipt_bytes,
    "METER_RECEIPT_BYTES_REQUIRED",
  );
  const subject = {
    operation_id: request.operation_id,
    arm_id: request.arm_id,
    instance_id: task.instance_id,
    source_sha256: sourceSha,
    task_row_sha256: record.task_row_sha256,
    patch_sha256: patchSha,
    image_manifest_sha256: imageSha,
    physical_row: record.physical_row,
    base_commit: task.base_commit,
    test_patch_sha256: record.test_patch_sha256,
    test_spec_sha256: specSha,
    eval_script_sha256: script ? sha(script) : null,
    evaluator_commit: EVALUATOR.commit,
    image_platform: image.platform,
  };
  for (const [key, value] of Object.entries(subject))
    need(receipt[key] === value, `METER_SUBJECT_MISMATCH:${key}`);
  need(
    receipt.owner_id === meter.owner_id && identifier(receipt.owner_id),
    "METER_OWNER_MISMATCH",
  );
  need(
    ["container", "remote"].includes(receipt.measurement_scope),
    "METER_SCOPE_REQUIRED",
  );
  need(
    [receipt.cpu_nanoseconds, receipt.wall_nanoseconds].every(
      (n) => typeof n === "string" && /^(0|[1-9][0-9]*)$/.test(n),
    ),
    "INTEGER_METER_UNITS_REQUIRED",
  );
  const binding = {
    ...subject,
    physical_row: record.physical_row,
    base_commit: task.base_commit,
    test_patch_sha256: record.test_patch_sha256,
    test_spec_sha256: specSha,
    eval_script_sha256: script ? sha(script) : null,
    evaluator: EVALUATOR,
    image_platform: image.platform,
    producer_owner: producer.owner_id,
    producer_receipt_id: producer.receipt_id,
    meter_owner: meter.owner_id,
    meter_receipt_sha256: Buffer.isBuffer(meter.receipt_bytes)
      ? sha(meter.receipt_bytes)
      : null,
  };
  binding.binding_sha256 = digest("hepta.evaluation-binding.v1", binding);
  if (request.prior_report !== undefined) {
    const prior = isObject(request.prior_report) ? request.prior_report : {};
    need(
      prior.binding_sha256 === binding.binding_sha256,
      "PRIOR_REPORT_BINDING_MISMATCH",
    );
    need(
      Buffer.isBuffer(prior.report_bytes) &&
        prior.report_sha256 === sha(prior.report_bytes),
      "PRIOR_REPORT_BYTES_REQUIRED",
    );
  }
  return finish(binding);
}
