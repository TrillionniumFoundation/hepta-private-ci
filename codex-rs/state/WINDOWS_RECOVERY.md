# Windows retained SQLite recovery

This implementation extends the existing recovery owners. It does not create
another SQLite writer, ledger, authority issuer, or replay capability. The
cognitive owner still authenticates the independently retained current cut,
holds its exclusive store fence, checks the recovered schema and integrity, and
controls publication. Filesystem identity is not proof of current application
state.

## Two explicit source policies

The existing `SqliteConfig::bind_existing_recovery_database` remains an observed
binding. Its read-only handles permit write/delete sharing and detect changes
through full retained identities and content digests. Existing callers and its
mutation-detection tests keep that contract. `open_read_only_recovery` also keeps
its existing bounded cold-image admission and independently supplied current-cut
checks.

On Windows local fixed NTFS, `bind_existing_frozen_recovery_database` additionally
denies write and delete sharing for the database and every present WAL, SHM and
rollback journal. It refuses existing write/delete handles rather than weakening
sharing. Guard clones retain the same original handles until the last clone
drops. Missing sidecars must remain absent. Freezing does not establish Current,
supply a writer fence, or replace content verification.

The existing explicit writable `CognitiveStore::open_with_recovery` and guarded
publication path select this frozen policy after validating the current-cut and
authority and obtaining their exclusive store fence. Their ordinary store-open,
read-only recovery, current-cut, revocation, schema, publication and directory
ownership contracts remain unchanged. The original existing-only private-file validation after
SQLite initialization/checkpointing is restored through the current helper;
existing ACLs are checked without repair. Unix recovery keeps its existing code.

## Retained identities and namespaces

The current Windows engine opens the fixed local drive root and each ancestor
component through retained handles. Source children use native existing-only
relative opens and refuse reparse points. Admission never creates missing
sources or repairs owner/permissions.

The state recovery snapshot binds the volume, 128-bit file ID, type, attributes,
link count, size/allocation, creation/write/change timestamps and the exact
validated owner/DACL bytes. Reading may change access time, which is excluded.
Original retained objects and named lookups must still match; the current
same-descriptor security validation, complete ancestor checks and content
fingerprints are retained.

Only the same absolute local drive components, including the equivalent
verbatim-drive spelling, are accepted. The older pure path helper also compared
UNC spellings; that does not qualify a network volume. Current rejection of UNC,
mapped drives, unsupported filesystems, relative paths, aliases and traversal
remains in force.

## Bounded recovery images

The database and sidecars are fingerprinted through retained handles within the
current 128 MiB per-file and 256 MiB aggregate bounds. SHM participates in identity
and content admission but is not materialized. Copied buffers are checked against
their bound digests before private create-new output files are produced.
Positional reads retain the current shared-cursor mutex and restore the cursor
on success and error.

All destination names are checked before materialization, and occupied names
are never adopted. The current backend retains candidate handles, validates
their identity and synchronizes files and directory. A failed generation remains
unqualified. Current materialization can leave private created files after a
later failure; this is not the older held-DELETE cleanup guarantee. The writable
cognitive owner keeps its existing reconciliation, including retention of a
possibly active generation after uncertain publication.

Direct path-based recovery inspection/writer APIs remain unavailable. A bounded
sidecar-free cold database may be copied into the existing read-only in-memory
SQLite image. Reconnection uses the captured bytes, without reopening the source.
The frozen-source tests require that the source remains protected until its
guard drops; the default observed cold-image API remains unchanged.

## Tests and platform qualification

The existing full `codex-utils-path`, `codex-state` and `codex-hepta-memory`
suites remain applicable. All current Windows tests are preserved. Nine original
state cases are restored under the explicit frozen interface, covering same-size
writes, byte-identical replacement, clone lifetime, every sidecar, missing paths,
live writers, hard links, junctions, metadata changes, bounded create-new copies
and immutable reconnection. The original private-DACL snapshot regression is
adapted to the current snapshot type. A real cognitive-owner regression requires
an external source writer to be refused before any recovery candidate is created,
then admits the same authenticated cut after that writer closes.

Native Windows controls remain at `tests/windows-recovery-controls/run.py`.
They run the same two designated regressions in the original positive lane and
two production-only reversion lanes, using the current registered test names.
Removing frozen sharing must permit the observed write/replacement and fail the
source-pin assertion. Removing metadata comparisons must permit an actual
attribute change and fail the designated metadata assertion. The current engine
checks metadata both at named/retained identity admission and around fingerprint
reads, so this second reversion covers both existing checks while retaining
content digests and bounds.

The checker retains exact test names/counts, filesystem observations, exit codes
and failure diagnostics. Compile errors, timeouts, missing observations or
unrelated failures never qualify a negative lane. Each command retains its
original 1,200-second limit. Every lane restores the exact starting production
bytes, Git diff/status and index. Evidence must be outside the checkout.

After repository formatting, run
`python3 codex-rs/state/tests/windows-recovery-controls/refresh.py` to regenerate
the two exact patch/pin sets from the reviewed production boundaries, and inspect
the resulting diff. This does not approve a source change. The unchanged four
Python checker tests use the original unittest-discover command.

The old fixed-branch proposal workflow and its `proposal.py` generator were
one-time postimage carriers and remain absent. Their old branch routing is not
restored. The normal owning package commands and Windows native obligations
remain; historical workflow or test results are not results for this candidate.
No Windows compilation, native run, formatting or control execution is claimed
by this source handoff.
