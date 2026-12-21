# Fixed-protocol deterministic reproduction after workspace loss

The original local execution host went offline before the full study evidence archive
was published. This directory contains a new complete execution of the already sealed
regularization-v2 protocol, not a byte-identical restoration of the original generated
checkpoints or execution receipts, and not a new independent confirmation study.

The 141-file frozen source manifest exactly matches the original SHA256
5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331.
Those exact files were recovered from hepta-private-ci commit
83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a, with original publication identity
11ff7131961e1ced5de05c59c79c6e90e90f82e1 preserved in the manifest.
No protocol, seed, hyperparameter, arm, phase barrier, or source file was changed.
The four fit worker partitions are disjoint and cover all 24 registered cases.

The ROG recovery run uses Python 3.14.4 / NumPy 2.3.5 and one BLAS thread per
process. The previous local run used Python 3.12.16 / NumPy 2.3.5. Generated file
identities, phase timings, process identity, and last floating-point bits are therefore
not asserted identical to the original run. Original reported research results remain
historical evidence and are not overwritten by this recovery.

The complete ZIP retains every source, model, panel, prediction, numerical trace,
protocol, phase intent, barrier, phase result and seal produced by this execution,
plus its separate recovery driver, provenance, resource record and process logs.
ARCHIVE_MANIFEST.json identifies every archived input file by bytes and SHA256.
ARCHIVE_RESULT.json records the archive identity and a full extraction verification.
RECOVERY_RESULT.json separately records the additional reproduction wall and child CPU
cost. Initialization, transfer/tool latency and later packaging are outside its phase
wall total. This recovery does not execute HIA native inference or adoption.
