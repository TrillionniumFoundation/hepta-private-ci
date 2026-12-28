# Cold-query control execution, V1

The entry points are run_query_epochs.py (one outer process) and
verify_query_epochs.py (one qualification child). Both require an absolute new
output directory, the final SOURCES.json and its digest, the existing compiled
BUILD.json, and the exact pinned risk-source directory. The outer uses the
already reviewed exact-owned-PID executor from run_model_controls.py unchanged:
900 seconds for qualification, 45 seconds graceful cleanup, then its bounded
final kill/wait path. A signal or exit alone never establishes nested governed
use completion. No retry or suffix continuation is implemented here.

## Source closure and import order

The complete project source closure includes all 57 unchanged sources from
14256e7b573f4445fbb2aec12432a3c0af5563b4, every new epoch source actually imported,
the runner and readback modules, and the frozen protocols. SOURCES.json is
assembled by parsing imports without importing or executing the new modules.
The compiler's 228 original/builder/support sources, workspace, lockfile and
actual binary are retained in the package and checked before and after.

The risk import directory contains the exact two modules from
a73fdef1fe48b88b9affe115d74988acc121c34a. The qualifier verifies those bytes
before placing this directory on sys.path. The original outer executor may
continue to set PYTHONPATH to the repository only. Actual loaded project and
risk-module paths/bytes are checked after import and at completion. Runtime
assertion optimization must be zero. No extra import-time computation is
counted as a model invocation.

The two reviewed proof files and the original first failed / separate
continuation results have explicit byte bindings. The new work neither
reconstructs old private origins nor executes old cases. The original failed
suite retains that status even if these new controls pass.

## Exact scope of the nine controls

EPOCH_CONTROL_PROTOCOL_V2.json remains the scientific and budget authority.
There are exactly 11 successful initial-only Rust child paths if all nine
controls complete: 33 top-level computational API requests/returns and
11 actual raw predictions. Each query invokes the actual four-head artifact;
the host does not replace the Rust readout with a Python prediction.

Host work is an upper bound because the first passing registered stopping
checkpoint closes a context. The maximums are 628 owner slot invocations,
627 genuine host HCSN pair requests/returns and 469 complete state
publications. The batch owner computes its two slots sequentially. HIA calls,
new reference trajectories, Picard iterations, learned edits, ordinary
NeuronRuntime execute receipts and evaluator releases are all zero.

The reader distinguishes owner slots, owned worker method entries, instrumented
pair-function requests, actual forwarded original-function requests/returns,
original worker-file records, and complete state publications. Q07's original
old private response is not counted as a new pair. Q08 retains unresolved local
guard prefixes despite its actual synchronous pair having ended. Restoring the
observation shim cannot reset those guards or the poisoned owner.

Nine new isolated fixture ledgers are created before their respective new
control owners; ten unexecuted fixture reservations are charged, including
the one Q01 extension. Within each owner, queries keep the same ledger,
observer, source registries, global exposures and claims. Query operations
only observe the original SQLite ledger. Prefix continuity is not a
reservation, a statistical approval, external data rights or a production
lease.

## Failures, stopping and publication

Four registered pure cold-envelope boundary checks run once before Q01.
Their requested/returned counts and any partial results are retained even if
one fails. The three Q01 metadata refusals use original recorded updates and
perform no new Cell or Memory computation. No additional mathematical samples
are added by the runner.

Every control finishes by independently attempting cleanup/readback and
retaining primary errors. A failed case stops all later cases. The qualifier
distinguishes internally observed counts from fully matched original
prefixes; an unread or unmatched tail remains unknown. Q09 uses precisely
three real Event-coordinated threads, 10-second event waits, 10-second joins
and 3-second final cleanup joins per thread. An unjoined path writes a
standalone create-only unknown record without acquiring potentially occupied
shared locks or reading evolving owner/results. It cannot authorize retry.

Complete state/stop/transition observations are separate bounded files, not
one growing JSON control file. All control JSONs retain the 1 MiB limit.
Original streams have explicit record, line and byte limits. Source-before/
after checks, raw prefix readback, SQLite work, serialization/fsync and
shutdown contribute to the reported costs. Outer qualification-PID rusage
includes OS-accounted child work and must not be added to nested Rust rusage.

This remains a finite controlled fixed-artifact query-entry implementation.
It does not establish arbitrary context throughput, semantic learning,
distributed authority, useful-work rewards or neural organization growth.
