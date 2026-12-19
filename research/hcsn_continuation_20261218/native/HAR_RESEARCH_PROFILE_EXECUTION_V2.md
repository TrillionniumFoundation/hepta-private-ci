# HAR official research profile execution V2

The first V1 seed failed during the official dataset download, before the scientific entry started. Its retained traceback is `OSError: [Errno 27] File too large`. The 61,005,872-byte ZIP exceeds the old route's default 33,554,432-byte per-file contract. The original provider submission count is one, all artifacts were collected, and the task-owned runtime was released. This failure remains a separately charged preparation attempt: wrapper 4.161392728 seconds, plan-to-release 368.300290 seconds, and allocation-intent-to-release 124.825428 seconds. The provider spans include controller reconciliation and collection gaps. No task accuracy was measured. The other two V1 seed requests were not planned or executed.

## Official supported selector

The installed account manager advertises `manage create --resource-profile research-3600s-128m-v1`; the live read-only readiness response also advertises this profile. It is a closed contract with maximum supported wall time 3,600 seconds, per-file/artifact limit 134,217,728 bytes, and output-log budget 8,388,608 bytes. Its canonical contract SHA256 is `9f75cbf3fc26a1b8f99e79fd89c6446f5d021cd4e94cfc6bcab66dcbc9143eb3`.

V2 selects that existing contract for a new task-owned runtime through the official account manager. **Every actual scientific submission remains limited to 600 seconds, with a shared preparation-plus-science budget of 480 seconds.** Artifacts and logs collected for each seed remain capped at 10 MiB; the wrapper archive remains capped at 9 MiB. No existing runtime, global profile, installed launcher, or scientific resource limit is edited.

The generic `hepta-compute` command does not expose this selector. Its Colab validator rejects explicit input references and private-input manifests. The official Kaggle private-input route accepts at most 32 files, 64 MiB total, and a 128-KiB manifest; the frozen 43,466,769-byte NPZ fits that contract, but no upload or mount was performed. The supported Colab selector preserves the original download-and-prepare procedure without rewriting it or splitting dataset files.

## Frozen science

All three scientific Python wrappers remain byte-for-byte those published at commit `3e03a4b59997ac229d42e29b9a7ba908d9377c21`. Numerical modules, protocols, data URLs, data and array hashes, subject splits, normalization, model order, seeds, and training budgets remain unchanged. The shared qualification summary SHA256 remains `e87a4fa17f66fc1183bb1ddab5d5c2782de8377eceafab2b50d63fdc8aa99526`. Archives retain their original scientific v1 names inside separate V2 output directories.

| Seed | New provisioning and submission key | Unchanged source SHA256 |
| --- | --- | --- |
| 20261218 | `hcsn-har-20261218-research-v2` | `440ffb09f9a97e1625bc0e94a7bd3102c69d84875ff22ccbf8bd2483ed08d824` |
| 20261219 | `hcsn-har-20261219-research-v2` | `9694173a9fd54e723055940adcb89e0f94bf573f700fb0336bc2a685840c9e9b` |
| 20261220 | `hcsn-har-20261220-research-v2` | `4b2c57a92c8d7a03d34f0f2a2d9cf9dad0d0e4ac257b598000d2b4b358278fcf` |

## Execution and evidence gates

`research_profile_control.py` is a pure command builder and receipt verifier. It launches no process. After publication and static review, the agent dispatches its exact argument vectors through configured HeptaRuntime process tools.

1. Verify staged source bytes and live readiness/selection for the previously qualified configured account. The account template in the preparation JSON is a placeholder, never a credential or an override.
2. Create the new key with the closed research selector. Require an actual T4 standard GPU, task-owned runtime, one allocation, and the exact resource contract. Do not accept an unrelated existing assignment as owned.
3. Bind with `--provision-key KEY manage bind --key KEY`. The official launcher derives a create-only task profile. Verify the bound resource-contract hash and a single owned kernel.
4. Submit the exact source under its unique submission key with `--wall-seconds 600` and the two declared artifacts. Inspect that original key to verify code SHA, runner SHA, profile hash, artifact list, and actual wall-time intent before running it.
5. Observe the original adapter job. Preserve unknown and failed controller states. Resolve uncertainty with official inspect/status/reconcile and original identities; do not create another scientific key or repeat a scientific run.
6. After the original job is terminal and stopped, fetch artifacts and read complete logs through the official adapter. Verify actual bytes against the terminal manifest, then release only this task-owned runtime. Require `released` and one release submission. Retain failed or partial scientific results.
7. Independently verify archive contents and numerical outputs. The helper's local verified-collection result is a receipt-based integrity assertion, not an invented generic-router `COLLECTED` response or a scientific-success claim.

Exact installed source hashes and observed constraints are in `HAR_RUNTIME_INPUT_RESOURCE_CONTRACTS.json`; the official closed profile definitions are in `HAR_RESOURCE_PROFILE_DEFINITIONS.json`. `HAR_RESEARCH_PROFILE_DISPATCH_V2.json` binds the three command templates, unchanged scientific hashes, and resource contract. No new runtime was allocated while preparing these files.
