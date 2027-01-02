import assert from "node:assert/strict";
import { environmentIdentity, selectTasks } from "./select_tasks.mjs";

const baseCommit = "1".repeat(40);
const environmentCommit = "2".repeat(40);
const source = "3".repeat(64);
const task = (id, repo = "fixture/repository") => ({
  instance_id: id,
  repo,
  base_commit: baseCommit,
  version: "fixture",
  problem_statement: "Authored schema fixture, never an evaluated task",
  hints_text: "",
  test_patch: "fixture test patch",
  FAIL_TO_PASS: ["new_test"],
  PASS_TO_PASS: ["old_test"],
});
const cases = [
  [
    "separate environment commit survives the official input",
    () => {
      const row = {
        ...task("one"),
        environment_setup_commit: environmentCommit,
      };
      const result = selectTasks([row], source, true);
      assert.deepEqual(result.repositories[0].selected.instance, row);
      assert.equal(
        result.repositories[0].selected.environment.effective_commit,
        environmentCommit,
      );
      assert.equal(
        result.repositories[0].selected.instance.base_commit,
        baseCommit,
      );
    },
  ],
  [
    "absent column uses the official base-commit fallback",
    () => {
      assert.deepEqual(environmentIdentity(task("one"), false), {
        column_present: false,
        value_present: false,
        raw_value: null,
        effective_commit: baseCommit,
        errors: [],
      });
    },
  ],
  [
    "present null is refused instead of becoming an absent column",
    () => {
      const row = { ...task("one"), environment_setup_commit: null };
      assert.deepEqual(environmentIdentity(row, true), {
        column_present: true,
        value_present: true,
        raw_value: null,
        effective_commit: null,
        errors: ["ENVIRONMENT_COMMIT_IDENTITY"],
      });
    },
  ],
  [
    "empty or malformed present commit never falls back",
    () => {
      for (const value of ["", "mutable-main", 123, "A".repeat(40)]) {
        const actual = environmentIdentity(
          { ...task("one"), environment_setup_commit: value },
          true,
        );
        assert.deepEqual(actual.errors, ["ENVIRONMENT_COMMIT_IDENTITY"]);
        assert.equal(actual.effective_commit, null);
      }
    },
  ],
  [
    "row and schema column presence must agree",
    () => {
      assert.deepEqual(environmentIdentity(task("one"), true).errors, [
        "ENVIRONMENT_COLUMN_PRESENCE",
      ]);
      const row = {
        ...task("one"),
        environment_setup_commit: environmentCommit,
      };
      assert.deepEqual(environmentIdentity(row, false).errors, [
        "ENVIRONMENT_COLUMN_PRESENCE",
      ]);
    },
  ],
  [
    "first original-schema-valid row is chosen in physical order",
    () => {
      const rows = [
        { ...task("empty-old"), PASS_TO_PASS: [] },
        task("first-valid"),
        task("second-valid"),
        task("other", "another/repository"),
      ];
      const result = selectTasks(rows, source, false);
      assert.equal(result.original_rows, 4);
      assert.equal(result.original_schema_valid_rows, 3);
      assert.equal(result.original_schema_invalid_rows, 1);
      assert.deepEqual(
        result.repositories.map((group) => [
          group.repository,
          group.original_rows,
          group.selected.physical_row,
        ]),
        [
          ["another/repository", 1, 3],
          ["fixture/repository", 3, 1],
        ],
      );
    },
  ],
  [
    "new environment refusal does not replace the frozen selection",
    () => {
      const result = selectTasks(
        [
          { ...task("first"), environment_setup_commit: null },
          { ...task("later"), environment_setup_commit: environmentCommit },
        ],
        source,
        true,
      );
      const selected = result.repositories[0].selected;
      assert.equal(selected.instance_id, "first");
      assert.deepEqual(selected.environment.errors, [
        "ENVIRONMENT_COMMIT_IDENTITY",
      ]);
      assert.equal(result.repositories[0].original_rows, 2);
    },
  ],
  [
    "global duplicate IDs remain invalid in each repository",
    () => {
      const result = selectTasks(
        [task("same"), task("same", "other/repository")],
        source,
        false,
      );
      assert.equal(result.original_rows, 2);
      assert.equal(result.selected_count, 0);
      assert.equal(result.original_error_row_counts.DUPLICATE_INSTANCE_ID, 2);
      assert.deepEqual(
        result.repositories.map((group) => group.selected),
        [null, null],
      );
    },
  ],
  [
    "generator identity binds distinct environment commits",
    () => {
      const one = selectTasks([task("one")], source, false).repositories[0]
        .selected;
      const two = selectTasks(
        [{ ...task("one"), environment_setup_commit: environmentCommit }],
        source,
        true,
      ).repositories[0].selected;
      assert.equal(one.task_row_sha256, two.task_row_sha256);
      assert.notEqual(one.generator_input_sha256, two.generator_input_sha256);
    },
  ],
  [
    "every preparation remains denied with no execution",
    () => {
      const result = selectTasks([task("one")], source, false);
      assert.deepEqual(
        {
          authority: result.authority,
          execution: result.execution_permitted,
          training: result.training_permitted,
          payment: result.payment_permitted,
          adoption: result.adoption_permitted,
          generator: result.official_generator_calls,
          task: result.task_executions,
          model: result.model_executions,
          docker: result.docker_executions,
          admitted: result.admitted_tasks,
        },
        {
          authority: "DENY_ALL",
          execution: false,
          training: false,
          payment: false,
          adoption: false,
          generator: 0,
          task: 0,
          model: 0,
          docker: 0,
          admitted: 0,
        },
      );
    },
  ],
];
let failed = 0;
for (const [name, run] of cases) {
  try {
    run();
    console.log(`PASS ${name}`);
  } catch (error) {
    failed += 1;
    console.error(`FAIL ${name}\n${error.stack}`);
  }
}
console.log(
  JSON.stringify({
    schema_fixtures: true,
    total: cases.length,
    passed: cases.length - failed,
    failed,
    official_generator_calls: 0,
    task_executions: 0,
    model_executions: 0,
    docker_executions: 0,
    admitted_tasks: 0,
  }),
);
process.exitCode = failed ? 1 : 0;
