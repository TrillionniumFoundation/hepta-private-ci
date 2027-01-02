# Restore the complete Weights2Fix historical replay archive

This storage entry preserves the original archive as a complete directory before
any original relative path or manual verifier is used. The stored bytes are
historical verification inputs. They are not treated as unused logs or replaced
with newly generated output.

## Exact original directory

`retained_tree.json` pins all 111 original files, totaling
5,088,086 stored bytes, to published ancestor `5905aa676a60713b2691713513a2bc71f75b8e9b`.
Every original path, mode, Git blob, length and SHA-256 is retained. No member is
excluded. The 43 compressed storage members are recoverable from
that ancestor; the other original files stay in the current tree byte-for-byte.
The original README, manifest, source, failure records and verifier are unchanged.

This guide and `retained_tree.json` are new delivery metadata. They are not members
of the pinned original archive and will not be copied into the restored directory.
This matters because the original readers require their original physical files;
the original manifest also records a fixed file population. Do not run those
readers against this partial source checkout or copy these two supplements into
the restored original root.

## Restore before using the original entry point

From the repository root, choose a new private output directory:

```sh
mkdir -p /absolute/private/history-root/qualification
python3 scripts/restore_retained_tree.py \
  --pin qualification/wsp_weights2fix_m1_replay_20261205/retained_tree.json \
  --output /absolute/private/history-root/qualification/wsp_weights2fix_m1_replay_20261205
```

The restorer checks every input before creating the destination and restores only
the original directory. It does not decompress payloads or invoke `reconstruct_artifacts.py` and `verify_bundle.py`.
After restoration, consult the unchanged README in that restored root for the
original manual entry points and their original prerequisites. Resolve relative
paths from the restored root. A separate owner-supplied path or another archive
still requires its own original inputs.

A complete local Git repository must contain the pinned commit and blobs. A
shallow checkout must explicitly supply
`--source-repository /absolute/path/to/complete/local/repository`. A source ZIP or
a host without Git must explicitly supply
`--stored-root /absolute/path/to/original-repository-relative-files`. Missing
members must exist there under their complete original repository-relative paths.
A current source ZIP alone does not contain the retired bytes. The restorer makes
no implicit fetch or network download.

Existing corrupt bytes, symlinks, nonregular files and identity mismatches are
rejected; an existing bad file never falls back to another copy. An existing
destination is never overwritten. A later output I/O failure can leave the newly
created partial output, which must not be mistaken for a completed restoration.

## Preserved qualification limits

The original 53-file reconstruction recipes, stored checkpoints and ledger groups remain exact. The original omitted image data and owner inputs are not supplied by this recovery. No Torch archive is decoded, no model is imported or executed, and no historical success or failure is re-evaluated.

Restoration proves original stored-byte recovery only. It does not turn a prior
scientific failure into a pass, qualify the current product, change any original
assertion, or grant production authority. The unchanged
`qualification/rust_history_retention_7e588/ADDITIONAL_SOURCE_RETENTION.json`
remains its original historical composition record, not a new claim about this
partial physical checkout.
