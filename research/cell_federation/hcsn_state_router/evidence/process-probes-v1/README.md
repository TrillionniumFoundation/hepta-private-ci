# Real two-process circuit: separately attributed main and fault continuation

## Outcomes and sources

| Recorded outcome | Source | Actual new native scalar returns |
| --- | --- | ---: |
| Original main child passed; original outer suite failed | `7ffa72b513ad05dc38b872f08d0aab4eba1fbf08` | 512 |
| Prospective missing/duplicate/timeout continuation passed | `9bad550b1021d807ef2a6c30f0e4b9e15a017643` | 6 |

The original suite still has exit code 1 and its original
`SUITE_FAILURE.json`. Its main was never rerun. The 512 old main returns and
6 new fault-probe returns give 518 recorded returns under these two separate
sources/outcomes. This is not a retroactively successful original suite.

The first-run evidence remains unchanged in
`../process-first-run-v1/PROCESS_FIRST_RUN_EVIDENCE.zip`, evidence commit
`f8e0f73a71cf2e81959055098edefb51d09817d4`. Its 372-member archive SHA256 is
`d6ad22f4316f12ff27baa92837dfaba31a060e365fb50bf033c2c3bff0d7a6f6`.

## Narrow correction and prospective continuation

The old outer inspector compared the 1,170-byte shard index to the digest
of the 631,847-byte complete semantic object. Source
`6689527b070744aaa79f9e54c3fd669643c49037` derives the latter with
`encoded(logical)` and retains both sizes/digests separately. Actual-data
controls reproduce the old refusal, accept the complete original object,
and reject a changed terminal word even with internally valid new shards.
Those three controls made no new native, Cell, exponential, or worker call.

The remaining three probes were registered in
`bccd66266be6f8a0df7bfeb2c7da01705e3477d5` with the original ordering,
thresholds and six-call limit. The new executing package has 70 source files.
Exactly 63 original files are byte-identical, including all 44 baseline
mathematical/reference files and the worker, pool, owner, wire and qualifier.
The one changed original file is the corrected outer inspector. Six added
files supply the correction controls/note and continuation protocol,
documentation, orchestrator and controls. Four additional data/stopping
controls passed, including actual original-main/63-file binding and rejection
of a changed owner byte. These controls also ran no Cell/native/worker work.

## Actual three-probe results

| Probe | Worker scalar returns | Observed refusal | Owner publications | Complete child and log wall time |
| --- | --- | --- | ---: | ---: |
| missing | 2 / 0 | `process_EOF_before_response` | 0 | 1,468,994,662 ns |
| duplicate | 2 / 0 | `process_envelope_identity` | 0 | 1,419,341,995 ns |
| timeout | 2 / 0 | `process_response_timeout` | 0 | 1,770,466,533 ns |

All three preserve the exact old state, clock, active version, pending version
and history; only the poison flag changes. A subsequent advance is refused.
The first worker's genuine result precedes each injected second-slot fault.
The duplicate probe actually replays the first slot's response on the second
slot. The missing and timeout streams remain distinct in the original logs.

Each worker-0 prefix has 6 records and 3,730 bytes, containing two real scalar
requests and returns. Each worker-1 prefix has 2 records and 1,181 bytes,
containing only its header and terminal record. Six actual worker processes
and three actual case processes are retained. No main/reference/Picard rerun
or new independent host integer check occurred.

Two host router/mixer preparations still occur per probe before dispatch,
and each fresh owner constructs four existing physical profiles. These setup
and routing computations are covered by the measured phases; zero new
independent checks does not mean zero host computation.

## Complete evidence and costs

`PROCESS_PROBE_EVIDENCE.zip` binds every member in `MANIFEST.json`.
It contains the new source/control/protocol directories, exact job commands
and durable raw outputs, frozen 70-file package, preparation and transfer
receipts, and the complete Linux execution bundle. It also includes both root
review directories. The first-root-review directory retains its four original
commands, status/stdout/stderr files, including both failed helper reads.
The original first-run archive has not been modified.

The nested Linux archive is
`session/state-router-process-probes-v1/linux/PROCESS_PROBE_EXECUTION.zip`,
16,691,400 bytes, 169 members, SHA256
`2eee780af27585db6c1db59e38e2ff7b351f584b96b6381434a1bbe6e24de0b7`.
It includes both unchanged input archives, the original failed suite/main,
all new case reports, complete parent and IPC journals, every worker command
and response stream, and all six native prefixes. A separate data-only audit
read every raw record and both slot streams, checked all source bindings and
the failure-state projection, and executed no new Cell/native call.

The continuation wall time before final publication was 5,075,582,171 ns.
Its wrapper CPU was 413,335,113 ns; reaped child user/system CPU was
4.663760 / 0.334261 seconds. Per-case, per-worker, router, cache, IPC retention,
readback, source validation and artifact costs remain in the receipt/raw
reports. Nested scopes overlap and are not independent costs to add.

The first Linux preparation completed source and old-main readback but its
platform metadata helper attempted a prohibited subprocess. That failed
`PREPARED.json` and traceback remain unchanged. A separate finalizer used
`os.uname`, reread the saved successful data-readback result, and published
`PREPARED_FINAL.json`. It did not rerun that old-main readback or change the
frozen package. The three native probes started only after final root binding.

## Scope

The old main observed natural work-interval overlap in 128 of 128 batches.
It compared all 388 semantic entries through 67 explicit full-version
identities and made 256 independent host checks. These are reused original
results, not new continuation measurements.

Intervals include durable native-prefix writes. They do not establish
native-instruction overlap, CPU/training speedup, or useful semantic learning.
The router/mixer remain host Python; the existing renewal ELF is reused.
Bias edits are prescribed function-version edits. Neither this finite circuit
nor these fault controls establish learned foundation-model weights,
unbounded cell growth, or autonomous semantic organization.
