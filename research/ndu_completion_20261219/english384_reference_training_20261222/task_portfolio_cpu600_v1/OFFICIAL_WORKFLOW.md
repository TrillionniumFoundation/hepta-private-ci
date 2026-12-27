# Existing-runtime packing and official execution sequence

This is a concrete source interface. No step has been executed by the author of this package.

## 1. Materialize the reviewed source package

Preserve the complete BUILD_PACKAGE.json and pack_task_cpu600.py bytes, using the bundle/manifest hashes. Every readable cloud module is also included separately in cloud_source/. The four sealed task-rebuild modules must be the f9b6304c successor bytes. The original parent source modules, saved-input pins and K1024 candidate are unchanged.

Run the fixed packer once on the host that already owns the original /dev/shm files. Its arguments are:

    --package <absolute BUILD_PACKAGE.json path>
    --package-sha256 <the sealed BUILD_PACKAGE.json SHA256>
    --output <fresh absolute private output directory>

The packer consumes only the existing 272 paths in DATA_MIGRATION_INVENTORY.json. It creates two bounded containers and writes PACKING_RESULT.json, cloud_code.py, private-input-manifest.json, BOOTSTRAP_CONFIG.json and OFFICIAL_PLAN_ARGUMENTS.json. Each file is created once and completely read back. Its output directory and files are private. Source compile checks are syntax compilation only; no scientific function runs.

Require the actual packing result, terminal status and whole files before submission. Sizes are measured by that one packing attempt, not estimated from JSON length. A cap or source-change failure retains the original prefix and fails the attempt. Do not change compression, input members or caps in response within the same package.

## 2. Use the original normal router on the same task

The generated OFFICIAL_PLAN_ARGUMENTS.json has a nested arguments object accepted by the already reviewed original Router.plan function:

    record = router.plan(**plan_document["arguments"])

The request_id is ndu-colab-ndu272-cpu600-282018-v1 and its derived provision key is hc-e415c418f87d8d41a7eedec32ad823ced12f4d3e. Provider/account are colab/qiqian; accelerator is cpu; wall is 600; the fixed private CPU600 resource profile and protocol are requested. The private manifest owns the same request_id.

Only the three science artifacts are in those arguments. Original Router.plan automatically adds hepta-input-attestation.json and hepta-process-resources.json and rejects callers that supply those reserved names themselves.

The original planner computes the intent digest from the final code, manifest, input inventory and protocol. Preserve that record. The driver intentionally does not contain its own future intent/payload digest. Do not alter a completed scientific intent or replace the existing runtime with a new allocation.

## 3. Execute using the already bound normal identity

Use the normal router's existing request execution/observation path. The previously confirmed endpoint, kernel and profile client-session remain the destination:

- endpoint: m-s-ase1a2-3htfrcyhd30s6
- kernel_id: 67f73b41-2cfa-4578-94a3-a89ffad45086
- profile.session_id: fd395613-7f9f-4815-ba80-373549ce2b85
- remote_root: /content/hepta_jobs

The original normal route may inspect/resolve the same manager key; it must not produce another provider allocation. Any unknown external effect is observed by its original identity rather than resubmitted.

Original execute writes the source-bound context at:

    <router-state>/jobs/SHA256(UTF8(request_id))/colab-private-context.json

Its router_binding is derived from the scientific record, not the provisioning profile: task_id=record.request_id, intent_sha256=record.digest, account_identity_sha256=record.account_identity_sha256. Read only that bounded context or those three record fields. No authentication-state file is needed.

The actual child reads its input/process attestations and compares the physical container pins and endpoint/kernel/client-session. Its interpreter, active limits and actual runtime hashes are recorded from the child itself. Do not substitute the server session or logical profile fingerprint for a physical file SHA.

## 4. Collect original results without replay

Collect the full original terminal receipt, stdout/stderr, artifact manifest and all five files. Verify the original provider's after-child input attestation and process-resource receipt. Check that the physical science.frames SHA and complete-prefix metadata match SCIENCE_INDEX.json.

Decode the complete declared frames with the same bounded codec and verify every original logical byte/SHA. A normal successful run has exactly 25 logical outputs. Preserve the 96 actual task-return rows, both typed exports, the new graph, exact same-policy recursion, full fixed-LR comparison, actual flow count and runtime/source before/after records.

The final stdout and zero exit must agree with the index, summaries and provider terminal. Earlier complete flags inside a logical record do not override a late output failure. Root's independent scientific acceptance remains a separate observation, not a value manufactured by this source package.

All executed packing, source compilation, transport and scientific work must be recorded as actual work when it occurs. None is prefilled here.
