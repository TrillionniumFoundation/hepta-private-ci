# Historical CI source cac0cf5c02ad80e6a7798a31fbe46334d2cf14fb

This directory preserves original source from `dot/bazel-lock-sync-20261021` for repository consolidation.

## Original scope

The old workflow regenerates and pushes a lock on the selected event ref, including manual dispatch. All eight original lock-fact changes are already present in the active current lock.

Exact revisions, runs, artifacts, write operations and complete original commit records are in `MANIFEST.json`. This continuation has not executed the archived workflow.

## Preserved bytes

| Original file | Git blob | SHA256 |
| --- | --- | --- |
| `.github/workflows/hepta-bazel-lock-sync.yml` | `990fb6aefaaf6f8dcaa301f0bf85856e8bfc2934` | `5b66649ea68d517163b858f919b71192e09ba291d4d7003cb3f6f7c463fdbc78` |
| `MODULE.bazel.lock` | `42c81bc19e21627d642c88fa753d530aa27eab4b` | `1fa8234aa094436e6f645a73d692c1346d1ccea858676b56c5026aa5baeff75f` |

## Lossless lock storage

The original lock is stored as MODULE.bazel.lock.gz. The compressed stream uses
gzip level 9, an empty filename and modification time zero. The manifest keeps
the original byte count, Git blob and SHA256, and records the compressed file
separately with archive_encoding, archive_blob_oid, archive_bytes and
archive_sha256.

Run these commands from this directory to verify the restored original:

    gzip -dc MODULE.bazel.lock.gz | shasum -a 256
    gzip -dc MODULE.bazel.lock.gz | git hash-object --stdin

The expected SHA256 is
1fa8234aa094436e6f645a73d692c1346d1ccea858676b56c5026aa5baeff75f;
the expected Git blob is 42c81bc19e21627d642c88fa753d530aa27eab4b.

## Current boundary

Review base: `a9f37eb002ea9c00435f08cd7df5aeb75a0aa955`; tree `54b137048e89aedcdb857d67b50b10335ad6d85b`. All existing files at this base remain unchanged. The copies live inside this historical source directory, outside the active workflow directory.

The manifest retains 2 original commit record(s) with complete raw text and parents. Publication must preserve their original ancestry; a candidate tree alone does not establish commit ancestry. No current Rust or required-gate qualification is claimed.

The complete original MODULE.bazel.lock is retained here in lossless gzip form. All eight original dependency-fact changes are present in the active lock, with full before/source/current values in the manifest. The active lock remains unchanged. The old workflow can push to its selected ref, including manual dispatch, so it remains historical source only.
