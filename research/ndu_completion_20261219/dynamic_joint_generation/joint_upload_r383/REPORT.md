# R381 joint: original upload failure and one normal stage observation

## Recorded outcome

The original request `ndu-r381-constructed-joint-282018-colab-sunfo-v1` reached private-input preparation and failed during archive upload. The first ten 262,144-byte PUT calls returned. The eleventh PUT, offset 2,621,440 and marker 11, raised `requests.exceptions.ReadTimeout`. Its remote write outcome remains unknown. The full input archive was declared as 6,852,007 bytes, SHA256 98aa74a14f2dcee2ff80ad509c9c4e259bc64526379d2db1191157834d6619c5.

The original source-bound invocation did not reach the scientific wrapper. This statement follows from a positive recorded exception and the complete caller branch described below, not from a missing log entry alone. It does not claim that the Colab runtime has been released, that the partial PUT had no remote effect, or that a cloud terminal receipt exists. The normal scientific state remains unknown / RECONCILIATION_REQUIRED.

One separately authorized normal read-only stage observation completed under the same account/key/job. It reported the claim, archive and runner request absent on their individual reads; the runner-status read timed out. This observation did not close, resume, upload to, or change the original scientific job.

## Original binding

- Account: sunfo; provider: colab.
- Adapter job: 37ee64ab-a0e4-4269-945b-6591b93921e8.
- Provision key: hc-4eefc8bcf58d4aa6b3dbe20380d23bfcffadb13f.
- Endpoint: m-s-ase1a6-30y55zk3y2h6z.
- Kernel: af5f3869-02ef-478c-b6ee-f2a922d33d78.
- Client session: 08d5e00b-dfd3-4879-9044-dbbfba098bdf.
- Scientific owner source SHA256: ddaffe22c52e35145a381caa55317d3909de4c39a41e9549a022f55812364105.
- Payload SHA256: f1c18104e0163f25aac8b8ce921a864b292cd1197bcf93a1943a427b36b8c7d5.
- Profile SHA256: c7c804a6ddba66a9ca9579bc39bfa5e9183a6694502bd30ca6929f3e669daae0.
- Actual adapter: hepta_colab.py, 66,082 bytes / 491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756.
- Actual runner: remote_runner.py, 42,920 bytes / 2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3.
- CPU600 protocol: 16,064 bytes / 1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9.

These fields join the full original normal execute/inspect records, the original private context, the phase-journal binding, and the upload diagnostic. The normal source, input set, 600-second science profile and account were not changed for this investigation.

## Positive branch evidence for no scientific-wrapper invocation

1. In `source/hepta_colab.py`, `private_protocol_module` selects private600 for the recorded CPU600 schema. `Engine.run` (527–582) builds the scientific wrapper locally, then calls `_stage_private` before the separate `phases.call('science_wrapper_execute', ...)`.
2. `_stage_private` (584–621) performs absence checks, invokes only CPU600 protocol source plus `prepare_remote(payload)`, verifies the claim, verifies the local archive, and calls `archive_upload`. A raised upload exception propagates directly.
3. In `OfficialSDKProvider.upload_private_archive` (1157–1207), each 262,144-byte PUT is issued once. The failure diagnostic is captured without replacing the original exception; `put_once` uses a bare raise. No retry loop exists. Whole-archive readback is after all PUTs.
4. The complete 56-row original phase journal records ten PUT RETURN pairs, the eleventh PUT ENTER/RAISE, the enclosing archive_upload RAISE, a FileNotFoundError refresh observation, and provider_disconnect ENTER/RETURN. All 27 entered calls have exactly one matching RETURN/RAISE. Sequence, predecessor/record digests, binding and exact integer monotonic order were independently checked in V8 over saved text.
5. The enclosing `Engine.run` catches that upload exception, records the problem, then performs `_refresh`; it does not continue at the scientific-wrapper line. Its finally disconnects the provider. The original normal PTY exited zero after receiving the unknown result. That zero is the control command's exit, not a scientific exit.
6. CPU600 `prepare_remote` (source/colab_private_cpu600.py, 199–209 in the retained file) only validates the contract, creates the stage directory and claim, and prints `scientific_child_started:false`. The whole 327-line protocol is retained. The original 178-byte IOPUB record contains exactly that preparation message.
7. The retained runner contains the separate real child creation at `_hepta_main` / subprocess.Popen; the source is retained to distinguish that operation from preparation. The proof concerns the original adapter invocation and its source-bound private preparation, not arbitrary unrelated actors or future runtime activity.

Consequently the original attempt has one local dispatch claim and one private preparation execution, eleven archive PUT attempts (ten returned, one remote outcome unknown), and zero calls to the scientific wrapper through this invocation. It must not be recorded as an executed failed training round. No model forward, backward, native kernel, QP or risk calculation was run by this investigation.

## Why repeated normal inspect displayed ReadTimeout

`Ledger.problem` (313–324) keeps the first error using `error_code=COALESCE(error_code,?)`. The first failure was the upload ReadTimeout. `_refresh` records subsequent exceptions separately, and `status` can return fresh `refresh_error` and `cloud_observation`.

The normal router's `safe_receipt` (source/hepta_compute_base.py, 555–585) retains error_code but does not retain refresh_error, cloud_observation or the full cloud receipt. Its live observe path therefore can display the same first error after a different later observation failure. The first post-upload refresh is positively recorded as FileNotFoundError. This does not by itself identify the error from every later refresh: phase recording deduplicates identical OBSERVED records, and the normal public projection omits the fresh field.

## One actual normal CPU600 stage observation

Executable: /home/qian-qi/.local/bin/hepta-colab-account
Arguments: sunfo manage stage-inspect --key hc-4eefc8bcf58d4aa6b3dbe20380d23bfcffadb13f --job-id 37ee64ab-a0e4-4269-945b-6591b93921e8

No --provision-key is used: the installed launcher permits that flag for manage bind, not manage stage-inspect. The stage command receives its original key explicitly and validates the stored provisioning/profile/job bindings itself.

H operation key: ndu-r381-joint-stage-inspect-readonly-282018-v1.
H job: 1a2cd48d022-13a23-5408.
This is one read-only control operation, with CPUQuota 100%, MemoryMax 536,870,912 bytes, nice 15, host timeout 300 seconds. These are observer-process limits, not changes to the original scientific profile.

The H terminal is exit 0, full, durable, untruncated, synced, with no capture errors; both stream EOFs and exact offsets were collected. Stdout is 2,527 bytes / f8f2867e586031c5ca18f59f019e0ca5c36daa329e988f008014bad48c459254. Stderr is empty.

| Original object | Actual single read |
| --- | --- |
| CPU600 stage claim | ABSENT_THIS_READ |
| CPU600 stage archive | ABSENT_THIS_READ |
| runner request | ABSENT_THIS_READ |
| runner status | READ_ERROR, requests.exceptions.ReadTimeout |

The observer correctly used current-contract-control-stage-cpu600-9356-v1, control identity c8864d627eccfd3edaf9a7d0dc0080c91ad43300e49d2eb769ac33e7c3cff2c2. The returned original-runner identity is 2943b413…, and the returned private protocol is CPU600 / 1c300b27…. The older base-directory observer with a hard-coded legacy private-input suffix was not executed.

The four entries count object GET attempts only. Normal identity/credential validation may involve its own standard requests; this report does not call four the total HTTP count.

The 77,754-byte original phase file's full hash and version are unchanged after this observer. The observer's own result explicitly states terminal_job_transition=false, resume_authorized=false, release_authorized=false, historical_nonexecution_inferred=false, and original_profile_reused=true. No raw credential/session-token files were read by the investigation.

## Recovery limits and next engineering work

The current ordinary run path does not retry an uncertain upload. The existing complete-stage continuation has no upload operation and requires an already complete original archive. Its current source additionally requires a profile with no resource_contract, so it does not admit this CPU600 job. No continuation was attempted.

The existing CPU600 close route must not be presumed compatible merely because of its command name. Its retained v1 contract fixes adapter 88cd82b7… and runner 80b94654…, whereas this job is 491247ea… / 2943b413…. Its original-source checks remain active in the current control IO. A versioned, reviewed source-family join would be required before using that close route for this job; no pin was weakened or changed here.

The current stage claim/archive absence readings do not establish complete runtime absence, historical PUT non-effect, or permission to overwrite/resubmit. Any future normal release or new request must first retain and qualify the original source-bound failure and obtain exact owned-resource evidence. An upload-resume implementation, if separately developed, must validate the actual retained prefix and original manifest under the same binding and specify idempotency of the uncertain eleventh PUT; the known local offset alone cannot settle its remote effect.

## Preservation and review scope

Every included original text is preserved byte-for-byte and individually pinned. Raw nanosecond integer text is preserved; comparisons of time/order used BigInt, not binary64 conversion. Original H tool terminal/stream responses, including their raw data bytes, are retained.

Complete relevant source files are included. Semantic review covered the dispatch/prepare/upload/error/refresh/observation call chains and the listed guards. Full source retention is not a claim that every unrelated function in the large router/runner files or the upstream SDK was semantically audited. Some current-control module bodies were read from the byte-identical base release; their exact hashes match the current manifest and the actual observer's returned control identity.

This bundle changes no runtime file, scientific result, ledger, registry, ordinary Git ref or requested scientific input. The only new remote operation in it is the single authorized normal read-only observer. Further source-only maintenance analysis remains separate.
