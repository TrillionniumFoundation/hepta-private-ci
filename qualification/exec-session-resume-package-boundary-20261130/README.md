# Session-resume helper Bazel package boundary correction

The first #7584 source epoch passed the native Cargo gates but failed the actual
Bazel Linux and macOS build actions. The original static assessment that the
parent tests/** glob included the helper missed the existing nested Bazel package
at tests/support/BUILD.bazel. This follow-up corrects that assessment and source
placement; the original failed logs remain complete.

## Change

Move the private session-resume helper from tests/support/session_resume.rs to
tests/common/session_resume.rs and change its explicit Rust path. The helper is
byte-identical. The two locations are not interchangeable for Bazel: support is
an existing independent package, while common remains inside the exec-server
package. No build rule, production logic, retry condition, five-second deadline,
or assertion changes.

## Actual verification

The affected original native process target completed 6 tests, 6 passed, 0 skipped.
Its test summary was 0.650 seconds; the full command took 183.358135 seconds.
The subsequent scoped fix completed in 117.009626 seconds and explicit fmt in
0.138396 seconds. All eight monitored source identities were unchanged through
each command. No tests ran after fix or fmt.

The local executor has neither Bazel nor Bazelisk. These native results do not
claim a Bazel pass. The updated PR must obtain new actual Bazel action results.
The four complete original CI logs in the archive cover GNU clippy, GNU release
build, GNU tests and musl tests. All checked out caa9191bbc8a7dd3c05ef44acf38e3cbda932dd3,
whose full tree equals the original published 785ba446 source tree.

The separate current-main integration proposal is not this source epoch. In
particular, current main already contains changes to the portable daemon client,
Memory expiry coverage, and the small FinalUse issuer; those need an explicit
combined source gate instead of being overwritten with this historical branch.

## Restoring the original evidence file

The complete `raw-evidence.tar.xz` is retained byte for byte in Git commit
`026777d3aad11328f6f952fdfa2b46a72806befa`. The current checkout stores
`retained_file.json`, which pins its original path, mode, Git blob, byte length
and SHA-256. Original README bytes remain the prefix above this addendum;
historical metadata and its original success and failure observations are
unchanged. Historical README hashes refer to that original prefix.

From the repository root, restore the original path with:

```sh
python3 scripts/restore_retained_file.py \
  --pin qualification/exec-session-resume-package-boundary-20261130/retained_file.json \
  --output qualification/exec-session-resume-package-boundary-20261130/raw-evidence.tar.xz
```

This command reads only local inputs and validates the complete file before
creating the output exclusively. It does not extract or execute the archive.
For a shallow checkout or source ZIP without the pinned objects, append either
`--source-repository /path/to/complete/local/repository` or
`--artifact-file /path/to/the/original/raw-evidence.tar.xz` to the command. Missing
objects cause an explicit refusal; no network fetch is attempted. Existing
corrupt local files are refused instead of falling back to another source, and
an existing output is never overwritten. A restored historical archive does
not establish qualification for a later source revision.
