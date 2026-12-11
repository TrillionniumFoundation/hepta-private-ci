import {
  DENY,
  digest,
  inspectRows,
  TASK_COLUMNS,
} from "../frozen-task-patch-adapter-20261201-fadf/task_schema.mjs";

export const INPUT_COLUMNS = [...TASK_COLUMNS, "environment_setup_commit"];
export const SELECTION_RULE =
  "First original-A-schema-valid physical row in each repository; no replacement after generation or resource refusal";

export function environmentIdentity(row, columnPresent) {
  const present = Object.hasOwn(row, "environment_setup_commit");
  const value = present ? row.environment_setup_commit : null;
  const errors = [];
  if (present !== columnPresent) errors.push("ENVIRONMENT_COLUMN_PRESENCE");
  if (present && (typeof value !== "string" || !/^[0-9a-f]{40}$/.test(value)))
    errors.push("ENVIRONMENT_COMMIT_IDENTITY");
  return {
    column_present: columnPresent,
    value_present: present,
    raw_value: value,
    effective_commit: errors.length ? null : present ? value : row.base_commit,
    errors,
  };
}

export function selectTasks(rows, sourceSha256, environmentColumnPresent) {
  const schema = inspectRows(rows, sourceSha256);
  const perRepository = new Map();
  const metadata = [];
  for (const [physicalRow, row] of rows.entries()) {
    const record = schema.records[physicalRow];
    const environment = environmentIdentity(row, environmentColumnPresent);
    metadata.push({
      physical_row: physicalRow,
      instance_id: record.instance_id,
      repository: row.repo,
      task_row_sha256: record.task_row_sha256,
      environment,
    });
    if (typeof row.repo !== "string") continue;
    if (!perRepository.has(row.repo)) {
      perRepository.set(row.repo, {
        repository: row.repo,
        original_rows: 0,
        original_schema_valid_rows: 0,
        selected: null,
      });
    }
    const group = perRepository.get(row.repo);
    group.original_rows += 1;
    if (record.errors.length) continue;
    group.original_schema_valid_rows += 1;
    if (group.selected !== null) continue;
    // Selection uses only the original schema and physical order. Even a new
    // environment-identity refusal keeps this row; it never selects a fallback.
    const instance = Object.fromEntries(
      TASK_COLUMNS.map((key) => [key, row[key]]),
    );
    if (
      environmentColumnPresent &&
      Object.hasOwn(row, "environment_setup_commit")
    )
      instance.environment_setup_commit = row.environment_setup_commit;
    group.selected = {
      physical_row: physicalRow,
      instance_id: record.instance_id,
      task_row_sha256: record.task_row_sha256,
      generator_input_sha256: digest(
        "hepta.official-testspec-input.v1",
        INPUT_COLUMNS.map((key) => [
          key,
          Object.hasOwn(instance, key),
          instance[key] ?? null,
        ]),
      ),
      environment,
      instance,
    };
  }
  const repositories = [...perRepository.values()].sort((a, b) =>
    a.repository < b.repository ? -1 : a.repository > b.repository ? 1 : 0,
  );
  return {
    ...DENY,
    schema: "hepta.official-testspec-selection.v1",
    source_sha256: sourceSha256,
    selection_rule: SELECTION_RULE,
    original_rows: rows.length,
    original_schema_valid_rows: schema.schema_valid_rows,
    original_schema_invalid_rows: schema.schema_invalid_rows,
    original_error_row_counts: schema.error_row_counts,
    repositories,
    selected_count: repositories.filter((group) => group.selected !== null)
      .length,
    row_metadata: metadata,
    official_generator_calls: 0,
    task_executions: 0,
    model_executions: 0,
    docker_executions: 0,
    admitted_tasks: 0,
    gold_patch_column_decoded: false,
  };
}
