# Restore the original Fleet schema resources

This increment restores two exact repository blobs required by the retained
`durable_schema.rs` compile-time includes:

| File under `codex-rs/hepta-fleet/src/` | Verified Git blob | Bytes |
| --- | --- | --- |
| `durable_schema.sql` | `920ab7793fc5d433e6ecd7593a969620f4decc15` | 4670 |
| `durable_execution_schema.sql` | `0e6674bd67d2472b0831a071b5f3ef2fb9a855b7` | 2247 |

Both were read from the connected repository by object ID and verified locally
with Git's blob encoding before being written to the shared object database.
The restored working files have exactly those same object IDs. No DDL was
reconstructed or rewritten.

The original source commit is
`622ff06e19ac2d117cd70bde9169c3a7e790f174`. Its `durable_schema.rs`
(`edc165b32a2a01265f7c7043009d0f2561ff9dca`) and `durable_model.rs`
(`26e27d190fd5553cb47bdcde81f58573f1a5c199`) are byte-identical to the current
retained implementations. The original execution schema is also retained in
`30849dbd1e44314b91f2fde5c414008fb1fff070`. Reading these historical objects did
not move, merge, delete, or modify any remote or protected branch.

The original schema keeps the six resource axes, authority audit witness,
permanent operation receipts, execution containment identity, native-stop
obligations, local-renewal pending/confirmed ACK columns, and program facts.
The existing Rust initializer's original versions 1/2/3 and lineage checks stay
unchanged, including the v1 quiescence precondition and refusal to treat zero
ledger rows as proof of physical process exit. This is not a claim about the
state or version of any production database.

Both SQL files are added to the existing Bazel crate's `compile_data` so an
eventual deliberate durable feature build can resolve the same includes as
Cargo. No dependency or default feature changes are made in this increment.

The exact original SQL was executed on SQLite 3.55.0 in a temporary in-memory
database. All 16 original tables were created, `quick_check` returned `ok`, and
`foreign_key_check` returned no rows. The original local ACK/containment columns
were retained. A real deferred foreign-key violation was accepted at statement
time and rejected at COMMIT; rollback left no fixture rows. These checks confirm
the schema resources and the mechanism used by the pending Rust COMMIT-failure
regression. They do not replace the feature-specific native Rust tests or
qualify physical filesystem durability. Details are in
`fleet-original-schema-validation.json`.
