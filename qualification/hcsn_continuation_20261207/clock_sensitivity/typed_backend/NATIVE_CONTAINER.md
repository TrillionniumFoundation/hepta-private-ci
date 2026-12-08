# A complete capsule as one pinned Artifact payload

`CellCapsuleCheckpointV1::to_bytes` and `from_bytes` retain the six complete
original files: contract, numerical NPZ, manifest, external integrity anchor,
raw array index and raw array bytes. The `HPCAPS01` header carries six checked
big-endian lengths; bounds, exact coverage and the expected whole-payload SHA
are checked before reconstruction through the existing carrier validators.
There is no pickle, reduced state vector or digest-only replacement.

The actual 32-array fixture round-trips as an equal complete checkpoint.
Wrong payload digest, truncated but rehashed bytes and an oversized declared
component are rejected. This carrier grants no CURRENT, operation dispatch,
Dataset provenance or adoption. The actual Artifact owner must supply its
pinned payload; the next source consumer must preserve the real Memory and
Artifact pre/post checks and the separate durable operation fence.

Neuron gate `1a2549f8ac0-e37d-1b25d`: 453/453 tests passed, 19.4901445231 s
including compilation, 7.962 s reported by the test runner. Scoped fix
`1a254a260c1-e37d-1b287`: exit 0, 15.6798835311 s, four pre-existing warnings.
The joint agentd gate then passed with this source frozen, and parent-owned
job `1a254abcb73-e37d-1b316` completed agentd fix and shared formatting with
both exit codes zero. Tests were not repeated after fix/format.

Final SHA-256:

| File | SHA-256 |
|---|---|
| `src/lib.rs` | `44ab4993665fed2937705949fa5ea37484fa6a2a98d0ef92da73a220dd7e329d` |
| `src/cell_capsule_container.rs` | `d83e7def66af764c231fb394e5903f7540055836e528da159c39a9287edf7b7f` |
| `tests/cell_capsule_container.rs` | `f8d943221286815f11e47a72db06a428887da758bfa07fd9182e1035a08e221e` |

Pre-format source bytes and source/test/fix receipts are retained alongside
the final source. This phase adds zero model continuation steps and zero fits;
the separate real cold bridge remains the numerical execution evidence.
