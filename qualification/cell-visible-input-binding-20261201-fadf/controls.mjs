import assert from "node:assert/strict";
import { adapterFixture } from "./control_fixture.mjs";
import {
  bindTwoProducerOutcomes,
  LIMITS,
  projectVisibleInput,
} from "./adapter.mjs";
import {
  inspectRows,
  sha,
} from "../frozen-task-patch-adapter-20261201-fadf/task_schema.mjs";
import { bindEvaluation } from "../frozen-task-patch-adapter-20261201-fadf/bind_evaluation.mjs";

const cases = [];
function run(name, mutate, inspect) {
  try {
    const f = adapterFixture();
    mutate(f);
    const result = bindTwoProducerOutcomes(
      f.source,
      f.rows,
      f.locator,
      f.pairs,
    );
    inspect(result, f);
    for (const key of [
      "execution_permitted",
      "training_permitted",
      "payment_permitted",
      "adoption_permitted",
      "producer_authenticated",
      "label_truth_verified",
      "physical_costs_verified",
    ])
      assert.equal(result[key], false);
    assert.equal(result.authority, "DENY_ALL");
    assert.equal(result.numerical_input_q24, null);
    cases.push({ name, status: "PASS", fixture_only: true });
  } catch (error) {
    cases.push({
      name,
      status: "FAIL",
      fixture_only: true,
      error: String(error),
    });
  }
}
const refused = (code) => (r) => {
  assert.equal(r.metadata_schema_valid, false);
  assert.equal(r.declared_targets_q24, null);
  assert.ok(r.errors.includes(code), JSON.stringify(r.errors));
};
const success = (r) => {
  assert.equal(r.metadata_schema_valid, true);
  assert.deepEqual(r.declared_targets_q24, [16_777_216, 0, 8_388_608]);
};
const noChange = () => {};
run(
  "leading Unicode BOM is preserved as visible input",
  (f) => {
    const rows = [
      { ...f.rows[0], problem_statement: "\ufeffkeep this exact prefix" },
    ];
    const record = inspectRows(rows, sha(f.source)).records[0];
    const projected = projectVisibleInput(f.source, rows, {
      ...f.locator,
      task_row_sha256: record.task_row_sha256,
    });
    assert.equal(projected.metadata_schema_valid, true);
    assert.deepEqual(
      projected.visible_input_bytes,
      Buffer.from(rows[0].problem_statement),
    );
  },
  success,
);
run("two authored outcomes bind in fixed order", noChange, (r, f) => {
  success(r);
  assert.equal(r.status, "BOUND_DECLARATIONS_REQUIRES_NATIVE_OWNER");
  assert.deepEqual(
    r.visible.visible_input_bytes,
    Buffer.from(f.rows[0].problem_statement),
  );
  assert.equal(
    r.visible.visible_input_sha256,
    sha(Buffer.from(f.rows[0].problem_statement)),
  );
  assert.deepEqual(r.visible.identity, f.locator);
});
run(
  "same patch is allowed for distinct recipe/operation declarations",
  noChange,
  (r, f) => {
    success(r);
    assert.deepEqual(
      f.pairs[0].evaluation_request.producer.patch_bytes,
      f.pairs[1].evaluation_request.producer.patch_bytes,
    );
  },
);
run(
  "swapped declared outcomes retain action order",
  (f) => {
    f.pairs[0].outcome.declared_task_result = "FAIL";
    f.pairs[1].outcome.declared_task_result = "PASS";
  },
  (r) => assert.deepEqual(r.declared_targets_q24, [0, 16_777_216, 8_388_608]),
);
run(
  "UNKNOWN never becomes zero",
  (f) => {
    Object.assign(f.pairs[1].outcome, {
      declared_task_result: "UNKNOWN",
      report_bytes: null,
      report_sha256: null,
    });
  },
  (r) => {
    assert.equal(r.metadata_schema_valid, true);
    assert.equal(r.status, "UNRESOLVED_OUTCOME_DECLARATION");
    assert.equal(r.declared_targets_q24, null);
    assert.equal(r.records[1].declared_task_result, "UNKNOWN");
  },
);
run(
  "hidden tests hints gold and results are not visible bytes",
  (f) => {
    const original = projectVisibleInput(
      f.source,
      f.rows,
      f.locator,
    ).visible_input_bytes;
    Object.assign(f.rows[0], {
      hints_text: "hidden hint",
      test_patch: "hidden test patch",
      patch: "hidden gold",
      result: "hidden result",
      FAIL_TO_PASS: ["changed_test"],
    });
    const record = inspectRows(f.rows, sha(f.source)).records[0];
    f.locator.task_row_sha256 = record.task_row_sha256;
    const changed = projectVisibleInput(f.source, f.rows, f.locator);
    assert.equal(changed.metadata_schema_valid, true);
    assert.deepEqual(changed.visible_input_bytes, original);
    assert.notEqual(
      changed.identity.task_row_sha256,
      f.pairs[0].evaluation_request.task_row_sha256,
    );
  },
  refused("EVALUATION:0:TASK_ROW_SHA256_MISMATCH"),
);
for (const [name, mutate, code] of [
  [
    "source size is checked before hashing",
    (f) => {
      f.source = Buffer.alloc(LIMITS.source + 1);
    },
    "INPUT_SHAPE_OR_BUDGET",
  ],
  [
    "row count is bounded",
    (f) => {
      f.rows = Array(LIMITS.rows + 1).fill(f.rows[0]);
    },
    "INPUT_SHAPE_OR_BUDGET",
  ],
  [
    "sparse rows refuse",
    (f) => {
      f.rows.length = 2;
    },
    "INPUT_SHAPE_OR_BUDGET",
  ],
  [
    "unpaired surrogate refuses",
    (f) => {
      f.rows[0].problem_statement = "\ud800";
    },
    "INPUT_SHAPE_OR_BUDGET",
  ],
  [
    "individual metadata limit counts UTF-8 bytes",
    (f) => {
      f.rows[0].hints_text = "é".repeat(LIMITS.report / 2 + 1);
    },
    "INPUT_SHAPE_OR_BUDGET",
  ],
  [
    "problem byte limit precedes schema parsing",
    (f) => {
      f.rows[0].problem_statement = "é".repeat(LIMITS.problem);
    },
    "PROBLEM_UTF8_OR_BUDGET",
  ],
  [
    "recipe limit refuses",
    (f) => {
      f.pairs[0].recipe_bytes = Buffer.alloc(LIMITS.recipe + 1);
    },
    "TWO_BOUNDED_PRODUCERS_REQUIRED",
  ],
  [
    "report limit refuses",
    (f) => {
      f.pairs[0].outcome.report_bytes = Buffer.alloc(LIMITS.report + 1);
    },
    "TWO_BOUNDED_PRODUCERS_REQUIRED",
  ],
  [
    "duplicate task IDs refuse",
    (f) => {
      f.rows.push({ ...f.rows[0] });
    },
    "INSTANCE_ID_NOT_UNIQUE",
  ],
  [
    "source locator cannot change",
    (f) => {
      f.locator.source_sha256 = "0".repeat(64);
    },
    "LOCATOR_MISMATCH:source_sha256",
  ],
  [
    "exactly two slots required",
    (f) => {
      f.pairs.pop();
    },
    "TWO_BOUNDED_PRODUCERS_REQUIRED",
  ],
  [
    "slot order cannot be relabeled",
    (f) => {
      f.pairs[0].slot = 1;
    },
    "PAIR_SHAPE_OR_BUDGET:0",
  ],
  [
    "duplicate recipe declarations refuse",
    (f) => {
      f.pairs[1].recipe_bytes = f.pairs[0].recipe_bytes;
    },
    "DUPLICATE_RECIPE_DECLARATION",
  ],
  [
    "different recipe bytes must match digest",
    (f) => {
      f.pairs[0].recipe_bytes = Buffer.from("other authored recipe");
    },
    "RECIPE_BINDING:0",
  ],
  [
    "visible input is bound",
    (f) => {
      f.pairs[0].outcome.visible_input_sha256 = "0".repeat(64);
    },
    "OUTCOME_SUBJECT:0",
  ],
  [
    "current evaluation binding is required",
    (f) => {
      f.pairs[0].outcome.evaluation_binding_sha256 = "0".repeat(64);
    },
    "OUTCOME_SUBJECT:0",
  ],
  [
    "report bytes cannot be substituted",
    (f) => {
      f.pairs[0].outcome.report_bytes = Buffer.from(
        "different authored report",
      );
    },
    "REPORT_BYTES_OR_BINDING:0",
  ],
  [
    "known outcome cannot omit report",
    (f) => {
      f.pairs[0].outcome.report_bytes = null;
      f.pairs[0].outcome.report_sha256 = null;
    },
    "REPORT_BYTES_OR_BINDING:0",
  ],
  [
    "bool is not an outcome enum",
    (f) => {
      f.pairs[0].outcome.declared_task_result = true;
    },
    "OUTCOME_KIND:0",
  ],
  [
    "caller authentication flags refuse",
    (f) => {
      f.pairs[0].verified = true;
    },
    "PAIR_SHAPE_OR_BUDGET:0",
  ],
  [
    "actual patch binding is revalidated",
    (f) => {
      f.pairs[0].evaluation_request.producer.patch_bytes =
        Buffer.from("different");
    },
    "EVALUATION:0:PATCH_SHA256_MISMATCH",
  ],
  [
    "non-enumerable input cannot evade bounds",
    (f) => {
      Object.defineProperty(f.rows[0], "secret", {
        value: "untracked",
        enumerable: false,
      });
    },
    "INPUT_SHAPE_OR_BUDGET",
  ],
])
  run(name, mutate, refused(code));
run(
  "duplicate operation declarations refuse even with a rebound report",
  (f) => {
    const request = f.pairs[1].evaluation_request;
    request.operation_id = f.pairs[0].evaluation_request.operation_id;
    request.producer.operation_id = request.operation_id;
    const receipt = JSON.parse(request.meter.receipt_bytes);
    receipt.operation_id = request.operation_id;
    request.meter.receipt_bytes = Buffer.from(JSON.stringify(receipt));
    f.pairs[1].outcome.evaluation_binding_sha256 = bindEvaluation(
      f.source,
      f.rows,
      request,
    ).binding.binding_sha256;
  },
  refused("DUPLICATE_OPERATION_DECLARATION"),
);
const failed = cases.filter((c) => c.status === "FAIL").length;
console.log(
  JSON.stringify(
    {
      scope: "authored structure/byte controls only",
      passed: cases.length - failed,
      failed,
      model_calls: 0,
      task_executions: 0,
      dataset_decodes: 0,
      native_executions: 0,
      training_runs: 0,
      final_reads: 0,
      authority: "DENY_ALL",
      cases,
    },
    null,
    2,
  ),
);
process.exitCode = failed ? 1 : 0;
