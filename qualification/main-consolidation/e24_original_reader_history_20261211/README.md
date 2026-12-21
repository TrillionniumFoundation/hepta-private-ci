# E24 original reader history

This archive preserves donor d4b9f499a994b8bb8ddc4dc7d8ad42a6827a7833
and all 69 original commits. The true donor is a consolidation parent.

The source-root directory keeps all 163 terminal files in their original
relative layout. The versions directory keeps all 40 earlier file versions.
The original shared specification is also copied. The deterministic archive
dependencies/p0-upstream-f8d168a7.tar.xz contains the 11 source files of the
exact secondary checkout declared by the old workflow. Its members start at
p0-upstream and preserve the original relative paths and permissions. They can
be inspected as data without running the old programs. All 215 original file
payloads retain exact bytes and modes.

SOURCE_RETENTION.json maps every payload to its original path, commit, Git blob
and SHA-256. DEPENDENCY_INDEX.json records local source links, archive members,
external runtime/data references and one unbundled historical prose citation.
Workflow files stay nested in this source archive.

Saved observations retain their original meaning. No historical program,
scientific experiment, model, dataset, publisher or security probe was run for
this change. External model weights and Actions artifact payloads were not
downloaded or imported. This is not a complete runtime installation, a new
scientific replication result, or new production authority.

## Restore the retained source files

The preceding account records the original retention layout. The 1 compressed
storage files are now retained in the exact Git ancestor `d55281f99efd910ee21d5c524241521b09321b81`,
with their original names and bytes. `retained_tree.json` pins all 207 other
members of this historical directory, including the unchanged retention and
dependency metadata. It records every path, Git mode and blob identity, byte
count and SHA-256. The 207 members total 1,898,827 bytes.
The original top-level README is the one excluded manifest path: its complete
text remains above, followed only by this recovery guidance, and its original
bytes also remain at the pinned ancestor.

From the current repository root, restore to a new private directory before
using an original relative path or an archive command described above:

```sh
mkdir -p /absolute/private/history-root/qualification/main-consolidation
python3 scripts/restore_retained_tree.py \
  --pin qualification/main-consolidation/e24_original_reader_history_20261211/retained_tree.json \
  --output /absolute/private/history-root/qualification/main-consolidation/e24_original_reader_history_20261211
```

The output keeps the original subtree layout. Resolve repository-relative
historical paths from `/absolute/private/history-root`; the recovery command
neither runs an old reader nor extracts an archive. References to external
source roots, data, model weights, executables or omitted historical inputs keep
their original limitations. Recovery grants no permission or current authority
to execute historical workflows, experiments or security probes.

A complete local Git repository containing the pinned commit and blobs is
required for files absent from the current checkout. A shallow checkout can
supply `--source-repository /absolute/path/to/complete/local/repository`.
A source ZIP or a machine without Git can instead supply
`--stored-root /absolute/path/to/original-repository-relative-files`. That
explicit directory must contain the original missing files at the same paths;
a source ZIP alone does not contain retired payloads. No network fetch or
implicit download is performed. Existing corrupt files, symlinks and identity
mismatches are rejected, and an existing output directory is never overwritten.
All inputs are checked before output creation; an output I/O failure can leave
only the newly created partial directory.
