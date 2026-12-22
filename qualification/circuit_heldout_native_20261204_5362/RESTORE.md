# Retain the original held-out native evidence

The complete original file remains reachable at fixed commit a660eb019766040e4800227b5ca7dbbf71299b4b. retained_file.json binds its original repository-relative path, mode, Git blob identity, 470036 bytes and SHA-256 cf3f33093a717b930c0c4835fd578afb89ce0279d3cf4b40451bdb51a78c5829. The original README, manifest and recorded successful or failed results remain unchanged.

## Restore the original file

From the repository root, use an absent destination. To satisfy the original reader, the output must be the original missing pathname:

```sh
python3 -B scripts/restore_retained_file.py \
  --pin qualification/circuit_heldout_native_20261204_5362/retained_file.json \
  --output qualification/circuit_heldout_native_20261204_5362/native-evidence.tar.xz
```

The helper reads a present matching file first and uses fixed local Git only when it is missing. Present corrupt or non-regular bytes fail without fallback. It checks the full file before exclusive output creation; an existing output is never replaced. To copy an already present original file, choose a different absent output. A late output I/O failure may leave a new partial output.

For a source ZIP or shallow checkout without the fixed historical objects, provide either --source-repository /absolute/complete/local/repository or --artifact-file /absolute/exact/original-file. No implicit fetch or network download occurs. The explicit file must match every declared byte and object identity.

## Original consumer boundary

The unchanged verify_native_evidence.py resolves its own parent directory, reads native-evidence-manifest.json and then the exact native-evidence.tar.xz named there. Restore that original archive pathname before a separately authorized original verifier invocation. The original verifier's raw digest, archive member, JUnit and source-guard checks remain unchanged. This storage operation does not open the tar archive, run the original verifier, or claim new native test results.
