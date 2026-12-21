# Retain the historical CAC Bazel diagnostic

The complete original file remains reachable at fixed commit 5905aa676a60713b2691713513a2bc71f75b8e9b. retained_file.json binds its original repository-relative path, mode, Git blob identity, 217852 bytes and SHA-256 ff6a3ef28ff02741dee60bfa9e45b4011ebf7360adb0c78505f4ad698c4f2183. The original README, manifest and recorded successful or failed results remain unchanged.

## Restore the original file

From the repository root, use an absent destination. To satisfy the original reader, the output must be the original missing pathname:

```sh
python3 -B scripts/restore_retained_file.py \
  --pin qualification/rust-consolidation/historical-diagnostics/cac0cf5c02ad80e6a7798a31fbe46334d2cf14fb/retained_file.json \
  --output qualification/rust-consolidation/historical-diagnostics/cac0cf5c02ad80e6a7798a31fbe46334d2cf14fb/MODULE.bazel.lock.gz
```

The helper reads a present matching file first and uses fixed local Git only when it is missing. Present corrupt or non-regular bytes fail without fallback. It checks the full file before exclusive output creation; an existing output is never replaced. To copy an already present original file, choose a different absent output. A late output I/O failure may leave a new partial output.

For a source ZIP or shallow checkout without the fixed historical objects, provide either --source-repository /absolute/complete/local/repository or --artifact-file /absolute/exact/original-file. No implicit fetch or network download occurs. The explicit file must match every declared byte and object identity.

## Original consumer boundary

This is the historical diagnostic lock record, not the active repository MODULE.bazel.lock. The original CAC README, MANIFEST and archived-workflow catalogue retain their exact bytes. The generic documentation workflow audit reads those original catalogues; it does not require this compressed diagnostic to be checked into every checkout. Restore this one file before an explicitly requested historical diagnostic read. No current Bazel resolution, historical build, archived workflow or old source is executed.
