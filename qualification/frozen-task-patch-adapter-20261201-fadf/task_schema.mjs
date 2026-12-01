import crypto from "node:crypto";

export const TASK_COLUMNS = [
  "instance_id",
  "repo",
  "base_commit",
  "version",
  "problem_statement",
  "hints_text",
  "test_patch",
  "FAIL_TO_PASS",
  "PASS_TO_PASS",
];
export const sha = (bytes) =>
  crypto.createHash("sha256").update(bytes).digest("hex");
export const digest = (domain, value) =>
  sha(`${domain}\n${JSON.stringify(value)}`);
export const DENY = Object.freeze({
  execution_permitted: false,
  training_permitted: false,
  payment_permitted: false,
  adoption_permitted: false,
  authority: "DENY_ALL",
});

export function testList(raw) {
  const errors = [];
  const representation = Array.isArray(raw) ? "array" : typeof raw;
  let values = raw;
  if (typeof raw === "string") {
    try {
      values = JSON.parse(raw);
    } catch {
      errors.push("JSON_PARSE_ERROR");
    }
  }
  if (!Array.isArray(values)) errors.push("NOT_ARRAY");
  const list = Array.isArray(values) ? values : [];
  if (Array.isArray(values) && list.length === 0)
    errors.push("EMPTY_TEST_LIST");
  const invalid = list.filter(
    (x) => typeof x !== "string" || x.length === 0,
  ).length;
  if (invalid) errors.push("INVALID_TEST_NAME");
  const duplicateEntries = list.length - new Set(list).size;
  if (duplicateEntries) errors.push("DUPLICATE_TEST_NAME");
  return {
    values: errors.length ? null : list,
    report: {
      representation,
      parsed_count: Array.isArray(values) ? list.length : null,
      invalid_name_count: invalid,
      duplicate_entries: duplicateEntries,
      list_sha256: Array.isArray(values)
        ? digest("hepta.test-list.v1", list)
        : null,
      errors,
    },
  };
}

export function inspectTask(row, physicalRow, sourceSha256) {
  const errors = [];
  for (const name of TASK_COLUMNS.slice(0, 7)) {
    if (
      typeof row[name] !== "string" ||
      (name !== "hints_text" && row[name].length === 0)
    ) {
      errors.push(`FIELD_TYPE_OR_EMPTY:${name}`);
    }
  }
  if (
    typeof row.base_commit !== "string" ||
    !/^[0-9a-f]{40}$/.test(row.base_commit)
  ) {
    errors.push("BASE_COMMIT_IDENTITY");
  }
  const fail = testList(row.FAIL_TO_PASS);
  const pass = testList(row.PASS_TO_PASS);
  for (const [name, result] of [
    ["FAIL_TO_PASS", fail],
    ["PASS_TO_PASS", pass],
  ]) {
    errors.push(...result.report.errors.map((code) => `${name}:${code}`));
  }
  const passSet = new Set(pass.values ?? []);
  const overlap = (fail.values ?? []).filter((name) =>
    passSet.has(name),
  ).length;
  if (overlap) errors.push("TEST_SETS_OVERLAP");
  return {
    physical_row: physicalRow,
    source_sha256: sourceSha256,
    instance_id: typeof row.instance_id === "string" ? row.instance_id : null,
    task_row_sha256: digest(
      "hepta.task-row-projection.v1",
      TASK_COLUMNS.map((k) => [k, row[k]]),
    ),
    test_patch_sha256:
      typeof row.test_patch === "string" ? sha(row.test_patch) : null,
    tests: { FAIL_TO_PASS: fail.report, PASS_TO_PASS: pass.report },
    overlapping_test_names: overlap,
    errors,
  };
}

export function inspectRows(rows, sourceSha256) {
  const records = rows.map((row, index) =>
    inspectTask(row, index, sourceSha256),
  );
  const ids = new Map();
  for (const item of records) {
    if (item.instance_id !== null)
      ids.set(item.instance_id, [
        ...(ids.get(item.instance_id) ?? []),
        item.physical_row,
      ]);
  }
  const duplicates = [...ids.entries()].filter(
    ([, indexes]) => indexes.length > 1,
  );
  for (const [, indexes] of duplicates) {
    for (const index of indexes)
      records[index].errors.push("DUPLICATE_INSTANCE_ID");
  }
  const errors = {};
  for (const record of records) {
    for (const code of record.errors) errors[code] = (errors[code] ?? 0) + 1;
  }
  return {
    ...DENY,
    task_executions: 0,
    model_executions: 0,
    admitted_tasks: 0,
    source_sha256: sourceSha256,
    projection_fields: TASK_COLUMNS,
    total_rows: records.length,
    distinct_instance_ids: ids.size,
    duplicate_instance_groups: duplicates.map(
      ([instance_id, physical_rows]) => ({ instance_id, physical_rows }),
    ),
    schema_valid_rows: records.filter((item) => item.errors.length === 0)
      .length,
    schema_invalid_rows: records.filter((item) => item.errors.length > 0)
      .length,
    error_row_counts: errors,
    records,
  };
}
