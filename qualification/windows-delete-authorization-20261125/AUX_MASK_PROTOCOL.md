# Independent auxiliary-access diagnostic

This diagnostic follows the four original deletion tests and the three existing
diagnostics. It does not change their assertions, APIs, selection, timeouts or
qualification result. The original receipt remains unchanged during auxiliary
collection. The native collector's exact configuration schema includes explicit
JUnit output for the pinned local profile; its test commands and assertions remain
unchanged. An auxiliary success is never an original-matrix pass.

## Question and intervention

On the original `6ef9399f3821e7989f35ad5a0e6ba831cddaf441` run, the full
restricted token could remove owned Target and NULL-parent fixtures through a
DELETE-only native handle, while the original `RemoveDirectoryW` operation
returned access denied. The exact internal access request made by
`RemoveDirectoryW` was not traced. This experiment changes the target's explicit
restricting-SID allow ACE and observes the same Win32 API; it does not substitute
`NtSetInformationFile`, relax deletion assertions, or infer an undocumented mask.

One fresh empty directory fixture is used per row. Four scenarios each receive
the four masks below; one NULL-target positive control receives no new ACE.
There are 17 rows in one Rust test, one thread and no retries.

| Scenario | Original deletion authority | Added target restricting-SID rights |
| --- | --- | --- |
| Target | Target DELETE; parent lacks FILE_DELETE_CHILD | Each of the four masks |
| Parent | Parent FILE_DELETE_CHILD; normal target lacks DELETE | Each mask |
| NullParent | NULL parent DACL; normal target lacks DELETE | Each mask |
| Neither | No restricting-SID deletion authority | Each mask; deletion must fail |
| NullTarget | NULL target DACL | No added ACE; deletion must succeed |

The four masks are `0`, `FILE_READ_ATTRIBUTES` (`0x80`), `SYNCHRONIZE`
(`0x100000`), and their union (`0x100080`). They never add DELETE,
FILE_DELETE_CHILD, or FILE_LIST_DIRECTORY. The original normal-SID target mask,
parent DACL, token construction, integrity level, and directory flags remain
fixed within each scenario. Mask zero retains the original baseline ACE layout.

## Actual operations and retained evidence

Each row uses the same Full restricted token. It first calls `CreateFileW` with
requested DELETE, share read/write/delete, OPEN_EXISTING, and flags
BACKUP_SEMANTICS | OPEN_REPARSE_POINT | OVERLAPPED (`0x42200000`). Successful
handles must provide a complete `ObjectBasicInformation` GrantedAccess result
containing DELETE and are closed before removal. Only then does the original
`support::delete(..., Kind::Directory)` call `RemoveDirectoryW` once.

The diagnostic records both raw open and removal outcomes. It checks semantic
token identity and privileges, mandatory policy, parent security-descriptor
bytes and attributes, surviving target descriptor/attributes/empty contents,
and the exact final namespace. Read-only observer handles are closed before
the restricted operation; no parent handle crosses that boundary. Cleanup uses
the original identity after observations and never counts as restricted deletion.

Target, Parent, and NullParent outcomes are observations, not forced successes.
Unexpected OS errors, query/close errors, incomplete rows, changed invariants,
or failed controls fail the diagnostic. The two historically failing zero-mask
baselines explicitly report `same` or `changed`; a changed baseline is not a
retroactive success for the old run.

## Identity and failure handling

The separate collector checks the exact clean event head, unchanged original
source/receipt and successful same-source all-target Clippy. It binds the fresh
Cargo manifest and test target to nextest's full one-test inventory, executable
bytes, test runtime UUID, and JUnit identity. It repeats the complete inventory
and executable/source checks after the run. The original 30-second slow period,
termination after two periods, local profile and zero retries are retained.

Pinned nextest 0.9.103 does not export `NEXTEST_BINARY_ID`. The Rust test instead
records its compile-time Cargo package/target and actual process image path as
UTF-16 code-unit hex, alongside nextest's run UUID. The collector requires that
path to identify the fresh inventory's same file, with the same size and SHA256.
The UUID must still match the fresh one-case JUnit report. JUnit is read from the
pinned version's workspace-relative `target/nextest/local` store, independently
of `CARGO_TARGET_DIR`. Pinned 0.9.103 does not inherit the default profile's
JUnit path into the custom local profile, so `profile.local.junit.path` explicitly
selects `junit.xml`. This only enables report emission; all original test budgets,
retry settings, source/binary/UUID checks and report freshness requirements remain.

The auxiliary workflow step runs after a completed original step, including its
failure, and propagates its own failures. It does not run after cancellation or
an unattempted original step. The original failing step remains failed. Evidence
is written only under the existing artifact directory's `aux-mask/` child;
`qualifies_original_matrix` is always false.

`test_aux_mask_receipts.py` uses synthetic logs, metadata and JUnit to exercise
rejection paths. Its results are Python verifier results, not Windows native
execution, token behavior, or original-matrix qualification.
