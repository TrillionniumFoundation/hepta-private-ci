# Source-v3: prepare once, plan, then normal Router execution

## Fixed scope

Task: ndu-colab-ndu272-cpu600-282018-v3.
Provision key: hc-6ae28dbf766dc8218fb498c5bf55a2811043f020.
Binding mode: normal-router-owned-at-execution.
Provider/account/profile: colab / qiqian / private-ml-cpu600-as16g-art96m-v1.

Use separate v3 source and packing directories; never replace v1 or v2 artifacts. No runtime is provisioned during preparation. The v1 unknown allocate effect remains unchanged. Root closed the unexecuted v2 plan as EXPIRED through original execute, with empty effects/receipts. This explicit v3 task neither clears locks nor renews, replays or changes either earlier intent.

## 1. Finish all source/data preparation and run one pack

Materialize the reviewed BUILD_PACKAGE.json and pack_task_cpu600.py with their complete sealed pins. All readable modules remain separate under cloud_source/. The four scientific modules, 272 original input paths/pins, fixed K1024 candidate and resource limits are unchanged.

The only packing interface is:

    python3 /ABSOLUTE/V3_SOURCE/pack_task_cpu600.py \
      --package /ABSOLUTE/V3_SOURCE/BUILD_PACKAGE.json \
      --package-sha256 SEALED_V3_BUILD_PACKAGE_SHA256 \
      --output /ABSOLUTE/FRESH_V3_PACK_DIRECTORY

Paths must be canonical absolute host paths. The fresh private output directory must not exist. Run on the host holding all original files in DATA_MIGRATION_INVENTORY.json. Run once and preserve the actual PACKING_RESULT.json, full stdout, exit and generated files. It rereads all272 before/after, uses the unchanged fixed zlib6 framing, and compiles Python syntax. It performs no allocation or science.

The outputs include cloud_code.py, BOOTSTRAP_CONFIG.json, private-input-manifest.json and OFFICIAL_PLAN_ARGUMENTS.json. Require a complete actual packing result before planning. A failed attempt retains its prefix; no alternative codec, raised cap or automatic second pack is included.

## 2. Call the installed normal Router.plan

The exact Python API is:

    plan_record = router.plan(**plan_document["arguments"])

plan_document is the actual generated OFFICIAL_PLAN_ARGUMENTS.json; use the already installed normal Router frontend/state. The equivalent existing CLI syntax, as verified from the installed parser, is:

    hepta-compute plan --request-id ndu-colab-ndu272-cpu600-282018-v3 \
      --source /ABSOLUTE/FRESH_V3_PACK_DIRECTORY/cloud_code.py \
      --provider colab --account qiqian --accelerator cpu --timeout 600 \
      --artifact science.frames --artifact SCIENCE_INDEX.json \
      --artifact SCIENCE_SUMMARY.json \
      --private-input-manifest /ABSOLUTE/FRESH_V3_PACK_DIRECTORY/private-input-manifest.json \
      --colab-private-inputs-cpu600-v1 \
      --colab-resource-profile private-ml-cpu600-as16g-art96m-v1 --json

CLI uses --timeout and repeated --artifact; the API uses wall_seconds and artifacts. Do not substitute guessed CLI flags. Only the three science artifact names are caller-supplied; the original planner adds both reserved attestations.

Finish all source review, packing and full packing readback first. Only then plan the new v3 request. Preserve its actual PLANNED record and digest; its original lease is900s and normal re-plan does not refresh it. Immediately continue with original execute in the same normal frontend/control sequence. Do not hold additional caller-created copies of the router request/account locks. The driver never embeds its own future intent/payload digest.

## 3. Immediately call one original execute

    execution_record = router.execute("ndu-colab-ndu272-cpu600-282018-v3")

Or use the same normal frontend:

    hepta-compute execute --request-id ndu-colab-ndu272-cpu600-282018-v3

Do not manually create or bind. The existing original execute performs create, owned-runtime verification, bind, submit_local and run with durable effect records. Future endpoint/kernel/client-session/profile/receipt fields remain null in source. This removes the preparation delay after manual binding; it does not promise external availability.

If a control call times out or an effect becomes unknown, use original inspect/collect on that same request identity. No blind replay, ledger edit, replacement allocation or automatic successor is part of this package.

## 4. Join actual identities before acceptance

The original execute writes its task-scoped context at:

    <router-state>/jobs/SHA256(UTF8(request_id))/colab-private-context.json

Read only this bounded context/record and original receipts, not authentication state. Match its task_id, intent_sha256 and canonical account_identity_sha256. The account SHA is for colab: plus normalized email, not an email-only redaction.

Root compares the application observed binding with the actual plan/execute record and provision/bound receipts. Required joins cover derived provision key, original allocation custody, owned_runtime/owned_kernel, endpoint/kernel/profile client session, Router.private_input_execution job/payload/code/remote_dir, private manifest/archive/files, resource contract/process profile and both provider attestations.

The child checks actual identity consistency, code, task and expected provision key. It records external ownership/Router join as unperformed. Root's independent acceptance closes that external relationship. Server session, profile client session, profile logical fingerprint and profile physical SHA remain distinct.

## 5. Collect the same task and all original outputs

Use the original Router.inspect/collect route. Original collection handles verified outputs and owned-runtime release; uncertain release stays pending with artifacts preserved. Obtain complete final stdout/stderr, provider terminal, artifact manifest and all five files. Final input attestation must confirm unchanged physical inputs after child exit.

Decode science.frames with the unchanged bounded codec. Verify every raw byte length/SHA, the full physical journal and durable-prefix metadata. Successful output has exactly25 logical records, including both actual task exports, all96 integer returns, rebuilt graph, same-policy recursion, old/new fixed full-LR comparison and actual work/flow/runtime/source records. Late failures override earlier complete flags.

No actual v3 pack, runtime allocation or scientific result is prefilled. All scientific acceptance remains separate from source review and transport.

## Source identity

Format schemas remain v2 because the interfaces and original provider contract are unchanged. Every task-level v3 build/bootstrap/freeze/plan/application record explicitly carries source_version3 or task_source_version3. Original scientific schemas stay unchanged with their original four modules. Actual new Router intent/runtime fields remain null until normal execution.
