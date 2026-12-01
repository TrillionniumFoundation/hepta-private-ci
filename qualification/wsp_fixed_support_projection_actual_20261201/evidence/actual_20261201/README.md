# One fixed-support anchored projection: complete enlarged-domain witness

This study performed exactly one new rational equality projection on the original fit53 657-by-147 system. Its 48 support rows, anchored formulation, margin tau = 2^-52, deterministic rank handling, resource caps and acceptance rules were fixed in METHOD_FREEZE at commit 6ac039e before the supplemental fresh-prefix statistics were disclosed. The implementation and its four public controls were completed later. The method was not adjusted using that statistical result.

## Actual outcome

The selected 48 equations had exact rank 48. One correction to the unchanged old displacement produced 147 final binary64 words by directly rounding exact(q0 + delta). All 657 saved represented-delta INNER slacks are nonnegative; the smallest is approximately 1.0628909041408177e-14. The raw rational displacement also passes all 657 rows, with minimum slack approximately 1.0646973131996157e-14.

| Domain or gate | Result |
| --- | --- |
| All 657 represented INNER rows | PASS; zero negative rows |
| B0 coordinate box | PASS |
| B0 Euclidean ball | PASS |
| Original R0 Euclidean ball | FAIL |
| Represented displacement squared norm | Approximately 0.589907282925877 |
| Maximum absolute represented displacement coordinate | Approximately 0.18966065405175986 |

The exact scalar fractions are in RESULT.original.json and SUMMARY.json. Full raw and represented displacement vectors, the 147 final words, Gram/residual/pivot records and all 1,314 saved slacks remain in the private package.

## Meaning and limits

This is a feasible witness for the finite recorded sufficient INNER cell within the original source's B0 enclosure domain, conditional on the unchanged hidden features, fixed Belief head, terminal values and numerical-enclosure premises. The rational experiment does not requalify those numerical premises.

The witness is outside the old R0 ball. It therefore does not contradict the previously established nonnegative-dual exclusion inside that original ball. It does not establish the smallest possible enlargement, neural-network global optimality, a new oracle value, or model quality.

No complete checkpoint was built, no parameters were applied, and no head/model forward, DP, training, fresh-world generation or fresh-quality evaluation occurred. The projection itself is new exact optimization arithmetic, not zero computation.

## Qualification and ownership

The unchanged core is anchored_projection.py 18,133 bytes, SHA256 3c097f3cb63dc8095b460f6c3d3f000ccb3ab9782f8d3f80f95a2e67b376fc14. The exact final-word RN primitive is unchanged. Four public controls ran once in official run 46553022258 / job 142320994123 and all passed; original-input projection count was zero in those controls.

The one actual request was 4384064069f339985eebfe5b003832518426fe9526603a5b091741576fceb2c8 under frozen source 9d9d1e6f3561bd6a3e20fc2e594826c44cd8b935. The reviewed original owner reported SUCCEEDED, the leader was reaped, ECHILD established no remaining children, and the external process returned exit zero. No request was repeated.

The computation completed 1,179,472 counted rational primitives, reached a maximum retained Fraction size of 13,316 bits, derived 147 final words and checked all 657 rows in both representations. The unchanged caps were 2,000,000 primitives, 16,384 retained bits and the original 8,192-bit RN input gate.

The complete external wait4 measured 21.228528 CPU seconds and 21.32591135200346 wall seconds. The body and owner measurements in COSTS.json are nested and must not be added. Independent byte and stored-slack readback used 0.2285106 CPU seconds. The external final receipt write and interpreter tail are explicitly unmeasured.

The original science ZIP is 2,787,668 bytes, SHA256 6a7bea8176e1b55bb7f295eb130bb9632fae688e44bae0596221d1017fda7116. Its six members, manifest, whole CRC/SHA identities, 657-by-two saved slacks, and 147 saved words were independently checked without repeating A times delta, the projection, or any model/DP evaluation.
