# One-shot exact-waterfill runner specification v1

Authoring status: source and static review only. Do not execute this runner in this task. The original eight source/spec/test files and SOURCE_FREEZE.json remain byte-for-byte unchanged; their prior tests_executed=False statement remains historical.

## Future entry point and single attempt

After root review and publication, invoke:
```text
python -I -B run_waterfill_once.py --output /absolute/new/output_directory --freeze-sha256 <RUNNER_SOURCE_FREEZE.json SHA256>
```
The output directory must be absolute, absent and outside the source directory. One invocation starts one worker and one original six-group unittest suite, without warmup or retry. Every output file is create-only. Existing output directories, worker-start markers, or result files are refusals. A timeout is preserved and never retried automatically. This does not prevent an explicitly authorized future attempt in a different directory; such an attempt would be separately recorded.

The supervisor and worker each check the expected appended-freeze hash, its exact required path set, every required file's bytes/hash, and the original SOURCE_FREEZE.json hash 1e7945fd66c0f3e7ab0bba68f7779c30b7498b7e83fef8e60786cbafb692c203 and seven entries. Source is loaded from explicit pinned file paths. The worker refuses preloaded modules with the delivered names. The suite must contain exactly the original six named methods. No fixture, assertion, mathematical input or old file is changed.

## Instrumented calls and origins

The audit layer wraps:
- producer.solve_row, producer.probability_step, producer._solve and producer.to_record;
- producer.WaterfillError.to_record, inherited by BudgetError;
- verifier.verify_row, verifier.verify_step and verifier.row_check;
- verifier.VerificationError.to_record.

Every invocation receives a monotonically increasing call ID, parent ID and test ID. Origin distinguishes calls made by tests from extra calls made by the audit layer to retain an exception's original to_record() record. Nested core row solves and row checks are counted explicitly; adding outer and inner counts is not a count of independent mathematical updates.

Counters distinguish attempts, original function invocations, original returns, original raises, returns delivered by the wrapper, nested invocations, and evidence failures. Refused inputs and expected BudgetError cases remain in the call ledger. They are not removed because the enclosing unittest passes.

## Ordering and evidence failure behavior

Before entering a wrapped function, fsync a begin event. Immediately after its original return or exception, fsync a minimal terminal event and update its outcome counts. Only then serialize and persist the returned value or original refusal record. The success event therefore exists before any result serialization can fail.

Returned results use an audit-only JSON encoding: Fraction is represented by a tagged exact numerator/denominator pair; tuples become lists. This encoding does not call the producer to_record API or rerun a solver. The original test's own to_record calls remain separately instrumented. Every completed result capture has its file size, hash, serialization wall/CPU interval and storage wall/CPU interval.

For an exception, preserve type, message and full traceback, and invoke its original to_record interface through the wrapper with origin=audit_refusal_capture when supported. The same exception is re-raised when evidence capture succeeds. Failure to serialize, persist or retain a refusal is a distinct audit fault; it never converts an already executed original return into an unexecuted operation or a successful test. Stop issuing new numerical calls after an audit fault. Preserve partial result files and attempt emergency stderr/file records. A disk loss or abrupt process death can leave a begin without a terminal event; report it as incomplete/unknown, not zero work or success.

Audit instrumentation changes measured timings and adds exception-record calls. Per-call original-function intervals are inclusive of nested audit work. Do not sum nested intervals as independent execution cost. Serialization/storage intervals are separately accumulated; full worker/subprocess observations include them.

## Fixed resource and accounting scope

The supervisor hard wall timeout is 180 seconds. The worker sets 120 seconds CPU, 512 MiB address-space and 16 MiB per-file limits. Managed journal/results have a 32 MiB budget, each result capture is capped at 8 MiB, and the emergency log has a 64 KiB allowance; at most 20000 audited invocations. Output filesystem preflight requires at least 64 MiB available. Linux resource/RSS accounting is required; unsupported platforms are refused. These are runner limits, not changes to the original numerical profile. The emergency allowance is an accounting reserve, not a guarantee against physical disk loss.

Record supervisor-observed complete child wall time and child user/system CPU, worker and supervisor RSS separately, worker startup/stdlib imports, source checks, audit/producer/verifier/test imports, suite execution, every result serialization and storage interval, and finalization boundaries. Failed source/import/suite phases retain their intervals. Worker totals end before their own final receipt persistence; the supervisor's child observation covers complete worker exit. Launcher measurements begin after its first time import; interpreter startup outside that launcher boundary is not claimed as measured. Launcher CPU consumed while waiting for the child is separately named and is never reported as child CPU.

Capture stdout, stderr, full unittest text and all six test statuses. A run passes only if all six complete with no skipped/expected-failure cases and no audit faults. Nonzero exit, timeout, signal, refusal or incomplete worker evidence remains visible. Preserve all numerical attempts, including expected negative controls and calls completed before a later serialization failure.

No quality dataset, model score, Gaussian encoder/gates, neural BP, model-selection run, native consumer or payment is involved. Execution counts are not usefulness or consensus credit; additional credit is zero. Producer and verifier share the standard-library Fraction infrastructure. Record the interpreter/platform and Fraction source identity as observed runtime information, not as independent infrastructure or physical-execution authentication.

## Static theory alignment

The pinned mathematical document is:
https://github.com/TrillionniumFoundation/hepta-papers/blob/477a6b0c262c86f5e85c5b5bf52ac3ca3919c904/research/pft_fbsde_hepta/shared_gaussian_field_20270102/PROBABILITY_FIELD_GLOBAL_CONVERGENCE_ZH.md
Git blob: a425b17d91e45a7832207faa4c496a685f434b95.

Its row a/ell/KKT construction matches the frozen numerical primitive. The paper enumerates free thresholds in descending order; the producer fixes floor thresholds in ascending order. Both characterize the same unique positive multiplier through exact KKT, including ties.

The paper's global result additionally requires fixed positive active gates, exact responsibilities from the current parent, fixed c/delta and exact steps. The six supplied tests do not construct responsibilities or a complete iteration, so passing them would verify only the declared finite row primitive and controls. Zero-count preservation is a defensive API case outside the positive-active-row part of that theorem. A budget refusal or held parent does not inherit the theorem's convergence conclusion. No new mathematical proof or model claim is introduced by the runner.

