# Restore the complete retained cell-edge-flat-evidence-20261201-fadf snapshot

This storage change retains all 9 original files (294122 bytes) from commit 5905aa676a60713b2691713513a2bc71f75b8e9b. Each member's relative path, mode, Git blob identity, byte length and SHA-256 are fixed in retained_tree.json. Only the separately listed generated containers leave the current source tree; the original source, manifests, instructions, successful and failed records keep their original bytes and reachable history.

## Restore local bytes

From the repository root, choose a destination directory that does not exist:

```sh
python3 -B scripts/restore_retained_tree.py \
  --pin qualification/cell-edge-flat-evidence-20261201-fadf/retained_tree.json \
  --output /absolute/new/cell-edge-flat-evidence-20261201-fadf
```

The restorer reads existing matching members first and obtains only missing members from the fixed commit in local Git. Existing damaged or non-regular input refuses restoration and never falls back. No fetch, download, decompression, archived program or verifier execution occurs. All inputs are validated before output creation; a later output I/O failure may leave a newly created partial destination. An existing destination is never replaced.

A source ZIP or shallow checkout may lack the fixed historical objects. Supply one explicit input: either --source-repository /absolute/complete/local/repository, or --stored-root /absolute/original-files. The latter must contain the original repository-relative prefix qualification/cell-edge-flat-evidence-20261201-fadf/ and every missing exact member. No source ZIP, shallow clone or incomplete local clone is silently treated as complete.

## Original consumer boundary

The fixed current snapshot has nine files. Before this change it already lacked GIT_API_READS.json.gz and NATIVE_ORIGINAL.zip, which observe_local.py requires. These two inputs remain separately recoverable at original ancestor 9313a6013093576c5b639777ccfe78a0f61cd1e9: GIT_API_READS.json.gz is 1076650 bytes, SHA-256 e202801a57a4339407c50a9433eb632c3c70728c63e02ffd2628914e7f2e7da8; NATIVE_ORIGINAL.zip is 5024178 bytes, SHA-256 d68df6a5f762fba1dfb53322539c8e74e8e1d9bf4e2e359e7bf74f1a007fe8f0. Restoring these nine files alone is not a claim that the original artifact readback can run. The current compressed job logs, README and PROVENANCE remain their current exact bytes, distinct from the older eleven-file snapshot.

The restored directory contains exactly the original member set. This new RESTORE.md and retained_tree.json are not inserted into that original output root. Run a separately authorized original consumer from the location required by its unchanged instructions; this restoration is evidence custody, not a new historical test or scientific result.
