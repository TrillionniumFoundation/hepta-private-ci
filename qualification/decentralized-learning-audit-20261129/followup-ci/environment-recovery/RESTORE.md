# Restore historical environment and fixture diagnosis

This original snapshot records one CI job log, its manifest, the source pins and the original diagnosis. Preserve the original three passing and one failing test observations, the source-dependent explanation and its limits. Restoring these bytes does not rerun the diagnosis or validate it on current source.

## Complete original files

`retained_tree.json` pins every one of the 4 original files in this
directory to published ancestor `5905aa676a60713b2691713513a2bc71f75b8e9b`. The original stored
bytes total 63,089. Every entry retains its original path, Git
mode and blob identity, byte count and SHA-256. No original member is excluded.
The 1 `.log.gz` files remain recoverable at that ancestor;
the other 3 original files remain in the current tree unchanged.
This guide and the recovery pin are new metadata. All original manifests,
README text, source pins, diagnosis and receipts retain their original bytes.

The compressed-file identities are checked against the original manifest.
The manifest's uncompressed byte counts and hashes are preserved historical
claims; this storage change does not decompress or execute the log files.

## Restore before following an original relative reference

From the repository root, choose a new private destination:

```sh
mkdir -p /absolute/private/history-root/qualification/decentralized-learning-audit-20261129/followup-ci
python3 scripts/restore_retained_tree.py \
  --pin qualification/decentralized-learning-audit-20261129/followup-ci/environment-recovery/retained_tree.json \
  --output /absolute/private/history-root/qualification/decentralized-learning-audit-20261129/followup-ci/environment-recovery
```

The command restores only the complete original file subtree. It neither
decompresses the logs nor invokes any historical job or command. Resolve the
original relative log references from that restored directory. A reference
to another directory still needs that directory's own preserved inputs.

A complete local Git repository must contain the pinned commit and blobs.
For a shallow checkout, explicitly add
`--source-repository /absolute/path/to/complete/local/repository`.
For a source ZIP or a host without Git, explicitly add
`--stored-root /absolute/path/to/original-repository-relative-files`.
That directory must hold each missing input at its original repository path.
A source ZIP alone omits the retired logs. The restorer does not fetch or
download missing bytes implicitly.

Existing corrupt files, symlinks, nonregular inputs and identity mismatches
are rejected. All inputs are verified before a new output directory is
created; existing output directories are never overwritten. A later output
I/O error may leave the newly created partial directory. Recovery of old CI
evidence does not qualify the current source or grant permission to change
protected branches.

## Scope of this storage change

This pin covers this independently documented CI-log directory only. The
parent audit report, Chain1037 data, canonical inputs, scientific material
and other historical subtrees are outside this change. The older
`qualification/rust_history_retention_7e588/DECENTRALIZED_AUDIT_RETENTION.json`
remains an unchanged historical placement record; it is not rewritten as a
claim about the current physical checkout.
