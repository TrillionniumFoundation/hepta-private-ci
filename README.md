# Frozen Hepta history archive

This metadata-only tree retains the exact frozen branch-tip set listed in frozen-refs.tsv. The archive commit has 45 grouping commits as parents; those commits collectively have all 5,643 unique frozen tips as parents. Each grouping commit contains at most 128 ordered parents.

The original 5,801 branch names and exact commits are recorded without modification. This archive does not merge their product files into main or into the HIA integration branch. It does not certify behavior equivalence, successful migration, or eligibility to remove any branch. Existing HIA branches and all current product branches remain unchanged.

The root tag is create-only. If the same tag already exists, its target must be reconciled before any continuation; it must never be overwritten. The original payloads and complete parent graphs require a separate cold restore, strict integrity check, and full reachable-object comparison before recovery qualification can be recorded.

To inspect provenance, compare SHA256 of frozen-refs.tsv against archive-plan.json, then inspect every archive/group commit parent. Original branch references may be reconstructed in an isolated recovery repository from frozen-refs.tsv after object integrity and reachability validation. No workflow files, executable scripts, product files, or credentials are present in this tree.
