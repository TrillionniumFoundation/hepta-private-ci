# Historical standalone regression source custody

The unchanged SOURCE_RETENTION.json records the original source archive and its bounded historical disposition. Recovery treats that archive as opaque bytes: it does not import, unpack or run the nested regression or process-control programs. The recorded source limitations, prior failures, external pins and unknown historical tips stay explicit; no current workload or branch-retirement authority is inferred.

## Restore the retained original files

`retained_tree.json` binds all 2 original files in this subtree to the
published Git ancestor `d55281f99efd910ee21d5c524241521b09321b81`. Their total
stored size is 20,277 bytes. Each entry records its exact path, Git
mode and blob identity, byte count and SHA-256. The 1 compressed storage
files are retained at that ancestor with their original names and bytes;
the other 1 original files remain in the current tree unchanged.
This README and the recovery pin are new guidance, not rewritten historical
records. No original subtree member is excluded from the pin.

From the current repository root, restore into a new private location before
using an original relative file reference:

```sh
mkdir -p /absolute/private/history-root/qualification/main-consolidation
python3 scripts/restore_retained_tree.py \
  --pin qualification/main-consolidation/standalone-regression-source-custody-f970-5045/retained_tree.json \
  --output /absolute/private/history-root/qualification/main-consolidation/standalone-regression-source-custody-f970-5045
```

The command reproduces only the original file subtree. It neither extracts a
stored archive nor runs its programs, historical readers, workflows or tests.
Resolve repository-relative historical references from the private history
root. External source roots, data, model weights, executables, credentials and
omitted inputs retain every limitation recorded in the original metadata.

Files missing from the current checkout require a complete local repository
containing the pinned commit and blobs. A shallow checkout can explicitly add
`--source-repository /absolute/path/to/complete/local/repository`.
A source ZIP or a host without Git can instead add
`--stored-root /absolute/path/to/original-repository-relative-files`; that
directory must contain each missing file at its original repository path.
A source ZIP alone does not contain the retired payloads. The recovery command
does not fetch from the network or download missing data implicitly.

Existing corrupt files, symlinks, nonregular inputs and identity mismatches are
rejected. All inputs are verified before creating the output, and an existing
output directory is never overwritten. An output I/O failure may leave only
the newly created partial directory. Byte recovery is not current product or
scientific qualification, permission to execute historical workloads, or
authority to change protected refs.
