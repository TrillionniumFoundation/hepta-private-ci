# Frozen paired retained-scan task

This is a static handoff for one original Colab CPU invocation. The author has not run the fixture, paired benchmark, candidate, native code, or cloud task. The frozen single-stat delivery remains unchanged.

## Entry and collection

Submit `portable_retained_pair.py` as the Python source of one task in a new empty working directory. Use an external cloud timeout of **240 seconds**, no automatic retry, and an ordinary CPU allocation. The script uses only the Python standard library. Its two explicit child commands use the same real Python executable with `-I -S -B`.

Collect these four named artifacts even when the invocation fails:

1. `TASK_RESULT.json` — initially `UNKNOWN_RUNNING`; replaced by a terminal record when possible.
2. `TASK_TERMINAL.json` — immutable terminal record, if publication completed.
3. `EVIDENCE.tar` — created before source validation; complete or original partial archive.
4. `EVIDENCE_INDEX.json` — exact per-member byte counts and SHA-256 pins, if archive indexing completed.

Keep the original provider request, task identifier, stdout, stderr, timeout/exit state, artifact collection receipt, and runtime-release receipt. Do not execute again because the first invocation failed or was slow. A missing terminal record, unobserved child exit, partial trace, retention error, or provider timeout remains FAILED/UNKNOWN with its original evidence.

The archive is built from a fixed filename whitelist with regular-file, link-count, identity, size and no-symlink checks. It includes the exact submitted portable source, the benchmark child, five frozen sources and manifest, named fixture JSON records, both child process records/logs, paired trace/pins, and every existing named benchmark payload. It never enumerates or opens `fixture_out/fixtures`, whose deliberate FIFO and links must remain outside collection. Do not ask a collector to recursively read the working directory.

## Fixed work and order

The first new child runs the frozen 16-case adversarial fixture exactly once. Both accepted and rejected cases must match their declared outcomes: 8 accepts and 8 rejects. Only after a successful original child exit and verified fixture result may the second child start.

The second new child creates three independent directories. Each grows from 1 to 1024 files. File `leaf.NNNN.bin` is exactly `step.to_bytes(8, "big") * 4`, or 32 bytes, written create-only and file-fsynced, then read back against its exact hash. At every step, both versions scan the same stable tree. The original runs first if and only if `(replicate + step - 1) % 2 == 0`; replicate indices are 0, 1 and 2. Both results must equal `32 * step`, and each pair must agree. The full roster is **3072 files, 3072 pairs and 6144 scans**. It is never shortened, restarted, selectively filtered, or extended after observations.

Each scan has its original BEGIN/END row, source SHA, replicate/step/order, wall-clock interval and process-CPU interval. Scan errors include their observed cost in aggregate totals and remain in the journal. An interrupted scan with no END stays unknown, not zero. File readback, file fsync, source validation, and journal work are outside the individual scan clock samples but inside the observed child/task windows. The timed calls have no stat probes, fixture callbacks, monkeypatches, or payload reads. Journals are unbuffered and fsynced every 64 steps and in normal exception cleanup; power-loss durability between those boundaries is not claimed.

The fixture monkeypatches are confined to its first independent Python child. The parent never imports the fixture. The second child imports the exact frozen helper only for source verification/module loading and bounded payload readback; it never invokes the fixture's probe or case runner.

## Deadline and cost interpretation

The prior original 1024-scan measurement was 14.601588414 seconds of cumulative scan time and 20.751835921 seconds of task time. Charging both implementations the original cost and charging the measured non-scan remainder three times gives `6 * 14.601588414 + 3 * (20.751835921 - 14.601588414) = 106.060273005` seconds before the new fixture/retention overhead. This is a planning estimate, not a runtime guarantee, and does not justify shortening the fixed roster after execution.

One absolute monotonic clock sets a **150-second shared work deadline** and a **180-second internal completion budget**. The fixture additionally has its frozen 120-second work guard and an outer child deadline of at most 125 seconds, still within the shared 150 seconds. Both child processes have bounded parent waits. On timeout the parent signals only the new child process group, first TERM and then KILL, with at most two seconds per wait. No replacement child is created. Archive enumeration stops three seconds before the 180-second deadline so terminal publication has a reserve. A late child or late observed task is a failure. The external 240-second timeout is the final provider guard for an unresponsive interpreter or filesystem; ordinary Python deadline checks do not promise to interrupt an uninterruptible kernel I/O call.

The measured task window ends before final result publication/exit; those tail costs and provider startup require the original external receipt. Parent and child process-CPU intervals are reported separately. Whole-cgroup CPU, physical writes and RSS are `null`, not fabricated or replaced by logical byte counts. A complete archive and external exit receipt are required before treating a local PASS marker as a completed task.

This experiment establishes only stable-tree acceptance/rejection equivalence and paired metadata-scan cost on its actual Colab filesystem. It does not establish concurrent-mutation equivalence, an atomic filesystem snapshot, strict enumeration-error handling, a production runtime-owner identity, a native/model scientific result, a full-study budget, or formal 1200-second qualification. The optimization remains a constant-factor reduction in a full tree walk; cumulative growth work is still quadratic.

## Static provenance

The embedded frozen source manifest is `989ee64712568f96c5261d20689550476c70310a4df4b5a2893d9c752bc66e73`. Its delivery is `/workspace/scratch/fcf2ff80ef6d/retained_single_stat_20261225/delivery_v1/`, whose `DELIVERY.json` SHA is `3844c430393a2492cdc52f3d5b5c0e8d7d743f67d772b44eec406317cf1714c0`. The parent validates the exact five-entry closure before dispatch. Both children verify the original manifest and source bytes. The benchmark repeats source validation after the complete fixed roster.

`wrapper_body.py` and `benchmark_child.py` provide readable review copies of the logic embedded in the standalone portable source. `STATIC_REVIEW.json` records source hashes, AST/literal checks and size checks only. No static result substitutes for the original cloud invocation or its full evidence.
