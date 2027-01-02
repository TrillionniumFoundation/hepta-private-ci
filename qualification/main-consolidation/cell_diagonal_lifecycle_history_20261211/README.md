# Historical diagonal derivative lifecycle material

This directory retains three original qualification commits ending at
21cc4a4bfd69f7f761ebfad69e4a3a4f4d5fedb2. The exact original files are under
original/qualification/cell_diag_derivative_lifecycle_20261208/.

The 18 original files total 397,580 bytes. Every original byte and Git file mode
is preserved. The three archives retain their 106 members; the full original
publication inventory of 431 nested byte streams matches. Archive integrity and
references were checked without running the historical Python programs. All 19
frozen inputs, the 12 selected fixtures from the earlier study and the 45 original
result artifacts are present.

The original results describe one December 8 research campaign. Its numerical
results, execution counts, formatting scope and resource-release statements keep
their historical meaning. This retention work adds no current runtime behavior,
new experiment, scientific result or production qualification.

See [SOURCE_RETENTION.json](SOURCE_RETENTION.json) for the complete original
parent chain, protected-history exclusion, original path and hash mapping, and
archive-reference scope. The original commit remains a required parent.

## Restore the retained source files

The preceding account records the original retention layout. The 3 compressed
storage files are now retained in the exact Git ancestor `d55281f99efd910ee21d5c524241521b09321b81`,
with their original names and bytes. `retained_tree.json` pins all 19 other
members of this historical directory, including the unchanged retention and
dependency metadata. It records every path, Git mode and blob identity, byte
count and SHA-256. The 19 members total 415,206 bytes.
The original top-level README is the one excluded manifest path: its complete
text remains above, followed only by this recovery guidance, and its original
bytes also remain at the pinned ancestor.

From the current repository root, restore to a new private directory before
using an original relative path or an archive command described above:

```sh
mkdir -p /absolute/private/history-root/qualification/main-consolidation
python3 scripts/restore_retained_tree.py \
  --pin qualification/main-consolidation/cell_diagonal_lifecycle_history_20261211/retained_tree.json \
  --output /absolute/private/history-root/qualification/main-consolidation/cell_diagonal_lifecycle_history_20261211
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
