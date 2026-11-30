# Completed new graph-posterior factorial

One frozen execution on the original five parents and 32 GEN worlds per parent completed, with all 160 worlds retained. This newly recomputes four policies from the original cached H, original KEEP head and original graph posterior. It does not replay or reconstruct missing historical Bank83 score archives.

## Four arms

KEEP uses the original head. SIGN swaps the original terminal pair to the graph-posterior direction, retaining its exact maximum score. CONF uses the new posterior terminal confidence with the original terminal direction. FULL replaces both. All arms retain the original continuation and STOP score words, graph, fees and ordering. Lowest-action tie handling is unchanged.

SIGN/KEEP and CONF/FULL have identical continuation-versus-termination classes, full occupancy arrays and expense words in all 160 worlds. The original terminal-payoff dominance premises hold throughout. These are separately checked structural and execution facts, not an assumption that a generic probability calibration must improve task utility.

## Results

Equal-world mean utility: KEEP 0.2377466527289763; SIGN 0.2383131793284697; CONF 0.23735753747879315; FULL 0.23831429802046555.

| Parent | SIGN mean delta | Negative worlds | CONF mean delta | Negative worlds | FULL mean delta | Negative worlds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 11 | 0.001134269624 | 0 | -0.000006983319 | 2 | 0.001127286305 | 2 |
| 23 | 0.000250324392 | 0 | -0.003301248940 | 7 | -0.001079449401 | 6 |
| 37 | 0.000416860621 | 0 | -0.005290935306 | 9 | -0.004894380121 | 8 |
| 53 | 0.000718491575 | 0 | 0.001311825914 | 3 | 0.002030317489 | 2 |
| 71 | 0.000312686785 | 0 | 0.005341765400 | 3 | 0.005654452186 | 3 |

SIGN has no negative world and unchanged expense words. CONF has 24 negative worlds and FULL has 21. The worst CONF/FULL change is -0.06350551292103546. In parent 37, CONF increases mean terminal reward by 0.0061677480148228355 but increases mean expense by 0.0114586833206053, producing a negative mean utility change. More accurate posterior confidence changes the continuation threshold and can incur excessive cost under a fixed Q head. SIGN isolates terminal direction without that change. FULL's slightly higher pooled mean does not remove its negative tails.

All per-world scalar outcomes, score/action/occupancy commitments and recorded-word contrasts are in the exact JSONL bytes encoded by WORLD_SCALARS.jsonl.gz.base64; WORLD_SCALARS_ENCODING.json binds all three representations. ACTUAL_SUMMARY contains parent and pooled exact Fraction summaries. Fractions are arithmetic on recorded F64 utility words, not exact-DAG policy evaluations.

## Work and evidence

The execution completed 160 cached-head calls on 72,374 rows and 640 ordered-F64 policy DP/occupancy evaluations, plus 160 exact graph validations. It performed no hidden forward, semantic forward, graph generation, optimization, gradient, parameter edit, new-world draw or entropy draw. The 320 `saved_reports_reused` are KEEP/FULL reports computed immediately before SIGN/CONF in this same execution, not historical results.

The original child was reaped with exit0 and complete wait4 CPU 5.0335659999999995 seconds. Parent CPU through its final snapshot was 0.559806 seconds; combined CPU was 5.593372 seconds and whole wall was 5.914380756003084 seconds. Final receipt/exit tail was not separately measured. The original external tool exit0 was observed. Cleanup requires the subreaper's ECHILD observation; a live-child `None` observation is never accepted as empty.

RESULTS.zip is 10,977,445 bytes with SHA256 86bac9f8ef2ef4640d7fbca7b7cf6e046250da746df114c0fc36eb6a2674d046. Its 326 members passed complete CRC, size, SHA and external-byte checks. A separate readback authenticated all 3,680 arrays and policy-class/occupancy/fee invariants using 0 new forward or DP calls, costing 0.673669561 CPU and 0.674341411999194 wall seconds. Private arrays are retained in the complete archive.

This is an own-law mechanism result on historical worlds. It does not establish a realizable update to the original network, fresh-world generalization or financial performance. The frozen source, original request, all input and output commitments, actual process results and cost boundaries are linked in PROVENANCE.json. No executable source or target was changed after review and seven public controls.
