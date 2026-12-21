# Restore the complete retained wsp_safe_q_polytope_20261205 snapshot

This storage change retains all 154 original files (4316067 bytes) from commit 5905aa676a60713b2691713513a2bc71f75b8e9b. Each member's relative path, mode, Git blob identity, byte length and SHA-256 are fixed in retained_tree.json. Only the separately listed generated containers leave the current source tree; the original source, manifests, instructions, successful and failed records keep their original bytes and reachable history.

## Restore local bytes

From the repository root, choose a destination directory that does not exist:

```sh
python3 -B scripts/restore_retained_tree.py \
  --pin qualification/wsp_safe_q_polytope_20261205/retained_tree.json \
  --output /absolute/new/wsp_safe_q_polytope_20261205
```

The restorer reads existing matching members first and obtains only missing members from the fixed commit in local Git. Existing damaged or non-regular input refuses restoration and never falls back. No fetch, download, decompression, archived program or verifier execution occurs. All inputs are validated before output creation; a later output I/O failure may leave a newly created partial destination. An existing destination is never replaced.

A source ZIP or shallow checkout may lack the fixed historical objects. Supply one explicit input: either --source-repository /absolute/complete/local/repository, or --stored-root /absolute/original-files. The latter must contain the original repository-relative prefix qualification/wsp_safe_q_polytope_20261205/ and every missing exact member. No source ZIP, shallow clone or incomplete local clone is silently treated as complete.

## Original consumer boundary

verify_bundle resolves HERE from its own file and verifies the original member census. Its artifact_bytes helper reads direct originals or the unchanged PACKAGING_V2 records and parts, with per-part and final identities. All original physical parts remain in this snapshot; no reconstruction, optimizer, model, or numerical verifier runs during this outer restore.

The restored directory contains exactly the original member set. This new RESTORE.md and retained_tree.json are not inserted into that original output root. Run a separately authorized original consumer from the location required by its unchanged instructions; this restoration is evidence custody, not a new historical test or scientific result.
