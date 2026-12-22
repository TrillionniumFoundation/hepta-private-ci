import assert from "node:assert/strict";
import crypto from "node:crypto";
import { bindEvaluation, EVALUATOR } from "./bind_evaluation.mjs";

const hash = (v) => crypto.createHash("sha256").update(v).digest("hex");
const tagged = (tag, v) => hash(`${tag}\n${JSON.stringify(v)}`);
const jsonBytes = (v) => Buffer.from(JSON.stringify(v));
function fixture() {
  const source = Buffer.from(
    "explicit schema fixture source; not an actual task file",
  );
  const row = {
    instance_id: "fixture__project-1",
    repo: "fixture/project",
    base_commit: "a".repeat(40),
    version: "fixture",
    problem_statement: "schema fixture",
    hints_text: "",
    test_patch: "diff --git a/test.py b/test.py\n",
    FAIL_TO_PASS: ["new_a", "new_b"],
    PASS_TO_PASS: ["retained_a", "retained_b"],
  };
  const taskRowSha = tagged(
    "hepta.task-row-projection.v1",
    Object.entries(row),
  );
  const spec = {
    instance_id: row.instance_id,
    repo: row.repo,
    version: row.version,
    repo_script_list: [`git reset --hard ${row.base_commit}`],
    eval_script_list: ["echo schema-fixture-only"],
    env_script_list: ["echo fixture"],
    arch: "x86_64",
    FAIL_TO_PASS: [...row.FAIL_TO_PASS],
    PASS_TO_PASS: [...row.PASS_TO_PASS],
  };
  const specSha = tagged("hepta.test-spec.v1", Object.entries(spec));
  const script = Buffer.from(
    "#!/bin/bash\nset -xo pipefail\necho schema-fixture-only\n",
  );
  const patch = Buffer.from(
    "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-old\n+new\n",
  );
  const config = jsonBytes({
    os: "linux",
    architecture: "amd64",
    rootfs: {
      type: "layers",
      diff_ids: [`sha256:${hash("fixture uncompressed layer")}`],
    },
  });
  const manifest = jsonBytes({
    schemaVersion: 2,
    mediaType: "application/vnd.oci.image.manifest.v1+json",
    config: {
      mediaType: "application/vnd.oci.image.config.v1+json",
      digest: `sha256:${hash(config)}`,
      size: config.length,
    },
    layers: [
      {
        mediaType: "application/vnd.oci.image.layer.v1.tar+gzip",
        digest: `sha256:${hash("fixture compressed layer")}`,
        size: 24,
      },
    ],
  });
  const subject = {
    operation_id: "fixture-operation",
    arm_id: "fixture-arm",
    instance_id: row.instance_id,
    source_sha256: hash(source),
    task_row_sha256: taskRowSha,
    patch_sha256: hash(patch),
    image_manifest_sha256: hash(manifest),
    physical_row: 0,
    base_commit: row.base_commit,
    test_patch_sha256: hash(row.test_patch),
    test_spec_sha256: specSha,
    eval_script_sha256: hash(script),
    evaluator_commit: EVALUATOR.commit,
    image_platform: "linux/amd64",
  };
  return {
    source,
    rows: [row],
    request: {
      ...subject,
      evaluator: { ...EVALUATOR },
      test_spec: spec,
      eval_script_bytes: script,
      producer: {
        kind: "producer_patch_bytes",
        owner_id: "fixture-producer",
        receipt_id: "fixture-receipt",
        operation_id: subject.operation_id,
        patch_bytes: patch,
        patch_sha256: hash(patch),
      },
      image: {
        reference: `fixture.invalid/project@sha256:${hash(manifest)}`,
        platform: subject.image_platform,
        manifest_bytes: manifest,
        config_bytes: config,
      },
      meter: {
        owner_id: "fixture-independent-meter",
        receipt_bytes: jsonBytes({
          ...subject,
          owner_id: "fixture-independent-meter",
          measurement_scope: "container",
          cpu_nanoseconds: "0",
          wall_nanoseconds: "0",
        }),
      },
    },
  };
}
const cases = [];
function check(name, mutate, error) {
  try {
    const input = fixture();
    mutate(input);
    const result = bindEvaluation(input.source, input.rows, input.request);
    assert.equal(result.metadata_schema_valid, error === null);
    if (error)
      assert.ok(result.errors.includes(error), `${name}: ${result.errors}`);
    for (const key of [
      "execution_permitted",
      "training_permitted",
      "payment_permitted",
      "adoption_permitted",
      "producer_authenticated",
      "meter_owner_authenticated",
      "physical_evaluation_verified",
      "physical_costs_verified",
    ])
      assert.equal(result[key], false);
    assert.equal(result.task_executions, 0);
    cases.push({ name, status: "PASS", fixture_only: true });
    return result;
  } catch (error) {
    cases.push({
      name,
      status: "FAIL",
      fixture_only: true,
      reason: String(error),
    });
    return null;
  }
}
function changeImage(input, change) {
  const image = input.request.image;
  const manifest = JSON.parse(image.manifest_bytes);
  const config = JSON.parse(image.config_bytes);
  change(manifest, config);
  image.config_bytes = jsonBytes(config);
  manifest.config.digest = `sha256:${hash(image.config_bytes)}`;
  manifest.config.size = image.config_bytes.length;
  image.manifest_bytes = jsonBytes(manifest);
  image.reference = `fixture.invalid/project@sha256:${hash(image.manifest_bytes)}`;
  const receipt = JSON.parse(input.request.meter.receipt_bytes);
  receipt.image_manifest_sha256 = hash(image.manifest_bytes);
  input.request.meter.receipt_bytes = jsonBytes(receipt);
}
check("complete fixture binds bytes but grants no authority", () => {}, null);
check(
  "source bytes are mandatory",
  (x) => {
    x.source = "metadata only";
  },
  "SOURCE_BYTES_REQUIRED",
);
check(
  "null request is structured refusal",
  (x) => {
    x.request = null;
  },
  "REQUEST_OBJECT_REQUIRED",
);
check(
  "duplicate ID cannot overwrite another row",
  (x) => {
    x.rows.push({ ...x.rows[0] });
  },
  "INSTANCE_ID_NOT_UNIQUE",
);
check(
  "malformed test list is refused",
  (x) => {
    x.rows[0].FAIL_TO_PASS = "[bad";
  },
  "TASK_SCHEMA_REFUSED",
);
check(
  "empty test list is refused",
  (x) => {
    x.rows[0].PASS_TO_PASS = [];
  },
  "TASK_SCHEMA_REFUSED",
);
check(
  "invalid task fields are structured refusal",
  (x) => {
    x.rows[0].repo = null;
  },
  "TASK_SCHEMA_REFUSED",
);
check(
  "messages cannot substitute for producer patch",
  (x) => {
    x.request.producer = {
      kind: "messages",
      messages: [{ content: "possible patch" }],
    };
  },
  "PRODUCER_PATCH_REQUIRED",
);
check(
  "gold patch field is not a producer fallback",
  (x) => {
    x.rows[0].patch = x.request.producer.patch_bytes;
    delete x.request.producer.patch_bytes;
  },
  "PATCH_BYTES_REQUIRED",
);
check(
  "changed source bytes refuse",
  (x) => {
    x.source = Buffer.from("different source");
  },
  "SOURCE_SHA256_MISMATCH",
);
check(
  "changed row payload refuses",
  (x) => {
    x.rows[0].problem_statement += " changed";
  },
  "TASK_ROW_SHA256_MISMATCH",
);
check(
  "physical row order is bound",
  (x) => {
    x.rows.unshift({ ...x.rows[0], instance_id: "fixture__project-2" });
  },
  "PHYSICAL_ROW_MISMATCH",
);
check(
  "producer operation is bound",
  (x) => {
    x.request.producer.operation_id = "different";
  },
  "PRODUCER_OPERATION_MISMATCH",
);
check(
  "evaluator commit is frozen",
  (x) => {
    x.request.evaluator.commit = "b".repeat(40);
  },
  "EVALUATOR_PIN_MISMATCH:commit",
);
check(
  "base commit is bound",
  (x) => {
    x.request.base_commit = "b".repeat(40);
  },
  "BASE_COMMIT_MISMATCH",
);
check(
  "test list order is preserved",
  (x) => {
    x.request.test_spec.FAIL_TO_PASS.reverse();
  },
  "TEST_SPEC_TEST_ORDER_MISMATCH:FAIL_TO_PASS",
);
check(
  "actual evaluation script bytes are bound",
  (x) => {
    x.request.eval_script_bytes = Buffer.from("different");
  },
  "EVAL_SCRIPT_BYTES_MISMATCH",
);
check(
  "mutable latest is refused",
  (x) => {
    x.request.image.reference = "fixture.invalid/project:latest";
  },
  "IMMUTABLE_OCI_REFERENCE_REQUIRED",
);
check(
  "actual OCI config bytes are bound",
  (x) => {
    x.request.image.config_bytes = jsonBytes({
      os: "linux",
      architecture: "arm64",
    });
  },
  "OCI_CONFIG_BINDING_MISMATCH",
);
check(
  "producer cannot declare itself independent meter",
  (x) => {
    x.request.meter.owner_id = x.request.producer.owner_id;
  },
  "INDEPENDENT_METER_OWNER_REQUIRED",
);
check(
  "missing meter remains refused",
  (x) => {
    delete x.request.meter;
  },
  "INDEPENDENT_METER_OWNER_REQUIRED",
);
check(
  "meter receipt binds the actual patch",
  (x) => {
    const old = JSON.parse(x.request.meter.receipt_bytes);
    old.patch_sha256 = "0".repeat(64);
    x.request.meter.receipt_bytes = jsonBytes(old);
  },
  "METER_SUBJECT_MISMATCH:patch_sha256",
);
check(
  "old report without binding cannot be reused",
  (x) => {
    x.request.prior_report = { report_bytes: jsonBytes({ resolved: true }) };
  },
  "PRIOR_REPORT_BINDING_MISMATCH",
);
check(
  "matching report metadata still proves no physical execution",
  (x) => {
    const first = bindEvaluation(x.source, x.rows, x.request);
    const bytes = jsonBytes({ scope: "schema fixture", resolved: false });
    x.request.prior_report = {
      binding_sha256: first.binding.binding_sha256,
      report_bytes: bytes,
      report_sha256: hash(bytes),
    };
  },
  null,
);
check(
  "null OCI layer descriptor is refused",
  (x) => {
    changeImage(x, (m) => {
      m.layers = [null];
    });
  },
  "OCI_LAYER_DESCRIPTOR",
);
check(
  "unsupported OCI layer media type is refused",
  (x) => {
    changeImage(x, (m) => {
      m.layers[0].mediaType = "text/plain";
    });
  },
  "OCI_LAYER_DESCRIPTOR",
);
check(
  "malformed OCI layer digest is refused",
  (x) => {
    changeImage(x, (m) => {
      m.layers[0].digest = "missing-digest";
    });
  },
  "OCI_LAYER_DESCRIPTOR",
);
check(
  "fractional OCI layer size is refused",
  (x) => {
    changeImage(x, (m) => {
      m.layers[0].size = 0.5;
    });
  },
  "OCI_LAYER_DESCRIPTOR",
);
check(
  "OCI rootfs layer denominator must match",
  (x) => {
    changeImage(x, (_, c) => {
      c.rootfs.diff_ids = [];
    });
  },
  "OCI_ROOTFS_LAYER_MISMATCH",
);
const failed = cases.filter((test) => test.status === "FAIL").length;
console.log(
  JSON.stringify(
    {
      schema: "hepta.evaluation-binding-controls.v1",
      passed: cases.length - failed,
      failed,
      task_executions: 0,
      model_executions: 0,
      native_executions: 0,
      cases,
    },
    null,
    2,
  ),
);
if (failed) process.exitCode = 1;
