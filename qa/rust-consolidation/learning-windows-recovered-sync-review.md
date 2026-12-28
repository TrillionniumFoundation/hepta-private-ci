# Learning ACK recovery: Windows interface and qualification map

Review date: 2026-12-27. Source baseline:
`f4ea93e334030abdf186326017284bf39681b02b`.

This is a source and interface review. It changes no Rust implementation,
platform gate, test, or dependency. Windows execution and power-loss
qualification have not been performed. The machine-readable companion is
`learning-windows-recovered-sync-map.json`.

## Finding

The active ACK readback now validates the original publication chain and the
exact existing ACK bytes without recreating a missing record. Its recovered
file barrier is still a no-op on every non-Unix target. Its parent-directory
barrier is also a no-op there. The exact-byte/phase repair therefore does not
close Windows recovered-file or namespace durability.

A bounded Windows file-flush implementation is feasible using the existing
Windows-only `codex-utils-path` dependency and its safe `same_file_handles`
API. That API compares a volume identifier and the full 128-bit file ID. It
does not authenticate a path, access policy, or future lookup. Directory-entry
durability and Windows owner-boundary qualification remain separate work.

## Active interfaces and reachability

All paths in this section are relative to
`codex-rs/hepta-learning-artifacts/src/` at the recorded baseline.

| Location | Current behavior | Consequence for a repair |
| --- | --- | --- |
| `owner_checkpoint_durability.rs:51` | `reconcile_acknowledged_publication` recovers the complete original chain, compares the supplied checkpoint, requires a canonical path, reads bounded existing bytes, checks exact encoding, then calls file and directory sync and held-file verification. | Preserve every chain, provenance, canonical-byte, missing-record and fault-injection check. Only a real existing-object barrier can close the Windows file gap. |
| `owner_host.rs:1547` | `sync_recovered_owner_file(&File)` calls `sync_all` only on Unix. Non-Unix returns `Ok(())` without I/O. | A path-aware implementation requires migrating all callers or a separate explicit interface; changing only ACK leaves other recovery users on the old no-op. |
| `owner_host.rs:1537` | `sync_owner_directory(&Path)` syncs an open directory only on Unix. | A file barrier cannot be reported as closure of this parent barrier. |
| `owner_host.rs:1587` | `owner_file_metadata` checks a regular file on every target, but single-link/private-mode checks are Unix-only. | Windows DACL, hard-link and reparse policy is not supplied by this function. |
| `owner_host.rs:1599` | `verify_owner_file` compares held/named device and inode only on Unix. Non-Unix checks ordinary file kinds without comparing identity. | A Windows reopen must compare actual handles; size, contents, canonical spelling and metadata timestamps are not identity substitutes. |
| `owner_host.rs:1617` | `open_owner_file` uses read-only `File::open`; its before/opened identity comparison is Unix-only. | Flushing that read-only handle directly is not the Windows repair. Keep it as the retained evidence object while acquiring any flush-capable handle. |
| `owner_host.rs:1633` | `open_small_record` bounds the read and uses a shared file lock, verifies the opened file, then unlocks before returning `(File, bytes)`. | The later flush must not imply that the short read lock remains held. Existing writer/observation ownership continues to supply its original exclusion contract. |
| `owner_revocation_records.rs:82` | Dataset `sync_existing_ack` checks the ACK phase and exact existing bytes, then uses the same file/directory helpers. | Include dataset ACK; preserve its refusal to create or promote records. |
| `owner_durability.rs:23` | `sync_file_and_parent` already opens existing files read/write on Windows and calls `sync_all`; it has no retained-handle argument or identity comparison. | It is evidence that a writable reopen is intended, but is not a safe replacement for a retained-file ACK barrier by itself. |
| `owner_durability.rs:38` | `sync_parent` explicitly documents that Windows directory durability is unqualified and performs no non-Unix sync. | Retain the documented support boundary until a qualified replacement exists. |

There are **16 registered production call sites** of
`sync_recovered_owner_file` across **10 source files**. One is explicitly
Unix-only (`recover_drain_staging`). Two retirement helper calls also have a
separate public non-Unix refusal; their presence in compiled source is not
Windows retirement support. Every site and its enclosing function is recorded
in the JSON map. The groups are:

| Source | Calls | Role |
| --- | ---: | --- |
| `owner_host.rs` | 4 | Existing payload, registry snapshot, witness, and generic exact-record retries. |
| `owner_checkpoint_durability.rs` | 1 | Ordinary publication ACK reconciliation. |
| `owner_revocation_records.rs` | 1 | Dataset revocation ACK reconciliation. |
| `owner_admissions.rs` | 1 | Existing admission/provenance record. |
| `owner_manifest_provenance.rs` | 1 | Existing manifest provenance. |
| `owner_revocation.rs` | 2 | Dataset revocation registry and witness retries. |
| `owner_revocation_persistence.rs` | 2 | V2 registry and authenticated-head retries; these additionally call the path-only `sync_file_and_parent`. |
| `owner_revocation_current.rs` | 1 | Reader validation of existing acknowledged V2 chains. |
| `owner_pending_retirement.rs` | 2 | Exact terminal retirement installation/retry. Public retirement rejects non-Unix. |
| `owner_drain_control.rs` | 1 | Unix-only interrupted drain recovery. Non-Unix durable drain rejects as unsupported. |

## Unregistered donor material

`owner_recovered_sync_tests.rs` is not registered in the active module tree.
Its three Windows tests call a two-argument
`sync_recovered_owner_file(&File, &Path)` API: a genuine writable flush of a
retained read handle, rejection of a different named file, and an
`Indeterminate` result when write sharing is denied.

`owner_acknowledgement.rs` is also unregistered and calls that two-argument API.
The original #8803 donor
`a9d6327fa7f6d7a60a984bd3563ee92de5088e7f` itself defines only the one-argument
helper in `owner_host.rs:1396`. Therefore these files are an unfinished
interface combination, not an already implemented Windows fix that can be
enabled by registering a directory. Preserve the three tests and adapt the
active implementation; do not register the competing ACK implementation as a
second publication protocol.

## Existing Windows building blocks

| API or implementation | Available through | Usable scope and remaining boundary |
| --- | --- | --- |
| `same_file_handles(&File, &File) -> io::Result<bool>` | Public Windows export of `codex-utils-path`; learning already depends on it under `cfg(windows)`. | Safe retained-object comparison using `GetFileInformationByHandleEx(FileIdInfo)`. Identity query errors fail, without shortened-ID or content fallbacks. No new dependency is needed for this comparison. |
| `open_existing_private_state_directory_for_sync(&Path)` | Public `codex-utils-path` export. | Opens an existing private directory with write rights, rejects unsafe owner/DACL/reparse state, and requires a fixed local NTFS object. It never repairs missing or unsafe state. Learning currently creates its directories using ordinary `fs::create_dir*`; eligibility under this stricter policy has not been established. |
| `private_state_{file,directory}_snapshot` | Public `codex-utils-path` exports. | Observe identity, metadata, owner/DACL and the fixed-local-NTFS policy. Not authority to adopt a legacy learning store. |
| `open_frozen_private_state_child` / `read_private_state_child` | Public `codex-utils-path` exports. | Read-only child recovery denies write/delete sharing. Such a retained handle intentionally prevents a second writable open; do not switch sharing modes as a fallback to force flushing. |
| `namespace_flush::flush_held_namespace` | Private implementation in `codex-utils-windows-private-state`. | Actual retained-directory flush through `OpenFileById` and before/after identity/volume checks, currently used by fresh private-directory provisioning. It is crate-private, not a learning dependency, and its crate explicitly does not confer cold-store or power-loss qualification. It is not a drop-in ACK API. |
| `ReOpenFile` | Native Win32 API; no current safe wrapper for recovered learning files in either utility crate. | Can reopen an existing object with different access while respecting all existing sharing constraints. Calling it directly is incompatible with learning's `#![forbid(unsafe_code)]`; a safe utility interface would need separate ownership and native validation. |

The repository toolchain is stable `1.99.0`. The Rust documentation reviewed
on this date still marks Windows `MetadataExt::volume_serial_number` and
`file_index` as experimental `windows_by_handle` APIs. Do not replace the
existing safe utility with nightly-only std calls or enable a feature merely
to make a proposed comparison compile.

## Coherent implementation increments

1. **Existing-file barrier.** Introduce a consistent retained-file plus expected
   path contract and migrate all 16 registered callers. Retain the Unix
   behavior and all existing owner/trust/phase checks. On Windows, acquire
   write access only to an existing file, compare its identity to the retained
   evidence handle before flushing, perform the real flush, and verify both
   retained/named identities again. Never create, truncate, rewrite bytes, or
   treat a failed identity query as equality. A known different object is a
   path-boundary failure; unavailable write access, sharing conflict or flush
   failure must not return successful durability. A path reopen also needs
   explicit no-reparse/named-object validation; handle equality alone does not
   authenticate its parent namespace. A safe by-handle reopen is an alternative
   utility-level design, not an API presently supplied by this crate.
2. **Activate the real Windows regressions.** Register the three preserved tests
   under `cfg(all(test, windows))` only after their API is implemented. Add an
   actual ACK-path test for a sharing-denied existing ACK, then release the
   blocker and require an actual retry to succeed without changing bytes.
   Exercise ordinary and dataset ACK, replacement identity, missing files,
   and error propagation through the public recovery/reader paths.
3. **Qualify namespace durability separately.** Establish an existing-store
   owner/DACL, no-reparse, retained-parent and supported-volume contract before
   using a stricter directory primitive. Existing directories must not be
   silently repermissioned or treated as newly provisioned state. Retain
   non-Unix retirement/drain refusals until their actual directory barrier is
   qualified. Do not infer power-loss behavior from successful file flush or
   process-restart tests.
4. **Other non-Unix platforms.** Make their support policy explicit; a Windows
   implementation does not validate the residual `cfg(not(unix))` targets or
   make their current no-op barrier meaningful.

These are scoped follow-ups, not completed changes. The root task requested
an interface map before implementation; this audit does not modify another
agent's source ownership or introduce a dependency/lockfile change.

## Required native evidence

On the supported Windows host, run the existing project test entry point
`just test -p codex-hepta-learning-artifacts -p codex-utils-path` after the
implementation. Preserve the existing ACK phase/provenance/readback tests,
dataset revocation tests, and the five path-utils file-identity tests. Verify
that the three Windows recovery tests are actually listed and executed, not
merely present on disk. Compile the crate for the existing Unix targets as
well because the shared helper signature affects their callers.

Native scenarios must cover a read-only retained source followed by an actual
writable flush, identical-content replacement with a distinct file ID, denied
write sharing, missing ACK, changed ACK encoding, and exact retry after a
transient failure. Directory qualification additionally needs its own actual
supported-volume, ACL, reparse and failure behavior evidence. No Windows test
or cross-compile was available in this cloud checkout; no result here is a
test pass.

## Primary API references

- [Microsoft FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers): the file handle needs write access; a read-only `File::open` handle does not supply the documented prerequisite.
- [Microsoft ReOpenFile](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-reopenfile): a same-object reopen may change access but must respect still-open handles' sharing constraints.
- [Rust Windows MetadataExt](https://doc.rust-lang.org/std/os/windows/fs/trait.MetadataExt.html): reviewed API stability for volume/file identity accessors.
- The concrete current repository implementations and call locations are recorded against the fixed source baseline in the companion JSON. Utility existence is not a Windows platform qualification claim.
