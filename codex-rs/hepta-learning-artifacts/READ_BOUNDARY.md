# Artifact file reader and writer boundary

This ART-1/ART-2 hardening preserves immutable snapshot and payload formats,
manifests, lineage validation, content digests, quotas and read behavior. It
specifies an enforceable create-only writer boundary and adds no selection or
installation operation.

## Writer capability

`CreateOnlyArtifactFile` is an opaque one-shot capability. The module is its
only safe constructor and creates the authorized final path component atomically
with `OpenOptions::create_new(true)`. On Unix the requested creation mode is
`0600`, subject to a stricter umask. An existing nonempty file, existing empty
file, acknowledged file truncated to zero, regular symlink or dangling symlink
must all fail creation with `AlreadyExists`; no existing inode is opened for
writing.

`write_registry_snapshot` and `write_candidate_payload` consume this
capability. There is no `From<File>`, dereference, raw-handle conversion, clone
or extraction surface. Consequently an arbitrary writable `File` cannot be
promoted to create-only authority. The implementation retains an exclusive
advisory lock while checking the new file is still empty, writing and calling
`sync_all`.

The retained low-level capability path still permits creation before semantic
validation, so a rejected legacy write may leave a zero-length orphan that the
host must reconcile and never reuse.

New integrations should prefer the `*_beneath` high-level writers. They perform
semantic validation and canonical encoding before the final path exists, then
call `CreateOnlyArtifactFile::create_beneath_trusted_root`. Invalid binding,
ineligible artifact, payload mismatch, invalid witness or unscoped withdrawal
state therefore leaves no final-path validation orphan. Bytes appearing after
creation but before the guarded write return `Indeterminate`; lock contention
returns `Busy`; a write or sync error is also `Indeterminate`.

## Reader capability and locks

`read_registry_snapshot` and `read_candidate_payload` continue to accept
independently opened OS read-only `File` values and acquire shared locks. A
consumer does not need write access to load a witnessed registry or eligible
artifact.

A private owned-file guard is created only after lock acquisition succeeds. It
explicitly unlocks on normal success or rejection before closing the file. This
prevents a transient inherited open description from retaining a completed
operation's lock. Failure to acquire a lock never unlocks another owner. The
bounded reader borrows the file for `Read::take` so ownership cannot escape the
guard. Caller-supplied already locked or concurrently used aliases remain
unsupported; duplicate handles appear only in regression fixtures.

## Trust boundary and evidence

Atomic `create_new` closes the final-component existence-check/write race.
`create_beneath_trusted_root` rejects absolute/parent/non-normal relative paths.
On Unix it opens the root and relative ancestors with directory `NOFOLLOW`
operations, creates the final file relative to the opened parent, and retains
that parent through file and directory synchronization. Root normalization is
purely lexical: redundant separators and current-directory components are
removed; empty roots and any parent (`..`) component are rejected. A symlink used
as the root itself is refused for bare, trailing-separator and `/.` spellings;
the same three spellings remain accepted for a real directory. Direct
`create(path)` and non-Unix contained creation
retain their existing path checks and host-owned directory-sync boundary.

The host still authenticates the root, witnesses and registry revocations,
protects ancestors above the supplied root and its intended namespace against
hostile renames, owns cross-store reconciliation, and separately authorizes use.
A retained descriptor does not authenticate ownership or prove physical
power-loss durability. File locking is not authentication or continuous
revocation freshness. Logical revocation is not physical erasure.

Required tests cover read-only loading, shared readers, writer lock contention,
transient duplicates, existing empty and truncate-to-zero targets, symlinks,
concurrent creators and post-create interference. Test source and CI submission
are not passed execution evidence; source-head, actual-base merge, product-matrix
and independent review gates remain mandatory. No capability or completion state
is advanced by this document.


## Scoped durable state

The same create-only and bounded-read trust model now applies to
`DatasetWithdrawalRegistry` and `ArtifactLifecycleJournalV2` through
`durable_snapshots.rs`. Withdrawal recovery binds the independently retained
scope digest as well as the chain head and file digest. Lifecycle recovery
replays actor evidence at each immutable event's `occurred_at`, so later
credential expiry cannot make valid history unreadable while a new post-expiry
mutation still fails.
