# Native journal data core

This library restores the bounded local journal and retirement data algorithms
from the two reviewed Native UI histories. It is a storage component with no
GUI, platform dispatcher, keyring, signer, model, service, or FinalUse entrypoint.
The old native application is not re-enabled.

## Data contracts retained

- Snapshot schemas V2 through V7, the V7 checksum inputs, operation identity,
  transitions, immutable closed observations and retirement digest domain remain
  the historical data contracts.
- WAL frames retain HPTNWAL1, a four-byte big-endian length and the 64-byte
  lowercase SHA-256 checksum. Sequence and predecessor checks bind replay to
  the accepted snapshot; only an incomplete last frame may be truncated.
- A successful append synchronizes the file before changing the in-memory
  journal. A checkpoint synchronizes a complete replacement and its directory
  before truncating the verified WAL. The previous snapshot is forensic
  evidence, never automatic fallback.
- Retirement records, bare-digest segment names, head-last publication, bounded
  bucket index, legacy rebuild and exact archived-duplicate semantics remain.
  Index checksums detect inconsistency; they are not authentication or proof
  against rollback by an actor who can replace the complete store.
- Snapshot, frame, WAL, index and record limits are unchanged. The production
  defaults are 8 MiB snapshots, 4 MiB WAL, 128 KiB frames, 128 entries per
  checkpoint and 4096 active records.

## Storage owner and platform boundary

The caller provisions an absolute private top-level directory before opening
OperationJournal. Existing permissions are never repaired. The journal retains
its directory handle and a real OS file lock for its lifetime. Healthy calls
also check that the named lock file still denotes the retained owner marker.

Unix files are opened relative to the held directory with NOFOLLOW, current
user ownership, single-link regular files and modes 0700/0600. Windows uses the
current codex-utils-path private-directory, private-child and file-identity APIs.
It does not restore the deleted hepta-private-state crate or request the
different elevated namespace-owner capability in windows-private-state.

Replacement uses create-only temporary files, file synchronization, atomic
replacement under the retained root, an identity readback and actual directory
synchronization on every supported platform. Unsupported or failed directory
synchronization returns an error. A failed mutation keeps the original journal
failure latch: reopen and reconcile. An uncertain temporary file is not
best-effort deleted or reused. This is a cooperative single-writer protocol
inside a host-controlled private namespace, not protection against a malicious
actor with the same account and unrestricted filesystem control.

## Observation is not authority

PlatformReceipt, grant_digest, binding_digest and terminal labels retain their
wire names for compatibility. They remain caller-supplied records. This library
does not verify a signature, current grant, withdrawal frontier or completed
external effect. It cannot authorize replay, restart a model, or dispatch a
platform operation. ObservationClosed remains an explicitly unknown outcome.

The current Contracts/FinalUse owners and the current JavaScript and Control UI
implementations are untouched. This component does not claim that a JavaScript
Map or a UI migration is equivalent to the restored durable journal.

## Source and qualification boundary

All original controls remain in the reviewed history. Four relevant source
control files (13 functions) are retained here with private temporary-root and
pretty_assertions imports plus positional-literal parameter comments. Their
assertions, transitions, limits and injected errors are unchanged. The private
Windows fixture creates a fresh directory using the current creation API; it
does not relax or repair an existing directory.

This proposal has not run a formatter, resolver, Cargo, Bazel, tests or historical
programs. A new workspace member requires the normal Cargo and Bazel lock
producers before qualification. No lockfile is hand-edited.

A future explicitly selected ordinary control may use
journal::wal_tests::bounded_wal_checkpoints_and_reopens_with_exact_index.
No mixed fault, rollback, corruption, crash or model control is selected by this
proposal. Windows and filesystem durability remain platform qualification
questions until the original gates are actually run on approved inputs.

The old GUI task_supervisor variants (field path versus method path()) remain
separate exact history objects. This library has no file-picker ABI consumer and
does not choose a variant or claim the old GUI runs.
