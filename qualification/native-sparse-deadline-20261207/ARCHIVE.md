# Complete native evidence

[EVIDENCE.tar.xz](EVIDENCE.tar.xz): 2,290,604 bytes; SHA256 f2bbafa46939b8a6fb909dc439576f390703a5be4b13447f36f3260c8cd7203c. All 208 manifested files verified twice; 76,738,272 expanded bytes. Includes tested/formatted source, binary, frozen models, original samplers, fresh data/labels/predictions/seals and all actual logs.

Archive local commits e93305ce594df55042c52226c5c0f2775c0fc168 and 03ceec9de59ecc3976a89be344c98bebcc25e4e9 use local base a711531. This GitHub projection uses #8093 d15fcc8; the complete formatted codex-rs tree is checked identical. No post-style or publication test rerun.

The first publication attempt authenticated ProfHepta and fetched the exact base but timed out while checking out lazy blobs before any remote write. The second timed out in default write-tree object materialization before any remote write. The final projection uses write-tree --missing-ok only for unchanged promisor objects from the exact fetched upstream commit; all new blobs are locally written and the complete resulting codex-rs tree is independently compared with the qualified source. Untouched paths retain exact upstream content IDs.
