# Citation binding and explicit unsupported conversion — PRETEST

The existing live Replay reader already serialized and hashed each actual
citation's ID, scope, kind, complete content hash, size and observed time. This
phase retains those exact metadata bytes and adds a read-only getter. It does
not expose citation bodies or event keys, alter the commitment framing, expand
Memory rights, create a source entry, or change the 16-grant scope limit.

Tool V3 proposals and their original transition histories retain the ordered
metadata bytes. Admission verifies the exact native tuple encoding, original
framed total citation digest, ordered Memory citation IDs, FileObservation kind,
scope, body SHA and body size for every member. The wrapper and all originals
remain owner data; the unchanged child receives only original public bodies
and public window descriptors. V1/V2 proposal serialization remains unchanged.

Explicit batch initialization from the actual authored root is supported at
this data boundary. Derived batch continuation is currently rejected: complete
body equality cannot replace the old Artifact's exact Memory/grant obligations.
No old 14-grant published leaf may be converted to one batch through this code.
The next phase must bind every inherited source row from the full original
proof to its corresponding complete manifest/Dataset/prior bytes, then require
those exact original grant/Memory/citation rows in the current live source cut.
Without that closed proof-carrying path, continuation remains unsupported.

No old source/grant renewal is inferred, and no expired lease is extended. A
new batch initialization is a new explicit owner transaction from the empty
authored root; it is not a relabeling of an existing derived native lineage.

This phase includes one added original-metadata assertion in the real Memory
Replay test plus two narrow data tests. None has run in this phase. The parent
must include `hepta-memory` together with `hepta-agentd` in the next frozen-source
gate. Native batch reception/withdrawal and the concrete 14+5 continuation
remain separate actual-owner gates. New child/tool/fit/forward/science counts: 0.
