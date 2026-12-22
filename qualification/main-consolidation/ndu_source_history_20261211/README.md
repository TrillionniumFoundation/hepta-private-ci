# NDU original source history

This namespace preserves four original NDU heads: 57 commits, 59 parent edges
and nine ordinary references from the frozen inventory. The reference count is
not a current remote read.

The current application, Rust, workflow and root document trees stay unchanged
from the base pinned in SOURCE_RETENTION.json. Of 31 application paths, 26 retain
the original bytes and modes. Five keep later journal, observation, renderer
and test changes. Their exact original versions remain in the source containers.

## Source layout

The ten containers use the common layout
snapshots/<original_commit>/<original_relative_path>. Their member paths are
disjoint. Together they retain 20,026 file occurrences across 57 original
contexts. Repeated occurrences are snapshots, not distinct implementations.
Nested workflow and action paths keep their original directory structure.

SOURCE_INDEX.json.xz is a lossless JSON index of all original parent edges,
postimages, contexts, dependencies, members, sizes, modes and digests. Its
decoded size and digest are recorded in the ledger.

The four terminal contexts have no missing local Python imports. Eight earlier
contexts keep their original missing module references. Later source is not
substituted into those states. External packages, workspace targets and
historical document references retain their original commit bindings.

## Original evidence

Thirteen compressed archive versions remain in the true original ancestry.
Their compressed bytes and all 322 file members were checked. The original
archive files are not newly copied into these containers.

An old native artifact manifest has 218 entries: 203 match the retained original
archives; 15 dataset, weight or executable entries remain references without
an imported payload. Five old Rust source pins were checked against their
original commit and blobs. That separate commit is outside this history batch
and is not added as a parent.

Historical receipts keep their original source, date, scope and limitations.
Scientific code and workflows remain inert historical material. Qualification
for this candidate concerns the current source-retention tree. It establishes
no new model, scientific, provider or native runtime result.

## Restore the retained source files

The preceding account records the original retention layout. The 11 compressed
storage files are now retained in the exact Git ancestor `d55281f99efd910ee21d5c524241521b09321b81`,
with their original names and bytes. `retained_tree.json` pins all 12 other
members of this historical directory, including the unchanged retention and
dependency metadata. It records every path, Git mode and blob identity, byte
count and SHA-256. The 12 members total 1,676,166 bytes.
The original top-level README is the one excluded manifest path: its complete
text remains above, followed only by this recovery guidance, and its original
bytes also remain at the pinned ancestor.

From the current repository root, restore to a new private directory before
using an original relative path or an archive command described above:

```sh
mkdir -p /absolute/private/history-root/qualification/main-consolidation
python3 scripts/restore_retained_tree.py \
  --pin qualification/main-consolidation/ndu_source_history_20261211/retained_tree.json \
  --output /absolute/private/history-root/qualification/main-consolidation/ndu_source_history_20261211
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
