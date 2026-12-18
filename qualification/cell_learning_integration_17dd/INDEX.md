# Historical Cell learning qualification

The original qualification remains in Git history at
[e185fa7dc7f4cc6cbbe4f1428d90524bb7bccf4b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e185fa7dc7f4cc6cbbe4f1428d90524bb7bccf4b)
and its parent
[db6dd7247306f98221c3d4c8ea6ffe52ec288a47](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db6dd7247306f98221c3d4c8ea6ffe52ec288a47).
Both original commits are retained through merge ancestry.

## Original records

- [Scope, commands and limitations](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e185fa7dc7f4cc6cbbe4f1428d90524bb7bccf4b/qualification/cell_learning_integration_17dd/README.md)
- [Recovery manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e185fa7dc7f4cc6cbbe4f1428d90524bb7bccf4b/qualification/cell_learning_integration_17dd/RECOVERY_MANIFEST.json)
- [Tested source manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e185fa7dc7f4cc6cbbe4f1428d90524bb7bccf4b/qualification/cell_learning_integration_17dd/selected-tested-source-manifest.json)
- [Final source manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e185fa7dc7f4cc6cbbe4f1428d90524bb7bccf4b/qualification/cell_learning_integration_17dd/selected-final-source-manifest.json)

The original record reports 315 package tests passed with zero skipped, against
baseline `976a066054d7ced46319d8a3d60373b250a46859` plus 23 overlaid Neuron
source files. It separately preserves the focused composition run, the failed
initial checkout and the successful preparation. Its final fix removed one
unnecessary clone in a test fixture; the tested and final manifests distinguish
that change, and no test rerun after the final fix is claimed.

These are historical results, not qualification of the current repository.
The original scope and its remaining objective, provenance, numerical and
distributed-system limitations continue to apply. The recovered source does
not recreate the unpublished original commit identity.

This merge retains this index in place of the 29 original archive files.
Their exact bytes remain reachable at the original commits above. No archived
script was executed, and this evidence-index merge changes no Rust source,
runtime code or build configuration.
