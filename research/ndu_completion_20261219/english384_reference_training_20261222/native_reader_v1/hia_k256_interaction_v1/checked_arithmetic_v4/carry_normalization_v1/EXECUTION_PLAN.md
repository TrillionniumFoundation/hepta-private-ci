# Carry-normalization execution companion

This package completes the already sealed review bundle 8267a3d9c018efce5ca39b00beff4d17a2bbfb58. Its Core checker, lemma module and bootstrap are byte-identical to that reviewed candidate. It adds no mathematical claim or new solver family.

## Ordered Root actions

1. Review and publish the fixed payloads. Use MATERIALIZE_REQUEST.json once, with its full stdin unchanged. The script verifies the original 9472-byte source freeze and every one of its 56 Python members, the three original Core/object/ELF inputs, and five retained files from the two failed proof runs. It checks all source updates and the exact new freeze before any write, then compile-only checks the three changed/new Python files.
2. Create only source_carry_v1 and its hepta subdirectory. Copy 54 original source files as bytes and supply the three reviewed source files. Add SOURCE_FREEZE.json: 58 source files/771530 bytes in total. Read every new file twice, including pin, full metadata, mode, owner and link count. Re-read every original input and source. Both new proof output directories remain absent. Preserve any failed written prefix. The materializer writes and reads a single receipt, fsyncs its directories, and reports its result; receipt content alone does not replace the terminal H result.
3. After Root accepts materialization, use LEMMA_REQUEST.json once. The exact isolated interpreter and existing Z3 runtime are identified before and after. Successful output is four queries plus four diagnostics, LEMMA_RESULT.json, BOOTSTRAP_RESULT.json and OUTPUT_MANIFEST.json: eleven files. Root checks all four expected outcomes and all twenty-one checks. This is the only new short lemma run; the accepted original forty-query tests are not replayed.
4. Only after Root accepts this exact-source lemma result, use ARTIFACT_REQUEST.json once. The original three input files and complete source/runtime identities are checked before and after. The original five properties, all 181 queries and their diagnostics must pass and be retained. The shared validator limit remains 60000 ms and the H limit remains 120 seconds. Root retains a timeout, partial output or UNKNOWN as a failed result.

## Exact private layout

Old source_v1 and source_partition_v1 remain unmodified. The new Core model is loaded through a real copied hepta package at source_carry_v1; no __file__ substitution, monkeypatch, stub, removed import or shortened checker identity list is used.
The new output paths are carry_lemma_run_v1 and artifact_carry_run_v1 under the existing private root. The materializer never creates them. The standalone old proof files retain their exact bytes and nine-field metadata.

The complete 57-Python source inventory is in SOURCE_FREEZE.json. There are 54 unchanged copied files, the three reviewed source changes, and one non-Python freeze. MATERIAL.json carries only the three supplied source texts and the freeze; the remaining bytes are copied only after matching the original source pins. The normal installed MCP package and its environment are not changed.

## Resource and failure boundaries

Materialization: H60 seconds, internal work50 seconds, 256 MiB, CPU100/nice10. The stdin is exactly104682 bytes and is read under a262144-byte bound. Explicit content-read reservation upper3746394 bytes is below4 MiB. The source plus maximum262144-byte receipt writes at most1033674 bytes, below1 MiB. There are at most248 read calls including stdin,59 writes,309 explicit os.open calls,62 fsync calls and one extra file descriptor at a time. Metadata syscalls and interpreter startup are separately bounded by fixed paths and the H limit; they are not mislabeled as these content-read counts.

Lemma: H30 seconds/512 MiB; one12-second work deadline, four solver calls capped at2000 ms each. Native Z3 runs; target machine code never runs. Every query and diagnostic is retained before checking its expected result. A mismatch or UNKNOWN stops the sequence without a retry.

Artifact: H120 seconds/512 MiB; unchanged shared60-second validation deadline across models, first four obligations, partition plan, all174 cells, output retention and final identities. Successful output remains365 files including the final manifest. The checker preserves its64 MiB aggregate SMT budget and16 MiB per-query budget; the bootstrap preserves92 MiB pre-manifest admission. No cell or structural query is skipped.

MATERIALIZER_DELTA.patch uses the original fully recovered materialize_private_overlay.py (6639 bytes/SHA25698c5bf2d6b035da57f5e25790a1cde0b8e0ef4c462cb56e214bf44a463cbce3a) as its exact parent. The other two source deltas are in the review bundle and were independently reconstructed forward and reverse. All actual slots remain null.
