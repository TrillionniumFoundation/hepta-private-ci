# V9 metadata storage contract

1. V8 was not dispatched. Its fixed 21 producer receipts are complete, but its aggregate output metadata exceeds 1 MiB even with compact encoding alone. Old V8 sources, prepared requests, failures and unknown histories remain unchanged.
2. V9 preserves all 16 original videos, 173 selected canonical extents, 708 selected parts, 21 producer jobs and the known failed parents. Final full publisher MD5/SHA256/Git identities and pre/post disk observations remain required.
3. ASM retains 900 s ordinary H outer supervision, the shared 840 s checkpoint, 1 GiB, CPU100, zero network and no automatic next stage. Every metadata file and final receipt remain <=262144 B; their aggregate remains <=1048576 B.
4. Every loaded source remains <=65536 B. The new graph is 65535 B. All seven transport definitions remain explicitly pinned and share the consumer clock; their transport main/network functions are not called.

## Representation delta

5. graph.encode defaults to the original separators. Historical selected/subrange/binding bytes are still compared with that original encoding.
6. Only three graph-generated save sites explicitly request compact=True: receipt references, fragmented_sources.json and failed_attempts.json. Driver-generated object/reference/final JSON is compact.
7. Copied original H text, receipts, source, plans and binding bytes are never parsed and rewritten to shrink them.
8. Both complete sidecars are still saved. The final receipt replaces its duplicate fragmented_sources and failed_attempts values with strict schema/path/identity references. Identities contain complete bytes, SHA256 and Git blob SHA.
9. P verifies the externally bound receipt, unique evidence, exact reference schema/path/type and complete body identity. It reads both sidecars fully, restores the original list/dict fields, and then performs every original shared-graph equivalence and typed history check.
10. References do not replace body reads, create an immutable lease, change selected provenance, or turn old failed/unknown attempts into successful attempts.

## Static budget and runtime gates

11. Pure JSON projection over all 21 received receipts plus the extra old failed R15 receipt gives 859553 B of known files and a 115585 B final-envelope shape: 975138 B.
12. Explicit reserves are 16384 B for two resource objects, 3804 B for 64 future final-stat vector widths, 4096 B for scalar/record-length growth and 16384 B of shape crosscheck margin.
13. The conservative complete-success projection is 1015806 B, leaving 32770 B under 1 MiB. Its conservative final receipt bound is 156253 B, below 262144 B.
14. Driver success additionally requires each encoded resource object <=8192 B and each returned final-disk stat vector <=160 B. Resource values and OS limits are not increased or reset by these representation guards.
15. Three prefix-only objects actually have observed_extent_etag=null. The projection keeps the longer fixed ETag as a conservative overestimate. The history list has five entries from four unique sources: e302 appends once for parent_originals and once for expected_plan plus parent_originals. All projected digest/stat placeholders are size shapes, never claimed actual output identities.
16. This projects the complete success shape under the stated guards. A failing run may retain only a metadata prefix and may fail final publication. No body is truncated or deleted to manufacture a complete result. Existing per-file and aggregate runtime checks remain authoritative.

## New source identities and consumers

17. The fresh ASM directory is assembly_epic16_09. The flat entry is ndu-fixed-input-assembly-epic-v9-20261218.py and the graph is ndu-fixed-input-source-graph-20261218-v4.py.
18. P/E use ndu-epic16-natural-bank-assembly-20261218-v9; the shim is ndu-epic16-bank-affinity-exec-20261218-v6.py.
19. P, closure and shim include the new transport identities and representation handling. E07ba and the support/media/codec source tuples remain byte-identical; original science loops and encoder forward counts are unchanged.
20. P complete unique metadata input retains the explicitly approved 8 MiB cap, with actual full-read accounting. Its output remains 4 MiB/152 files. E remains 8 MiB/295 files. Outer 600 s and shim remaining <=576 s after its own cost are unchanged.
21. P/E actual MemoryMax and actual ASM/P identities remain unfilled. The scientific venv is not yet restored; the successful standard-library transport restoration does not establish the 39-package scientific environment.

## Ordinary dispatch and reception

22. The full ASM binding differs from V8 only in its binding schema. All 21 embedded original H strings and all complete receipt identities are preserved exactly.
23. PROCESS changes only the fresh source path/SHA, binding SHA and independent key. CREATE uses only supported host/path/data_base64/expected_version fields, with expected_version=absent.
24. ROOT alone reviews, stages, verifies actual source bytes and starts the ordinary job. This package has no candidate AST/import/execution, H mutation or Git ref mutation.
25. Full reception must retain normal terminal status, complete stdout/stderr, the receipt, both complete sidecars, 16 object records and every evidence entry.
26. Exit0 alone does not establish H terminal durability, complete metadata, complete original media, P/E admission, encoder acceptance or model execution.
27. Unknown historical cost stays null and limited unit/directory observations do not establish global process quiescence. Known producer/failed-parent costs are a scoped ledger, not the total historical task cost.
