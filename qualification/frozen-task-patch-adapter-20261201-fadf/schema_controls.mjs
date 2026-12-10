import assert from "node:assert/strict";
import { inspectRows, sha } from "./task_schema.mjs";

const source = sha("schema fixture; not a dataset");
export const fixtureTask = () => ({
  instance_id: "fixture__project-1",
  repo: "fixture/project",
  base_commit: "a".repeat(40),
  version: "fixture",
  problem_statement: "schema fixture",
  hints_text: "",
  test_patch: "diff --git a/test.py b/test.py\n",
  FAIL_TO_PASS: ["new_case"],
  PASS_TO_PASS: ["retained_case"],
});
const checks = [];
function check(name, rows, expected) {
  const result = inspectRows(rows, source);
  assert.equal(result.total_rows, rows.length);
  assert.equal(result.admitted_tasks, 0);
  assert.equal(result.execution_permitted, false);
  assert.equal(result.payment_permitted, false);
  expected(result);
  checks.push({ name, status: "PASS", fixture_only: true });
}
check("nonempty fixture has schema only", [fixtureTask()], (r) =>
  assert.equal(r.schema_valid_rows, 1),
);
check(
  "parse error never becomes empty success",
  [{ ...fixtureTask(), FAIL_TO_PASS: "[bad" }],
  (r) => assert.equal(r.error_row_counts["FAIL_TO_PASS:JSON_PARSE_ERROR"], 1),
);
check(
  "empty failure list refuses",
  [{ ...fixtureTask(), FAIL_TO_PASS: [] }],
  (r) => assert.equal(r.error_row_counts["FAIL_TO_PASS:EMPTY_TEST_LIST"], 1),
);
check(
  "empty retention list refuses",
  [{ ...fixtureTask(), PASS_TO_PASS: "[]" }],
  (r) => assert.equal(r.error_row_counts["PASS_TO_PASS:EMPTY_TEST_LIST"], 1),
);
check(
  "duplicate test names refuse",
  [{ ...fixtureTask(), PASS_TO_PASS: ["same", "same"] }],
  (r) =>
    assert.equal(r.error_row_counts["PASS_TO_PASS:DUPLICATE_TEST_NAME"], 1),
);
check(
  "overlapping test lists refuse",
  [{ ...fixtureTask(), PASS_TO_PASS: ["new_case"] }],
  (r) => assert.equal(r.error_row_counts.TEST_SETS_OVERLAP, 1),
);
check(
  "duplicate instance IDs retain both rows",
  [fixtureTask(), fixtureTask()],
  (r) => {
    assert.equal(r.schema_invalid_rows, 2);
    assert.equal(r.error_row_counts.DUPLICATE_INSTANCE_ID, 2);
    assert.equal(r.distinct_instance_ids, 1);
  },
);
console.log(
  JSON.stringify(
    {
      schema: "hepta.task-schema-controls.v1",
      passed: checks.length,
      failed: 0,
      native_executions: 0,
      model_executions: 0,
      task_executions: 0,
      checks,
    },
    null,
    2,
  ),
);
