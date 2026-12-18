import {
  bindEvaluation,
  EVALUATOR,
} from "../frozen-task-patch-adapter-20261201-fadf/bind_evaluation.mjs";
import {
  digest,
  inspectRows,
  sha,
} from "../frozen-task-patch-adapter-20261201-fadf/task_schema.mjs";

// Every source, producer, report and numeric cost here is authored control data.
// This constructs no actual task, image, model, producer or execution receipt.
export function adapterFixture() {
  const source = Buffer.from("authored schema fixture; not a real dataset");
  const row = {
    instance_id: "fixture__project-1",
    repo: "fixture/project",
    base_commit: "a".repeat(40),
    version: "fixture",
    problem_statement: "Keep exact UTF-8: α\r\nfix the function.",
    hints_text: "",
    test_patch: "authored test patch",
    FAIL_TO_PASS: ["new_case"],
    PASS_TO_PASS: ["retained_case"],
  };
  const rows = [row],
    record = inspectRows(rows, sha(source)).records[0];
  const locator = Object.fromEntries(
    ["source_sha256", "physical_row", "instance_id", "task_row_sha256"].map(
      (key) => [key, record[key]],
    ),
  );
  locator.base_commit = row.base_commit;
  const testSpec = {
    instance_id: row.instance_id,
    repo: row.repo,
    version: row.version,
    repo_script_list: ["authored control only"],
    eval_script_list: ["authored control only"],
    env_script_list: ["authored control only"],
    arch: "x86_64",
    FAIL_TO_PASS: row.FAIL_TO_PASS,
    PASS_TO_PASS: row.PASS_TO_PASS,
  };
  const script = Buffer.from(
    "#!/bin/bash\nset -xo pipefail\nauthored control only\n",
  );
  const config = Buffer.from(
    JSON.stringify({
      os: "linux",
      architecture: "amd64",
      rootfs: { type: "layers", diff_ids: [] },
    }),
  );
  const manifest = Buffer.from(
    JSON.stringify({
      schemaVersion: 2,
      mediaType: "application/vnd.oci.image.manifest.v1+json",
      config: {
        mediaType: "application/vnd.oci.image.config.v1+json",
        digest: "sha256:" + sha(config),
        size: config.length,
      },
      layers: [],
    }),
  );
  const patch = Buffer.from(
    "diff --git a/file b/file\n@@ -1 +1 @@\n-old\n+new\n",
  );
  const pairs = [0, 1].map((slot) => {
    const subject = {
      ...locator,
      operation_id: "authored-operation-" + slot,
      arm_id: "authored-arm-" + slot,
      patch_sha256: sha(patch),
      image_manifest_sha256: sha(manifest),
      test_patch_sha256: sha(row.test_patch),
      test_spec_sha256: digest("hepta.test-spec.v1", Object.entries(testSpec)),
      eval_script_sha256: sha(script),
      evaluator_commit: EVALUATOR.commit,
      image_platform: "linux/amd64",
    };
    const request = {
      ...subject,
      evaluator: { ...EVALUATOR },
      test_spec: testSpec,
      eval_script_bytes: script,
      producer: {
        kind: "producer_patch_bytes",
        owner_id: "authored-producer",
        receipt_id: "authored-receipt-" + slot,
        operation_id: subject.operation_id,
        patch_bytes: patch,
        patch_sha256: sha(patch),
      },
      image: {
        reference: "fixture.invalid/image@sha256:" + sha(manifest),
        platform: "linux/amd64",
        manifest_bytes: manifest,
        config_bytes: config,
      },
      meter: {
        owner_id: "authored-meter",
        receipt_bytes: Buffer.from(
          JSON.stringify({
            ...subject,
            owner_id: "authored-meter",
            measurement_scope: "container",
            cpu_nanoseconds: "1",
            wall_nanoseconds: "2",
          }),
        ),
      },
    };
    const bound = bindEvaluation(source, rows, request);
    if (!bound.metadata_schema_valid)
      throw new Error(JSON.stringify(bound.errors));
    const recipe = Buffer.from("authored recipe " + slot);
    const report = Buffer.from("authored unparsed report " + slot);
    return {
      slot,
      recipe_bytes: recipe,
      recipe_sha256: sha(recipe),
      evaluation_request: request,
      outcome: {
        declared_task_result: slot === 0 ? "PASS" : "FAIL",
        visible_input_sha256: sha(Buffer.from(row.problem_statement)),
        recipe_sha256: sha(recipe),
        evaluation_binding_sha256: bound.binding.binding_sha256,
        report_bytes: report,
        report_sha256: sha(report),
      },
    };
  });
  return { source, rows, locator, pairs };
}
