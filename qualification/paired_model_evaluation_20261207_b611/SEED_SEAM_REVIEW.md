# Independent read-only gen2 seam review

The Hepta circuit agent independently read the exact Stage9 seed, parent-use identity and Artifact reopen implementations. It found that `matches_completion` compares only artifact, binding and completed-use hashes. It does not compare the publication digest. The new comparator path must therefore compare the complete `parent_use::identity(&published)` against `descriptor.inherited.publication` after reading the actual original ACK, and separately require the actual gen2 manifest digest to equal `descriptor.first_manifest`.

The original single-source seed also requires actual generation 2, exactly one fixed generation-1 predecessor and no existing aggregate `source_authority_root`. The original strict usage parent bytes must equal the fixed baseline publication payload. Its input binding/artifact digests must equal the baseline manifest's compatibility/bytes digests, and the baseline producer must be the original training owner. `verify_baseline` must return the complete original `descriptor.baseline` identity, under the same selected CURRENT.

These data and original-journal checks can be reproduced without minting a new ParentUse or `CellHeadSingleSourceSeedV1`. They do not confer Evaluation permission: the independent baseline A grant remains mandatory. `read_acknowledged_checked` rechecks current clock, registry, ancestry/withdrawal and source closure, while the historical ACK must be present in actual current lineage. A historical ACK is not the selected CURRENT pin.

This review supplements the frozen paired interface; it is not an executed qualification or a claim about independent evaluation labels.
