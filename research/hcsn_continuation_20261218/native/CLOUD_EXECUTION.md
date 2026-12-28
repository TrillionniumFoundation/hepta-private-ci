# Official Colab execution and collection contract

This is preparation for subsequent frozen tasks. It does not authorize or
create a new allocation. The coordinator supplies the exact source path,
SHA256, published Git commit, artifact names, and scientific protocol before
the next plan or execution.

## Qualified limits

These limits were read from the installed official runtime and exercised by
the completed causal-network v2 run. The retained launcher SHA256 is
`9657640df4b870bbecf9973f9d1c314ae1fe61b131ac0f718e8fbb61d2d1c26a`.
The original evidence is `cloud_readiness.json`, `cloud_plan_rejection_v1.json`,
and `cloud_collection_v2.json`.

| Item | Contract used here |
| --- | --- |
| Python source | One file, at most 262,144 bytes |
| Sidecar source files | No sidecars in the qualified path; embed frozen modules/constants |
| Artifact names | At most 32 unique relative POSIX paths under the task work directory |
| Automatic logs | stdout and stderr |
| Colab accelerator | T4 |
| Allocation wall cap | 600 seconds; an 1,800-second request was rejected before allocation |
| Source budget | Explicitly less than allocation cap; v2 used 480 seconds |
| Collection budget | 10,485,760 bytes was successfully exercised; helpers conservatively cap at this value |
| Operator execute timeout | v2 used 900 seconds to include control-plane overhead; this does not change the 600-second allocation cap |

Source-size and artifact-count limits are documented contracts; the previous
successful source was 54,272 bytes and returned two scientific artifacts.
The 10 MiB collection figure is the qualified request budget, not a claimed
platform maximum. A failed read-only CLI-help refresh is recorded separately;
it does not invalidate the successful run or establish newer limits.

The later HAR runner downloads public data directly from the official UCI
URL and validates frozen archive/member hashes. The 43.47 MB dataset package
is neither embedded in source nor declared as a result artifact. Model
results, split/statistic identities, predictions, timing arrays, and compact
checkpoints must be budgeted explicitly before submission.

## Reusable helpers

`cloud_control.py` performs no process execution and no network calls:

- `freeze(...)` checks source bytes against the coordinator's full SHA256,
  requires a full Git commit, and fixes the request identity, artifacts,
  wall cap, and collection budget. The coordinator verifies that the cited
  commit actually contains the frozen source before dispatch.
- `official_commands(...)` returns explicit argv for `plan`, `execute`,
  `inspect`, and `collect`, all bound to one cloud request ID.
- `validate_request_identity(...)` checks the router's scientific intent,
  code hash, requested artifacts, and single-submission evidence.
- `concise_lifecycle(...)` creates a whitelisted public receipt without
  account aliases, account identity hashes, endpoints, kernel IDs, or sessions.
- `verify_collection(...)` checks the collected state, stopped scientific
  process, task-owned release, expected artifact set, and actual copied bytes.

The helpers keep the embedded scientific payload SHA256 distinct from the
provider's generated execution payload SHA256. These were different in the
observed v2 run. The complete source SHA256 binds the scientific program;
task-specific validators separately check embedded protocol/oracle identity.

`check_cloud_control.py` qualifies the helpers entirely offline against a
projection of the original v2 router result and the already saved JSON/NPZ.
It checks seven rejection paths covering identity mismatch, scientific
resubmission, incomplete collection, missing release, and artifact mismatch.
`cloud_control_checks.json` records the successful result. No old science
or remote command is repeated by those checks.

## Dispatch and collection sequence

1. Freeze the source and protocol, publish them, and retain the Git commit.
   Stage exact bytes through the configured operator process API and verify
   the staged SHA256. No credential or account configuration is accessed.
2. Run the official `plan` with a new task-specific cloud request ID and the
   frozen source, then check its returned identity and acceptance. Rejection
   is recorded; it is not converted into an automatic smaller or different
   scientific experiment.
3. Run official `execute` once for that same request ID. Retain the operator
   job ID, original request digest, idempotency key, and controller receipt.
   Keep the source's own deadline and atomic partial scientific artifacts.
4. Inspect the original request as needed. Read operator logs using their
   independent byte cursors; an EOF applies to currently available output
   and is not itself a process terminal state.
5. Collect the same request with the frozen byte budget. The official
   collector verifies terminal identity, retrieves artifact hashes/bytes,
   and releases the runtime owned by that task.
6. Copy only declared artifacts and logs. For binary reads, pin the first
   immutable version, follow 64 KiB chunk cursors, and verify the final full
   size and SHA256. Preserve raw JSON/NPZ before scientific interpretation.
7. Record the router terminal state, one scientific submission, stopped cloud
   execution, task-owned release, artifact identities, and the independent
   scientific validator result as separate facts. Collection success alone
   is not an accuracy, gradient, or speed result.

## Recovering an unobserved controller

The cloud request ID and operator process job ID are distinct identities.
Transport loss never justifies a new scientific request or a replay under a
different operator idempotency key.

Reconcile the original operator job and inspect the original cloud request.
If an original `launch_unknown` controller has no workload artifacts, the
official `process_retire_unobserved` operation can fence its future launch
using the exact original request digest. This explicitly preserves unknown
historical effects; it does not prove the earlier command never ran.

If inspection confirms `COLLECTED`, retrieve the existing collected outputs.
If it confirms a terminal scientific process with collection still pending,
and the uncertain old collection controller has been reconciled/fenced,
resume official collection for the same cloud request ID. Retain both
controller identities and their uncertainty history. If science is still
running or identity remains unresolved, inspect/wait rather than submit
again. No helper automates this decision or changes global runtime state.
