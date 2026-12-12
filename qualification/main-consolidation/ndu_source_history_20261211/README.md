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
