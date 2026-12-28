# Windows recovered learning-file flush increment

Base: `77a2886104a407e0327e92679f514c863794864d`.
Review date: 2026-12-27.

## Implemented source path

`owner_host::sync_recovered_owner_file` now takes the retained `&File` and the
actual expected `&Path`. All 16 registered production callers in the ten
files listed by the prior `learning-windows-recovered-sync-map.json` pass the
path used to open that record. The five paths previously constructed inline
are now retained as local `PathBuf`s; no path is guessed or recovered from a
receipt.

The Windows implementation is in the private
`owner_recovered_sync_windows.rs` module. It:

1. Preserves the caller's original read-only file and the existing
   `verify_owner_file` checks.
2. Observes the original path using the existing safe
   `canonical_existing_path_without_reparse` utility. That utility opens with
   native no-reparse lookup. Failure is a path-boundary refusal, not a fallback
   to ordinary canonicalization.
3. Opens the existing named file read-only with `OPEN_REPARSE_POINT` and without
   delete sharing, then compares it with the retained evidence object through
   `same_file_handles`. Both handles must name an ordinary, non-reparse file.
4. Reopens the same supplied path with read/write access, without any create,
   append, truncate, delete, or replacement operation. It retains the same
   no-delete-sharing policy and sets identification-only security QoS. Existing
   conflicting handles remain failures; it never closes the evidence handle
   or weakens the sharing flags to obtain a successful open.
5. Checks owner-file guards, the full volume/file identity and the no-reparse
   path before `sync_all`, performs the real flush, and repeats those checks
   afterward. It also independently opens and compares the named file again
   after the flush while retaining the earlier handles.

Write-open, flush and identity-query failures return `Indeterminate`.
Different identities, non-regular/reparse objects or changed no-reparse path
observations return `PathBoundary`. Existing owner checks retain their original
typed I/O errors, including a missing name. No error returns successful
durability, and no bytes are rewritten by the new module.

Unix still calls `sync_all` on the original handle with the original error
mapping; the additional path is unused there. Non-Unix, non-Windows targets now
return `Io(Unsupported)` rather than silently reporting a successful file
barrier. No new unsafe code, public API, dependency or lockfile change is added.

## Regression coverage retained and added

The three previously orphaned tests in `owner_recovered_sync_tests.rs` are
registered under `cfg(all(test, windows))`. Their full original functions,
test attributes and assertions are byte-identical to the base:

- `recovered_file_sync_reopens_the_read_only_owner_handle_for_flushing`
- `recovered_file_sync_rejects_a_different_named_file`
- `recovered_file_sync_reports_indeterminate_when_write_sharing_is_denied`

Four additional Windows tests use actual files and existing owner fixtures:

- Identical bytes and length in a replacement object do not satisfy the
  original held identity; both files remain unchanged.
- An absent requested name is never created, and the retained source stays
  byte-exact.
- Ordinary ACK readback, both with and without complete provenance, rejects an
  existing ACK held without write sharing. Releasing that handle permits a
  real retry, with every original checkpoint byte unchanged.
- Dataset ACK reconciliation and the actual dataset-publication replay both
  reject denied write sharing. Releasing it permits exact receipt replay
  without changing the ACK bytes.

All existing ordinary ACK, dataset revocation, retirement and drain tests are
preserved. The donor `owner_acknowledgement.rs` remains unregistered: this
increment composes with the existing active ACK implementation rather than
introducing another publication protocol.

## Explicit remaining boundaries

- `sync_owner_directory` and `owner_durability::sync_parent` remain non-Unix
  no-ops. This change closes no Windows directory-entry or power-loss
  qualification claim. Existing non-Unix retirement/drain refusals remain.
- No-reparse pathname checks are observations before and after the operation.
  The named file handles are retained without delete sharing; this is not a
  retained-ancestry or directory-owner capability. Windows parent/DACL/link
  policy and hostile same-owner mutation remain outside this file-only
  increment, under the callers' existing ownership contract.
- The strict Windows private-directory/NTFS utility is not substituted for
  legacy learning-directory admission. No permissions are repaired or adopted.
- Unsupported identity or no-reparse queries fail. No alternate filesystem,
  shortened identifier, equal-content, or path-string fallback claims support.
- Native Windows execution remains required. Neither source reachability nor
  a successful Unix build validates Windows sharing or flush behavior.

## Validation evidence and commands

Static comparison confirmed exactly 16 migrated production calls and the
unchanged three original Windows test bodies. `git diff --check` passed. The
existing Bazel source glob discovers the sibling Rust module; there are no
new compile-time data files or dependency changes.

The following project commands were attempted in the cloud checkout and all
returned exit 127 because `just` is unavailable. `cargo`, `rustc` and `rustfmt`
are also absent there. No formatter, Clippy or Rust test pass is claimed:

```text
just test -p codex-hepta-learning-artifacts
just fix -p codex-hepta-learning-artifacts
just fmt
```

On the native Windows host, run
`just test -p codex-hepta-learning-artifacts -p codex-utils-path` and confirm
all seven Windows tests described above are listed and executed, together with
the existing path-utils identity tests. Run the existing Unix crate tests to
validate the shared signature migration.

A separate existing macOS test-registration mismatch was reported to root:
the base exports `LearningArtifactReadViewV1` only on Linux, whereas
`original_read_view_keeps_failed_ack_phase_chain_fenced_after_restoration`
is enabled for Linux and macOS. This increment does not suppress that test or
change the product's platform contract to hide the mismatch.

## Official API references

- [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers): the flush requires a write-capable handle.
- [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew): existing sharing constraints remain in force for the newly requested access.
- [Rust OpenOptionsExt](https://doc.rust-lang.org/std/os/windows/fs/trait.OpenOptionsExt.html): sharing, flags and security QoS are configured through stable safe std APIs. Removing delete sharing retains the named file against delete/rename operations for that handle's lifetime.
