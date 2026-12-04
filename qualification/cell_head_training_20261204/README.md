# Durable original Cell head-training attempt

This slice adds a bounded durable owner for one actual per-row action-only head
update on published PR 8000, commit `3a001eaa79bdfc149d42afbd3120a327c80a1939`,
tree `f0d4b5c78263793decb0d66acf9c562afc70679b`. All 385 native package tests passed;
required scoped fix and format changed no source afterwards.

## What now survives restart

`CellHeadTrainingJournalV1` records the complete original request and budget,
ordinary parent artifact, actual action binding and source/target interpretation,
canonical training and retention observations, and separate source-use and
model-update owner readbacks before issuing a live permit. That non-cloneable
permit rechecks both original owners, invokes the real learner once, and records
the exact original attempt plus canonical ordinary candidate bytes. NoUpdate and
real numerical/retention errors are retained too.

The state transition is Empty → AdmittedUnknown → Completed. A cold owner reads
the original file and independent witness. It does not reconstruct private
Encoder batches, issue the original permit, or automatically refit an unknown
attempt. Complete lost-ack frames remain recoverable; acknowledged rollback is
rejected before any partial-tail repair. A new explicit bounded attempt remains
possible under current authority and a new identity. All outputs remain
`DENY_ALL`; repeated row use does not earn automatic new useful-work credit.

The candidate artifact is reconstructed by the existing
`CellHeadArtifactV1::from_bytes` codec. Exact byte equality, request and parent
binding, actual changed parameter mask, generation, and frozen value,
uncertainty and abstention channels are checked. The existing request encoding,
numerical objective and dataset identity are unchanged.

## Fresh native observations

| Stage | Observed outcome |
|---|---|
| Full base preparation | Recomputed Git tree exactly equals published PR 8000 |
| First original `just test` | Compile errors in new imports/decoder/test macro scope; 13.806 s, no tests executed |
| Second original `just test` | 384 passed / 1 failed / 0 skipped; 13.293 s test execution, 46.066 s command |
| Corrected final original `just test` | 385 passed / 0 failed / 0 skipped; 13.457 s test execution, 32.572 s command |
| `just fix -p codex-hepta-neuron --locked --offline` | Exit zero, 20.178 s, all source unchanged |
| `just fmt --base HEAD` | Exit zero, 0.614 s, all source unchanged |
| Full passing-test/fix/format source inventories | All 11,686 entries identical |
| Final scope/whitespace verification | Exactly 14 source paths; diff check passed |

The first compilation required explicit imports after extracting the existing
request encoder, a seven-element decoder tuple matching the existing wire
encoding, and explicit child-test assertion imports. These failures and their
exact input snapshots remain in the evidence.

The second failure was a fixture mistake: the existing fitter rejects an update
exceeding a zero parameter-delta limit; it does not clip the update to zero. The
fixture now uses a parent already exactly predicting the original observed
one-hot actions for genuine NoUpdate. The original inconsistent zero-delta case
is retained as an explicit fitter-refusal subcase. Production code did not change
between the second and final test runs. Final fix/format retained one nonblocking
test-only `drop_non_drop` warning for explicitly dropping the permit to end its
borrow; no warning-free or whole-workspace claim is made.

One of the ten registered functions is the child-process entry point. Its normal
package invocation returns without running a crash scenario; the parent test
invokes it in two actual subprocesses and checks both explicit exit boundaries.
The reported 385 count is the original test runner count, not 385 independent
learning experiments.

Ten new registered functions cover exact cold ordinary-artifact evaluation, NoUpdate, actual
fitter and retention refusal, independent source/update denial, withdrawn and
changed policy revisions, misbound original-owner observations, budget
preflight, original file/witness lock exclusion, lost acknowledgements at both
frames, rollback, and partial tails. A real subprocess exits without unwinding
after admission and after completion; its parent reopens the actual files and
witness and compares the original completion and artifact bytes exactly.

The source fixture uses six committed operations through the original Cell
prepare/infer/decide/commit APIs, then `witnessed_history` and the real activation
identity Encoder. Its model responses and authorization administration are
controlled fixtures. Original observed actions become one-hot action targets;
no value target is manufactured. These are ownership-composition tests, not a
provider-data experiment or independent transfer benchmark.

The process quota was one CPU and 4 GiB RAM, with two compiler/test workers
inside that quota. Rust 1.96.0 and cargo-nextest 0.9.137 are pinned in the receipts.
An independent 117,959,450-byte copy of the idle previous Neuron target reused
compiled artifacts without hard links or writes to the original cache. No GPU
or background training loop ran. No tests were rerun after final fix/format.

An initial source copy carried one Git-ignored prior nextest report. The full
base-tree check rejected it before compilation. The report, failed preparation
and operator readback are preserved; only the new disposable source copy was
repaired. Frozen prior source/evidence and other agents' work were untouched.

## Boundaries still open

The generic authorization interface is a trusted host dependency. Production
Memory Replay permission and model-update admission remain distinct; the former
does not supply the latter. This slice supplies no production adapter, no
artifact registry/adoption bridge and no payment authority. A caller cannot
submit a boolean or saved unsigned receipt as permission. The captured
`native.terminal` source scope cannot be broadened into training scope.

This profile requires the current source frontier to equal the frozen requested
frontier and the two readbacks to remain exactly equal until execution. A harmless
advance can therefore refuse the original permit. The two owners' reads are not
an atomic revocation transaction. A completed fit remains a historical fact;
future artifact use still requires current withdrawal/adoption checks.

File locks and the independent witness protect cooperating access to the
original file. The host must route an attempt to its original unique objects;
copied files, rewound witnesses or chosen replacement owners do not establish
distributed exactly-once behavior. The journal has two frames, each bounded to
8 MiB, under the existing row/head/solver limits. Its durable observations are
not deserializable feature capabilities. Construction and journal work remain
outside the learner's numerical receipt and require separate host accounting.

`DESIGN.md` gives exact contracts, existing production API boundaries and the
three reviewable implementation layers. `SOURCE.json` contains the 14 final
source hashes. `source.diff` is against the actual published parent.
`native_summary.json` and the full evidence archive retain all failed/passing
inputs, raw logs, operator process readbacks, candidate source and runners.
Archive size: 554,628 bytes. Archive SHA256:
`8f7621fcbf4f1c5ae85ee6fcede022e41a3b960f96e1af000acf3cec490e8834`.
No learned-circuit advantage, BP replacement, global positive transfer,
post-publication CI success or foundation-model closure is inferred here.
