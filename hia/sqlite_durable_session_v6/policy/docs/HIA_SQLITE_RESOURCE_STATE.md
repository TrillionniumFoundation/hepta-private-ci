# Bounded SQLite resource-state policy

This candidate adds a pure HIA policy, using the existing Core v9 and the
existing direct Linux x86-64 borrowed-byte entry. It does not add SQLite calls,
a foreign type, an opcode, a compiler import, a database writer, or an automatic
resource destructor.

The policy has one connection slot, one transaction slot and one externally
exposed statement slot. Its useful first boundary is the original complete,
sequential reconciliation transaction. SQLite-private implementation objects
are not represented as independently exposed handles.

## Sources and contract

- Authoring data generator: tools/generate_hia_sqlite_resource_state.py.
- Checked-in executable Core data: examples/hia_program/sqlite_resource_state.core.hepta.
- Exact wire and provider-fact contract: examples/hia_program/sqlite_resource_state.contract.json.
- Independent test oracle: tests/sqlite_resource_state_reference.py.
- Directed and adversarial cases: tests/sqlite_resource_state_cases.py.
- Candidate-only interpreter/type checks: tests/sqlite_resource_state_core_support.py.
- Real direct-backend qualification: tests/test_hia_sqlite_resource_state_native.py.

The generator imports only Python's standard library and writes Core data. It
does not implement a new compiler. The test interpreter covers only the
candidate's existing instruction subset; it is not Hepta verification, codegen
or native ABI qualification.

## Existing entry, not a new FFI

The existing export opt-in is:

    foreign_buffer_exports=(("sqlite_resource_state", 4096),)

The function's Core signature is (readbuf, mutbuf, mutbuf) -> u32. The original
native wrapper expands each loan to (pointer, u64 length) and returns one
u64: high 32 bits are the existing ABI refusal status; low 32 bits are the Core
result. The request is exactly 200 bytes; a successful semantic reply occupies
160 bytes. All words are little-endian u64. Workspace is unused and may be empty.

Request framing is checked before output capacity, and both refusals leave all
borrowed buffers untouched. A semantic rejection writes a reply with the
unchanged original state. Success changes only the first 160 output bytes;
input, workspace and the output suffix remain untouched. Caller allocations
must be live, correctly sized and mutually non-overlapping as required by the
existing wrapper. Numeric pointer guards do not prove provenance.

The contract JSON is a review/test specification. It is not passed to a
nonexistent toolchain SQLite manifest reader.

## Owner and resource state

The 16-word state includes a trusted owner and database identity; revision;
connection, transaction and statement generations and states; parent
generations; a cancellation flag; the pending-call ticket; and the last known
resource transaction result.

Every request carries expected owner, database, revision, all three generations,
and pending-call ticket. The seven comparisons have a defined error priority.
All accepted events advance revision; each allocation advances its own
generation. No counter wraps. Generations remain after destruction.

A request that initiates an external call records a unique ticket derived from
its new revision. A result acknowledgement must retain the original ticket.
Cancellation changes revision without changing that pending ticket, so a
coordinator can acknowledge the actual call after observing cancellation. An old
row/step result cannot complete a later call on the same statement generation.

The registry must bind owner/database IDs to the actual authority, process
generation and canonical database. These integers are not path hashes, truncated
business identities, authenticated pointers or permission grants. Owners must
not be reused while an older message could still be accepted. The future
adapter serializes custody and adopts an accepted state with an actual revision
compare-and-swap; the pure policy cannot perform that CAS by itself.

## Revision headroom

Policy revision 2 fixes the superseded candidate's revision exhaustion defect.
Merely refusing revision == UINT64_MAX allowed a request at MAX-1 to enter a
pending state at MAX, leaving no representable completion or isolation event.
Repeated cancellation could consume the same final acknowledgement capacity.

After the existing identity, legal-transition and generation checks, admission
now requires:

    UINT64_MAX - current_revision > cleanup_reserve(exact_next_state)

The accepted event itself consumes one revision. The result retains the reserve
below; no addition can wrap. Cancellation does not lower the reserve and cannot
consume it. At a pending-call boundary, the reserve covers every actual result
and the worst bounded close path, including close-unknown disposal and an
unknown transaction's later readback resolution.

| State | Reserved subsequent events |
|---|---:|
| Closed, no unresolved transaction | 0 |
| Closed, unknown transaction | 1 |
| Opening | 4 |
| Open, no transaction | 3 |
| Beginning | 6 |
| Active, no statement | 5 |
| Preparing or stepping a statement | 8 |
| Ready, row, done or failed statement | 7 |
| Finalizing a statement | 6 |
| Committing | 6 |
| Rolling back | 4 |
| Closing | 2 |
| Quarantined, no transaction | 1 |
| Quarantined, unknown transaction | 2 |

These are state-representation budgets, not promises that external facts will
become available. A missing physical-disposal or readback fact can remain unknown
without consuming another revision. The test suite includes every pending-result
branch, a finite cleanup descent from each reachable resource phase at the exact
reserve boundary, the independent review's four counterexamples and repeated
cancellation near the counter limit.

Canonical frame validation remains a shape check. Actual owner snapshots must
come from initialization and accepted transitions. An unsafe superseded-policy
snapshot is not authorized merely because its wire encoding is canonical.

## Request/acknowledgement lifecycle

The 28 events in the contract distinguish open/begin/prepare/step/finalize/
commit/rollback/close requests from their actual completions. Only the trusted
adapter may submit completion facts.

A cancellation request never asserts rollback or releases a pending resource.
While a statement operation is pending, cancellation waits for the matching
completion or explicit unknown classification. A cancelled transaction cannot
prepare another statement, step again or initiate commit. Its existing statement
can be finalized after the current operation settles, then rollback can begin.

Cancellation during an already submitted commit has two independent results:
the cancellation request exists, and commit may have completed. A real committed
acknowledgement records commit even if cancellation arrived in the meantime.
A commit error that leaves a live transaction differs from a verified completed
rollback. The adapter must establish that distinction; an error integer alone
does not qualify either fact.

An unknown call quarantines the connection and marks any affected live
transaction/statement unknown. It does not issue retry, rollback or finalize.
QUARANTINE_DISPOSED requires actual foreign calls and handles to be quiescent
and released. Disposal clears physical statement state but preserves an unknown
transaction result. Reopen stays refused until the trusted owner supplies actual
original-database readback resolution. RESOLVE_NOT_COMMITTED is distinct from a
confirmed rollback; neither can be inferred from a missing acknowledgement.

The state is a resource coordination ledger, not a replacement business journal.
The provider must preserve the original durable unknown/outbox facts across
process failure. Recreating an empty policy state after a crash does not authorize
replaying a product effect. last_result describes the resource transaction,
not the operation's business outcome.

## Product integration boundary

This patch changes no production caller, feature, SQL or writer ownership.

The complete original reconciliation transaction remains authoritative. Keep
observer/authority checks and payload admission before the original
BEGIN IMMEDIATE; keep lease/admission/outbox/fence reads and current
Indeterminate checking before replay, then payload CAS, sequence/head/event
construction, full insert and commit. The policy can bracket those original
calls but must not reorder them.

Keep apply_in_transaction inside its domain mutation transaction. During
transition, use compute-only shadow decisions or isolated test databases. Never
have the old owner and a new adapter issue the same writes to the same database.

## Qualification commands

Run these from an isolated checkout of the intended Hepta source with the new
files applied. They do not open SQLite or start a product writer.

    python3 tools/generate_hia_sqlite_resource_state.py --check
    python3 -m unittest discover -s tests -p test_hia_sqlite_resource_state_contract.py -v
    python3 -m unittest discover -s tests -p test_hia_sqlite_resource_state_native.py -v

The native suite first calls the existing verify_program, then the existing
build_program_machine with linker="ld" and foreign_buffer_exports, and invokes
the actual image through the existing ABI. It checks all differential cases,
unchanged input/workspace/output suffix, zero workspace, alias refusal, null
input and extent refusal. This is specifically the direct Linux x86-64 profile;
it is not the narrower ordinary scalar v8 selfhost route or a platform-wide claim.

Set HEPTA_RESOURCE_STATE_EVIDENCE to a fresh evidence directory if a retained
source/image identity and native build receipt are required. The child author
did not execute this native suite; the root executor owns that qualification.

## Remaining boundaries

The pure policy cannot prove that the adapter's external facts are true, keep
actual pointers alive, interrupt a blocked SQLite call, finalize a foreign
handle, roll back a transaction or validate a recovery receipt. Those remain
the next native provider implementation and qualification gates. A passing pure
policy/native entry suite does not close the product HIA writer migration.

