# Keep scientific JSON build records out of Starlark formatting

The existing fixed-main `repo-checks` job 159452650442 passed `tools/hcsn/reflected_normalized_bp_20261222/qualification/BUILD.json` to buildifier through the broad `BUILD.*` match. The record is JSON, and buildifier requested a Starlark rewrite. Its original blob `da6aa77e1e55bd15c3f109aa98b77ea2ce92160d` is retained unchanged.

Both whole-repository discovery and changed-file discovery now share `is_buildifier_file`. A `.json` suffix (case insensitive) is excluded; the previously supported Starlark source name forms remain admitted. The regression covers tracked and untracked JSON records, all supported Starlark forms, byte preservation, and a JSON-only change which must not start the Starlark formatter.

The first local attempt passed all 34 scope tests but could not initialize the five real-rustfmt tests because rustfmt was unavailable. These original logs remain here. In an isolated ROG Git fixture with the exact original Git blobs and both proposed changes, all 39 tests then passed. The raw stderr reports `Ran 39 tests in 0.500s` and `OK`; the first wrapper's null parsed count is preserved rather than edited.

After these tests, the repository's actual `just fmt` completed with exit 0. Only the two Python source files changed; `git diff --check` passed. No tests ran after formatting. A verified existing uv binary was copied into this task's own tool directory to run the owning formatter; the system installation was unchanged.

This fixes one observed formatting-scope defect. It does not declare the full repository CI green or reformat scientific records to make an unrelated formatter accept them.
