# Action-only accumulated statistics through the existing Cell update port

## Problem and change

The parent #7990 supplies validated action-only moments, merge and exact subset
subtraction. `CellHeadUpdateLearnerV1` still rebuilt moments from training rows,
so those accumulated statistics could not enter its existing proposal,
retention and replay path.

`new_for_action_only_statistics` closes that connection. It validates the full
parent, interpretation, scope and each admitted training row's complete content
commitment. It then uses the accumulated moments to solve the same action-only
ridge problem, cold-decodes the actual candidate and runs the existing retention
checks and exact success/failure replay. Private owner-produced feature batches
remain required. A withdrawn contribution must disappear from both the moments
and admitted row set.

The explicit `cell-head-action-only-onehot-statistics-update-v1` profile binds
the statistics digest and original training context. The existing per-row APIs,
digest tuple and arithmetic are unchanged. All outputs retain `DENY_ALL`.

## Actual native qualification

Public parent: `09940ea674207a7d9a37514f94b2d07f9fa63604` (#7990).

| Gate | Observed result |
|---|---|
| Complete Neuron package | **332 passed, 0 skipped** |
| Four added behavior tests | All four actually executed and passed |
| Original test command | `just test -p codex-hepta-neuron --offline --test-threads 2` |
| Test command wall time | 83.174213542 seconds, including compilation |
| Test execution summary | 27.371 seconds |
| Scoped fix | `just fix -p codex-hepta-neuron --offline`, exit 0 |
| Final formatting | `just fmt`, exit 0 |
| Tested versus final inputs | All **197** tracked inputs identical; no changes after tests |
| Whole bounded service | 155.527 seconds, including isolated copying and preparation |

The service was launched with CPUQuota=100%, MemoryMax=4G and RuntimeMaxSec=600.
These are resource limits for a qualification job, not a model training run or
a throughput benchmark. No tests or model executions followed the final fix
and formatting. Clippy retained one pre-existing type-complexity warning in
`runtime_bound_tests.rs`; it made no source changes.

The four new controls verify merged moments with an 85-term solve budget that
the old 145-term per-row path rejects; byte-exact candidates and replay;
changed/withdrawn row and context refusal; distinct proposal profiles; and
retention-failure replay without another fit or candidate exposure. With the
fixture's retention cost the proposal has 117 arithmetic terms. These counts
do not claim wall-time acceleration or independent task gains.

## Source and evidence identity

The isolated source was copied from an existing workstation checkout only after
all 184 files of the three local crates and 67 dependency/build input files were
checked against the public parent. Overlapping inventories plus the two new
files give 197 unique final inputs. The inherited checkout HEAD was
`60fc9f58e7eca8326488d06de2550551bd782576`; it is explicitly not represented as
the tested version. The complete pinned source scope and actual bytes determine
the qualification. Unrelated workspace packages are outside this claim.

`native-qualified.tar.gz` is the complete 38-member native evidence export,
including original command logs, input and final source inventories, the exact
input packet, all nine final modified files and per-member SHA-256 values.

SHA-256: `f0a957a28c7ce2dabb0311a1ab3de520ada651603ba66b6072983f8b21ba423d`.

`READBACK.json` records the root's full archive verification and exact source
synchronization. `READBACK_REVIEW.json` records the independent review. Native
code and the retained original runner bytes are not reformatted after execution.
The 91,135-byte archive is an ordinary Git blob, not a claimed external artifact.

## Preserved preparation failures

An initial shallow source checkout timed out before compilation. A later
large-stdin launch returned unknown; independent readback found no unit, job
directory or task output. It is not counted as an execution. The successful
attempt used two separately verified files and one short, bounded launch. See
`PREPARATION.json` and `REMOTE_JOB.json`; no unknown training job was replayed.

## Remaining boundary

The earlier encoding, accumulation, merge/subtraction and constructor hashing
are outside proposal arithmetic budgets and must remain in the host's total
cost accounting. This change avoids re-accumulating Gram/RHS during proposal;
it does not make the earlier work free.

This is an in-process update-port connection for the same immutable parent.
It adds no durable training owner, cross-generation rebase, source enrollment,
user authorization, cross-user usefulness, learned topology, deployment,
adoption, payment or consensus work. Those original acceptance conditions remain
separate. This branch is a normal reviewed child of #7990 and does not activate
the feature in a production daemon.
