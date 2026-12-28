# Arithmetic protocol representation correction

The first registered command, bound to source 9287b18, failed in json.loads
before constructing the case list or attempted/completed ledger. All nine
arithmetic cases were unattempted. Its source, full 1218-byte stderr, zero
stdout, process cost, and failed exit status remain in the separately
committed evidence/arithmetic-first-attempt-v1 package. No Memory, Cell,
HIA or native API call occurred.

The original PROTOCOL.json is retained byte-for-byte, including the missing
last object brace. The document writer also produced malformed plan FMT.json
and SOURCE_COMMIT.json metadata; these originals remain in the archive.
This is a serialization defect, not a numerical or model failure.

PROTOCOL_V2.json is exactly:

    original PROTOCOL.json bytes + b"}\n"

Its length is 6682 bytes and SHA-256 is
23aee71253e8008f97aa2b9ee6b7cf10f6ecd07b438de32cf7bb5844edb07ef8.
Static parsing verifies equality of the entire resulting object to the
original prepared PAYLOAD.json protocol object. All case IDs, numbers,
profiles, bounds, modes, acceptance obligations, and scope fields are
unchanged. The correction does not add an experiment or relax a condition.

The checker changes only its executable protocol path/digest and adds the
new file to its before/after source binding. The original malformed file
continues to be hashed as historical input. Every arithmetic function body
is byte-for-byte unchanged; an independent AST comparison is also retained.
The old checker remains in its original Git commits and failed-run source
snapshot. The old wrapper and its output directory must not be rerun.

A distinct prospective continuation will use the same ordered nine cases,
new source/command binding, and a fresh create-only output directory. Root
review must precede that execution. A later passing report cannot change
the first process's failed status or create a first-attempt case ledger.
This source correction itself runs only static parsing and byte/AST
comparison; arithmetic/model/native counts remain zero.
