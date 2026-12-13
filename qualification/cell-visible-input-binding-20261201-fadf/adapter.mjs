import { bindEvaluation } from "../frozen-task-patch-adapter-20261201-fadf/bind_evaluation.mjs";
import {
  DENY,
  digest,
  inspectRows,
  sha,
} from "../frozen-task-patch-adapter-20261201-fadf/task_schema.mjs";

export const LIMITS = Object.freeze({
  source: 43_644_473,
  rows: 2_438,
  problem: 65_536,
  recipe: 16_384,
  report: 4_194_304,
  metadata: 67_108_864,
});
const profile = "hepta.visible-problem-statement.utf8.v1";
const locatorKeys = [
  "source_sha256",
  "physical_row",
  "instance_id",
  "task_row_sha256",
  "base_commit",
];
const pairKeys = [
  "slot",
  "recipe_bytes",
  "recipe_sha256",
  "evaluation_request",
  "outcome",
];
const outcomeKeys = [
  "declared_task_result",
  "visible_input_sha256",
  "recipe_sha256",
  "evaluation_binding_sha256",
  "report_bytes",
  "report_sha256",
];
const object = (v) =>
  v !== null &&
  typeof v === "object" &&
  !Array.isArray(v) &&
  !Buffer.isBuffer(v);
const keys = (v, expected) =>
  object(v) &&
  JSON.stringify(Object.keys(v).sort()) ===
    JSON.stringify([...expected].sort());

// Bound supplied in-memory JSON-like data before inherited parsing/hashing.
// This is not a decoder, an ownership capability, or protection from JS proxies.
function bounded(value) {
  let nodes = 0,
    bytes = 0;
  const active = new Set();
  function visit(v, depth) {
    if (++nodes > 100_000 || depth > 16) return false;
    if (v === null || typeof v === "boolean") return true;
    if (typeof v === "number") return Number.isSafeInteger(v);
    if (typeof v === "string" || Buffer.isBuffer(v)) {
      if (v.length > LIMITS.report) return false;
      if (typeof v === "string" && !v.isWellFormed()) return false;
      const size =
        typeof v === "string" ? Buffer.byteLength(v, "utf8") : v.length;
      if (size > LIMITS.report) return false;
      bytes += size;
      return bytes <= LIMITS.metadata;
    }
    if (!object(v) && !Array.isArray(v)) return false;
    if (active.has(v) || (Array.isArray(v) && v.length > 8_192)) return false;
    if (
      Object.getPrototypeOf(v) !==
      (Array.isArray(v) ? Array.prototype : Object.prototype)
    )
      return false;
    const properties = Reflect.ownKeys(v);
    if (
      properties.length > 8_193 ||
      (Array.isArray(v) &&
        (properties.length !== v.length + 1 ||
          !Array.from({ length: v.length }, (_, i) =>
            Object.hasOwn(v, i),
          ).every(Boolean)))
    )
      return false;
    active.add(v);
    for (const key of properties) {
      if (Array.isArray(v) && key === "length") continue;
      if (typeof key !== "string") return false;
      const item = Object.getOwnPropertyDescriptor(v, key);
      if (
        key.length > 128 ||
        !item?.enumerable ||
        !Object.hasOwn(item, "value") ||
        !visit(item.value, depth + 1)
      )
        return false;
    }
    active.delete(v);
    return true;
  }
  return visit(value, 0);
}
const result = (errors, extra = {}) => ({
  ...DENY,
  scope: "visible-input-and-outcome-declaration-schema-only",
  metadata_schema_valid: errors.length === 0,
  errors,
  producer_authenticated: false,
  label_truth_verified: false,
  physical_costs_verified: false,
  numerical_input_q24: null,
  ...extra,
});

export function projectVisibleInput(sourceBytes, rows, locator) {
  const errors = [];
  const finish = (extra = {}) =>
    result(errors, {
      status: errors.length
        ? "REFUSED_VISIBLE_INPUT"
        : "PROJECTED_DECLARED_BYTES",
      identity: null,
      visible_input_bytes: null,
      visible_input_sha256: null,
      ...extra,
    });
  if (
    !Buffer.isBuffer(sourceBytes) ||
    sourceBytes.length === 0 ||
    sourceBytes.length > LIMITS.source ||
    !Array.isArray(rows) ||
    rows.length === 0 ||
    rows.length > LIMITS.rows ||
    !bounded(rows) ||
    !bounded(locator) ||
    !keys(locator, locatorKeys)
  ) {
    errors.push("INPUT_SHAPE_OR_BUDGET");
    return finish();
  }
  if (!rows.every(object)) {
    errors.push("TASK_ROWS_REQUIRED");
    return finish();
  }
  if (
    !rows.every(
      (r) =>
        typeof r.problem_statement === "string" &&
        r.problem_statement.length <= LIMITS.problem &&
        Buffer.byteLength(r.problem_statement, "utf8") <= LIMITS.problem,
    )
  ) {
    errors.push("PROBLEM_UTF8_OR_BUDGET");
    return finish();
  }
  const inventory = inspectRows(rows, sha(sourceBytes));
  const matches = inventory.records.filter(
    (r) => r.instance_id === locator.instance_id,
  );
  if (matches.length !== 1) {
    errors.push("INSTANCE_ID_NOT_UNIQUE");
    return finish();
  }
  const record = matches[0],
    task = rows[record.physical_row];
  if (record.errors.length) errors.push("TASK_SCHEMA_REFUSED");
  const identity = Object.fromEntries(
    locatorKeys.map((k) => [
      k,
      k === "base_commit" ? task.base_commit : record[k],
    ]),
  );
  for (const key of locatorKeys)
    if (locator[key] !== identity[key]) errors.push("LOCATOR_MISMATCH:" + key);
  const text = task.problem_statement;
  if (
    typeof text !== "string" ||
    text.length > LIMITS.problem ||
    !text.isWellFormed() ||
    Buffer.byteLength(text, "utf8") > LIMITS.problem
  ) {
    errors.push("PROBLEM_UTF8_OR_BUDGET");
    return finish();
  }
  if (errors.length) return finish();
  const bytes = Buffer.from(text, "utf8");
  if (
    new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes) !==
    text
  ) {
    errors.push("PROBLEM_UTF8_ROUNDTRIP");
    return finish();
  }
  return finish({
    profile,
    identity,
    visible_input_bytes: bytes,
    visible_input_sha256: sha(bytes),
    projection_digest: digest(profile, [identity, sha(bytes)]),
  });
}

export function bindTwoProducerOutcomes(sourceBytes, rows, locator, pairs) {
  let visible = null;
  const errors = [],
    records = [];
  const finish = () => {
    const known =
      records.length === 2 &&
      records.every((r) => ["PASS", "FAIL"].includes(r.declared_task_result));
    const y = known
      ? records.map((r) => (r.declared_task_result === "PASS" ? 1 : 0))
      : null;
    return result(errors, {
      status: errors.length
        ? "REFUSED_OUTCOME_BINDING"
        : known
          ? "BOUND_DECLARATIONS_REQUIRES_NATIVE_OWNER"
          : "UNRESOLVED_OUTCOME_DECLARATION",
      visible,
      records,
      declared_targets_q24:
        !errors.length && known
          ? [16_777_216 * y[0], 16_777_216 * y[1], 8_388_608 * (y[0] + y[1])]
          : null,
    });
  };
  if (
    !Array.isArray(pairs) ||
    pairs.length !== 2 ||
    !bounded(pairs) ||
    !pairs.every(
      (p) =>
        Buffer.isBuffer(p?.recipe_bytes) &&
        p.recipe_bytes.length > 0 &&
        p.recipe_bytes.length <= LIMITS.recipe,
    )
  ) {
    errors.push("TWO_BOUNDED_PRODUCERS_REQUIRED");
    return finish();
  }
  visible = projectVisibleInput(sourceBytes, rows, locator);
  errors.push(...visible.errors);
  if (errors.length) return finish();
  const recipes = new Set(),
    operations = new Set();
  for (let index = 0; index < 2; index++) {
    const pair = pairs[index];
    if (
      !keys(pair, pairKeys) ||
      pair.slot !== index ||
      !keys(pair.outcome, outcomeKeys) ||
      !Buffer.isBuffer(pair.recipe_bytes) ||
      pair.recipe_bytes.length === 0 ||
      pair.recipe_bytes.length > LIMITS.recipe
    ) {
      errors.push("PAIR_SHAPE_OR_BUDGET:" + index);
      continue;
    }
    const recipeSha = sha(pair.recipe_bytes),
      outcome = pair.outcome;
    if (pair.recipe_sha256 !== recipeSha || outcome.recipe_sha256 !== recipeSha)
      errors.push("RECIPE_BINDING:" + index);
    if (recipes.has(recipeSha)) errors.push("DUPLICATE_RECIPE_DECLARATION");
    recipes.add(recipeSha);
    const evaluated = bindEvaluation(
      sourceBytes,
      rows,
      pair.evaluation_request,
    );
    if (!evaluated.metadata_schema_valid)
      errors.push(
        ...evaluated.errors.map((e) => "EVALUATION:" + index + ":" + e),
      );
    const binding = evaluated.binding;
    if (!binding) continue;
    for (const key of locatorKeys)
      if (binding[key] !== visible.identity[key])
        errors.push("TASK_BINDING:" + index + ":" + key);
    if (operations.has(binding.operation_id))
      errors.push("DUPLICATE_OPERATION_DECLARATION");
    operations.add(binding.operation_id);
    if (
      outcome.evaluation_binding_sha256 !== binding.binding_sha256 ||
      outcome.visible_input_sha256 !== visible.visible_input_sha256
    )
      errors.push("OUTCOME_SUBJECT:" + index);
    if (!["PASS", "FAIL", "UNKNOWN"].includes(outcome.declared_task_result))
      errors.push("OUTCOME_KIND:" + index);
    const missing =
      outcome.report_bytes === null && outcome.report_sha256 === null;
    if (
      !(missing && outcome.declared_task_result === "UNKNOWN") &&
      (!Buffer.isBuffer(outcome.report_bytes) ||
        outcome.report_bytes.length === 0 ||
        outcome.report_bytes.length > LIMITS.report ||
        sha(outcome.report_bytes) !== outcome.report_sha256)
    )
      errors.push("REPORT_BYTES_OR_BINDING:" + index);
    records.push({
      slot: index,
      recipe_sha256: recipeSha,
      evaluation_binding: binding,
      declared_task_result: outcome.declared_task_result,
      report_sha256: Buffer.isBuffer(outcome.report_bytes)
        ? sha(outcome.report_bytes)
        : null,
    });
  }
  return finish();
}
