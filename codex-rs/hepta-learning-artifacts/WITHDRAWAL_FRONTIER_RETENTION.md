# Withdrawal frontier retention v1

`LearningArtifactOwnerService` retains every source withdrawal frontier accepted
through `open` or `install_withdrawal_frontier`. The existing owner writer fence
serializes these writes with artifact publication. The caller still authenticates
the source, supplies its complete scoped history and independently retains the
source freshness floor. This adapter adds local restart monotonicity; it does not
grant source authority, distribute notices, revoke remote copies or grant FinalUse.

## Stored namespace

The fresh namespace is contained in the existing `writer` directory:

- `withdrawal-frontier-v1-NNNNNNNN-HEAD.floor`: immutable exact prefix record.
- `WITHDRAWAL-FRONTIER.v1`: current exact prefix record, referring to one floor.
- `.withdrawal-frontier-current-v1-HEAD.next`: create-only staging path used while
  replacing the current pointer.

Each record is canonical UTF-8 with newline-terminated fields: the
`HEPTA-ARTIFACT-WITHDRAWAL-FRONTIER-V1` domain, artifact registry ID, withdrawal
scope digest, storage binding, source-record count and exact prefix head. A record
is at most 4096 bytes. At most 4096 source records are admitted, so at most 4097
distinct prefix floors exist. Directory scanning is bounded, including the owner
lock, drain record, current pointer and one pending pointer replacement.

Before accepting an installed floor, the owner replays all supplied source
notices through the original `DatasetWithdrawalRegistry::from_snapshot`. This
checks sequence, predecessor, event and chain fields. Every retained floor must
match the corresponding prefix of that replay, including scope and storage
binding. Equal counts, or a caller-provided final head alone, do not suffice.

## Publication and restart

1. Validate the in-memory prefix extension and all existing durable floors.
2. Create or exactly recheck the new immutable floor, sync its file and parent.
3. For an existing pointer, create or exactly recheck its private staging file,
   sync it and its parent, recheck the old pointer and atomically rename staging
   onto the current pointer. Sync the parent and read back the new pointer.
4. For first initialization, create and sync the current pointer only after its
   floor is durable.
5. Advance the service's in-memory frontier only after these steps succeed.

The existing file helpers enforce regular private files and reject symlinks and
hard links. Directory durability follows the owner's existing Unix fsync contract;
this change does not add a cross-platform power-loss qualification.

A pointer with a missing referenced floor fails closed even if older floors are
present. A namespace with floors but no pointer also fails closed. Partial or
corrupt records are preserved rather than repaired or overwritten. An exact
existing floor is an idempotent retry. A complete higher floor with an old pointer
still rejects an older supplied source frontier. A pending pointer is accepted
only for that exact supplied frontier and its already-present exact floor; it is
then reconciled under the same writer lock. A missing floor or partial staging
record fails closed. Reconcile a complete pending prefix before installing any
later prefix. No historical floor is garbage-collected.

A persistence failure closes admission in the current process without advancing
its old in-memory frontier. New current-view acquisition and final current-view
revalidation reject a draining service. Historical receipt lookup remains
separate. A rejected purely in-memory stale or forked proposal does not drain an
otherwise healthy owner.

## Boundary and recovery ownership

Migration of a legacy store uses the authenticated frontier supplied at its first
open under this implementation. It cannot discover previously forgotten notices.
A coordinated rollback of the current pointer and all relevant retained floors
and staging state still requires an independently retained source floor to detect;
that includes selective restoration, not only an entire-directory rollback.
Cross-owner distribution, source signatures, CURRENT publication for affected
artifacts, consumer grants and irreversible effects retain their existing owners.

The regression suite uses actual owner directories, publication fixtures and
restart boundaries. It covers stale and same-length forked inputs, exact retries,
nonempty initial frontiers, prior-prefix corruption, missing pointers, missing
latest floors, partial files, pointer transition states and linked paths. These
are functional file/state tests, not a complete physical power-loss campaign.
