# Fleet: retain the actual commit inside the authority boundary

## Defect and scope

The retained six-axis Fleet implementation returned a serializable audit witness
from an empty authority-dispatch callback and then performed asynchronous SQLite
writes and COMMIT after the original owner/revocation mutex had been released.
A revocation could therefore complete between the alleged dispatch point and
the actual durable grant mutation. The same defect affected three public entry
points: `issue_authorized`, `mutate_lease_authorized` (renew and revoke), and
`stage_local_renewal_authorized`, which shared `renew_grant_tx`.

This increment repairs all three paths together. It does not change the active
three-axis `authority_port` or `lease_ledger` APIs. It preserves the six-axis
public APIs, operation IDs, receipt format, schema version, and persistent data.
The retained audit-only `verify_*_witness` APIs remain available and explicitly
do not authorize a later mutation. No durable mutation now uses them.

## Actual ownership and ordering

1. The original SQLite owner acquires `BEGIN IMMEDIATE`, advances its original
   clock frontier, checks replay, and runs the existing host, generation,
   capacity, allocation, and acknowledgement checks.
2. The already-owned transaction and exact immutable authority binding move to
   a retained blocking worker. The worker uses the original verifier and
   `dispatch_authority_lease_with_witness`; it does not construct an authority
   token from the serializable witness.
3. Inside the synchronous dispatch callback, it samples the original Fleet
   clock again, advances the transaction's clock frontier, rechecks relevant
   live grant/host intervals, executes the bounded local SQL mutation, stores
   the actual dispatch witness and receipt, and awaits the actual COMMIT result.
4. The callback returns only after that work completes. Consequently the
   original authority mutex spans the real durable boundary, rather than just
   an earlier witness calculation. No callback acquires another SQLite
   connection or waits for a different writer.

The waiting caller owns a join handle, while the started blocking worker owns
the transaction and callback. Dropping the caller does not drop the commit
future or release the authority mutex. A join failure or COMMIT error retains
`IndeterminateCommit` with the original operation and subject IDs. An exact
readback remains required; caller cancellation is not evidence of non-commit.

Both renewal consumers now pass the actual callback witness to the shared SQL
renewal implementation. The live mutation also compares the complete expected
grant, including all resource and owner fields, before admission. Renewal
rejects an old grant that expires while authority admission waits and checks
that the exact generation update affects one row.

The existing execution-hold rule remains unchanged: revocation requests a stop,
and capacity stays reserved while a non-stopped execution hold exists. The
original local-renewal pending/confirmed acknowledgement transaction remains
atomic with the next renewal; failed authority or COMMIT rolls its changes back.

## Validation added and still required

`durable_authorized_commit_tests.rs` is registered under the original durable
store test module. Its four tests each exercise issue, generic renew, revoke,
and local renew, for sixteen concrete mutation scenarios:

- Pause the real owner clock inside the actual callback, cancel the waiting
  caller, and check that nonblocking access to the original authority owner is
  still refused. Concurrent revocation must remain blocked until the original
  SQL mutation and its persisted receipt are visible.
- Advance the original Fleet clock after preparation while the callback is
  paused. Every expired mutation must reject and retain the original grant and
  pending-ACK state.
- Hold a real SQLite writer transaction, poll the actual mutation to Pending,
  commit a revocation first, and require denial after the writer is released.
- Install a test-only deferred foreign-key violation triggered by the real
  grant INSERT/UPDATE/DELETE. Its failure occurs at SQLite COMMIT, requires
  `IndeterminateCommit`, and must preserve original state on readback. After
  removing the fixture trigger, retrying the same operation must return the
  original durable receipt.

All existing tests and their assertions/timeouts are preserved. The new tests
describe an accounting hold only; they do not manufacture native process-launch
or stop evidence. The source was parsed/formatted by the native rustfmt through
stdin without writing the immutable QA checkout. The formatter's only warning
was the existing nightly-only `imports_granularity` setting on the installed
stable formatter. `git diff --check` passed.

**The Rust tests have not yet executed.** The retained durable tree is not yet
registered in the current `lib.rs`, and the current Cargo manifest lacks its
storage dependencies. A normal default Fleet test run cannot certify this
increment. Controlled registration, native feature-specific tests, full
workspace formatting, and Bazel dependency verification remain required.

## Registration and legacy-data follow-up

The missing `durable_schema.sql` and `durable_execution_schema.sql` are also
absent from donor `a9d6327fa7f6d7a60a984bd3563ee92de5088e7f`; this is not sparse
checkout behavior. Exact original blobs were recovered read-only through the
connected repository and verified as Git objects:

| Path under `codex-rs/hepta-fleet/src` | Original blob | Bytes |
| --- | --- | --- |
| `durable_schema.sql` | `920ab7793fc5d433e6ecd7593a969620f4decc15` | 4670 |
| `durable_execution_schema.sql` | `0e6674bd67d2472b0831a071b5f3ef2fb9a855b7` | 2247 |

Commit `622ff06e19ac2d117cd70bde9169c3a7e790f174` retains these exact SQL blobs
alongside the current identical `durable_schema.rs` blob
`edc165b32a2a01265f7c7043009d0f2561ff9dca` and `durable_model.rs` blob
`26e27d190fd5553cb47bdcde81f58573f1a5c199`. Its explicit `durable-store`
feature and separate durable Bazel target provide the historical registration
map; they are being reviewed against current APIs before restoration. No
production database state is inferred, and no old SQL is reconstructed from
current INSERT statements.

An additional pre-existing replay question remains before activation: the
generic mutation receipt lookup uses kind/allocation/next-generation before
checking the exact requested target expiry and complete expected grant. Its
persisted authority witness binds that complete original mutation. The readback
path must verify that binding without demanding a new live lease or erasing
receipts after subsequent mutations. This increment does not disguise that
separate obligation as complete.

No CALLERS or independent inventory entry is added here. Registration will
follow the actual ownership and compilation work, with the active three-axis
and explicit six-axis storage routes kept distinct.
