# Complete kinetic cold capsule: source only

The new schema saves all origin and current arrays, the full consumed input
history, the original three provenance documents, complete clock/axis/parameter
metadata, the exact source manifest and every shape/dtype/raw-byte digest.
Checksums bind retained data; they never replace the data or grant CURRENT.
This is a state-only mechanical capsule: `new_full_head` is explicitly null.
The later fitted 226-head must use its own complete component and cannot be
silently inferred from the preserved legacy 26-head.

Save uses a new directory and exclusive files, reads back complete members and
the manifest, and fsyncs files and directory. The actual readback receipt is
captured before final directory/source checks, so a later failure cannot erase
which bytes were written. An existing target directory receives no writes.

Each `ColdReader` can attempt restore once, including failed attempts. It requires
the exact external research receipt, source manifest and full original cut. It
constructs the actual operator without advancing a prefix, verifies all saved
static arrays bit for bit, and restores only complete fast/eligibility/slow and
history values. Same physical tick with different coordinate/clock/axis identity
is rejected. Original-source and changed-code profiles are not interchanged.

Only AST parsing has run. No state save/restore, numerical module import, NPZ
decode, forward, fit or cold-process model call has occurred in this stage.
The explicit future runtime gate will include mutation/clock/coordinate/one-shot
negative cases and actual cold continuation, with all measured costs retained.
