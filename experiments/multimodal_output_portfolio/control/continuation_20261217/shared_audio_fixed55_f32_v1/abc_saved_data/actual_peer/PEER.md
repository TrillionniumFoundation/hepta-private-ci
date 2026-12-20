# Fixed55 A/B/C actual saved-data peer

## Conclusion and scope

The complete 22-file output is internally consistent in this review's declared scope: 390,194 bytes, all 21 manifest members plus the manifest, and 2,697 independent byte/JSON/exact-rational checks passed. The producer reports COMPLETE_SAVED_DATA_DECOMPOSITION for 16 contexts and 304 occurrences. This peer recomputed aggregations from saved SSE integers, saved leaf counts and saved quality fractions; it did not recompute any PCM SSE, decode audio, calculate feedback, invoke Hamilton allocation, import or execute the producer, or run a model, optimizer, exponent, logarithm, sampler or remote process.

The development decline is already present in the formal integer residual B = A + z55 under A's saved law. The actual C correction has a small negative pooled net contribution. The saved law-shift term is exactly zero in every context. This is an exact decomposition of the frozen sample; it does not establish a population generalization result or a causal account of every floating-point operation.

## Bound inputs and provenance

The executed producer SOURCE.original.py is 30,170 bytes, Git bb4007a84f63693938292bf6b09ee2ef1ff8adec, SHA256 b4a503928c0fbd7267ceb704eab76dafa23daffae1c069c19396231a3272fddd. INPUT.original.json is 46,832 bytes, Git e011688dfc069a693b13739747c434775ceeb096, SHA256 4ff3d544ed89bbb64844f43ec6fbd858e88d5f5ba5b755621ab7065ec8b31e19. These match the prepared originals previously reviewed in DELIVERY 3127138f8335c959f6fa2241b31732290620336a.

A is checkpoint SHA256 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8. C is fixed55 checkpoint SHA256 583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5. B is the formal, unclamped integer array A + z55; it is not a generated neural checkpoint. The original quality floors remain those frozen against 95899.

The actual RESULT.json is 1,909 bytes, SHA256 fa71aa3cf679d772d5a6a1c49f25cc765bc96a9d7b392585e21411b4a079cffe; ARTIFACT_MANIFEST.json is 3,441 bytes, SHA256 ef93806d150979096fcc0772e5c14bd1e6bbe2e37730d898b2b342745909a9ee. REPORT.json lists every member's size, SHA256 and computed Git object identity. A computed identity in that table does not assert that the corresponding original was independently published as a Git blob.

ROOT reported normal session24025/chunk981f38, exit 0 and complete=true. This peer did not separately retrieve the external tool terminal. The saved receipt reports exit 0, complete=true, CPU 14.417748263 seconds and wall 16.09213910299877 seconds. The RESULT's 91,207 checks are its pre-publication count; ROOT's stdout reports 91,361 after publication. Neither is substituted for this peer's 2,697 checks.

## Exact decomposition and two measures

For each paired occurrence, define Dideal = SSE_A - SSE_B, Dactual = SSE_A - SSE_C, and correction = Dactual - Dideal = SSE_B - SSE_C. These equalities and every 16-context SUM were independently checked using the saved integer fields.

The policy measure uses the complete saved 73-leaf count law. The canonical uniform measure, mu73, averages the 73 stored terminal records; it is not a uniform average over the 19 audio occurrences. The quality scale is K = 16,000 * 65,535^2. Consequently a weighted SSE reduction D becomes quality change D/K. The additional law term is sum((w_C - w_A) * q_C).

Each row below is a cohort mean over eight contexts, rather than an unnormalized sum:

| Saved quantity | Training | Development |
| --- | ---: | ---: |
| Ideal SSE reduction under A law | 10552034573/1024 | -1928771601/512 |
| Actual SSE reduction under A law | 10552034573/1024 | -3857552423/1024 |
| Actual-minus-ideal correction under A law | 0 | -9221/1024 |
| Ideal SSE reduction under mu73 | 1489339627/146 | -1127831307/292 |
| Actual SSE reduction under mu73 | 1489339627/146 | -3862456 |
| Correction under mu73 | 0 | -5845/292 |
| Quality law-shift term | 0 | 0 |

The actual development quality change under its own saved policy law is exactly -3857552423/70366596710400000; under mu73 it is -482807/8589672450000. Both are negative, and they are different measures. Equality of A/C law within a context does not make the policy weights uniform.

The ratio of the magnitude of the pooled net A-law correction to the magnitude of the pooled ideal loss is 9221/3857543202. This is a net pooled ratio after cancellations. It does not bound every occurrence's relative error or establish that all local corrections are negligible.

## Development by context

All entries are saved, exactly recomputed A-law weighted SSE reductions. A positive number means smaller SSE; a negative number means larger SSE.

| Context | Ideal | Actual | Correction | Nonzero epsilon occurrences |
| --- | ---: | ---: | ---: | ---: |
| P03_26 | -663537227/128 | -1326862211/256 | 212243/256 | 5 |
| P26_30 | -675125303/128 | -84389899/16 | 6111/128 | 1 |
| P28_23 | -270794025/64 | -67698489/16 | 69/64 | 8 |
| P32_07 | -663805057/128 | -41487827/8 | -175/128 | 2 |
| P02_13 | -543029169/128 | -1086058299/256 | 39/256 | 2 |
| P11_21 | -34452477/64 | -137810809/256 | -901/256 | 2 |
| P04_26 | 279561433/64 | 279554743/64 | -3345/32 | 7 |
| P07_18 | -315169077/32 | -2521567827/256 | -215211/256 | 5 |

Seven development contexts have 19/19 negative actual occurrence gains; P04_26 has 19/19 positive gains. Thus the development total is 133 negative occurrences out of 152. Training has 19 negative occurrences, all in P06_02; the other seven training contexts each have 19 positive occurrences. The training count of 19 is confirmed for this actual fixed55 output, not inherited from the earlier 64-pair candidate.

The correction's sign can depend on the measure: P28_23 has +69/64 under A law but -888/73 under mu73; P11_21 has -901/256 under A law but +1156/73 under mu73. Those are weighted sums of the same saved occurrence differences, not law drift.

## Invariance, domain and attribution limits

All 304 stored formal-B domain flags are true and all 16 stored violation lists are empty. This peer verified their consistency with the complete output and the frozen producer contract. It did not perform a second PCM decode or a new range calculation; that distinction is retained in REPORT.json.

The saved training epsilon is zero at every occurrence, with zero correction. Development has 32 occurrences containing nonzero epsilon, totaling 34 sample words; the saved nonzero epsilon values are one signed PCM unit. There are 32 corresponding saved audio-feedback differences. Every development context therefore has direct_coordinate_realization_attribution_supported=false.

The inspected saved h words, head-input words, reference policy probabilities, integer counts, fee/path records and nonaudio hashes are equal between A and C across all 16 contexts. The saved full-history hashes change at nodes 5 and 6, as expected when audio bytes change, but no h/head-input word change was observed in these records. The conservative direct-attribution flag rejects attribution when feedback differs; it must not be paraphrased as evidence that h actually changed.

Epsilon is the realized C minus the formal integer B. The available intermediate records do not isolate affine arithmetic, tanh, PCM rounding and other numerical effects. Accordingly this peer does not label all epsilon as pure bias quantization error. It also does not infer a feedback-induced state change where the recorded h is equal.

## Interpretation and next decision boundary

The evidence separates three questions. The requested additive residual is realized exactly on the stored training occurrences. The training objective allowed a trade-off that left P06_02 worse while improving the cohort and satisfying the original recorded training gates. On development, even the formal residual already produces a net loss; the observed implementation correction adds a small pooled net loss and the measured law-shift contribution is zero. These observations locate the sample-level failure without proving which training modification will generalize.

Training's 19 negative occurrences do not logically explain development's 133 negative occurrences: the residual is shared, but the target-relative saved errors differ. No development threshold, seed, residual amplitude, candidate or acceptance gate was selected in this review. Any subsequent method must freeze its training-only choice and its implementation checks before another development observation. This peer makes no new CE, adoption, all-neural-class optimality, generalization, or deployment claim.

## Independent artifact and execution accounting

The independent reader is review_saved_actual.py; its REPORT.json contains all 2,697 checks, exact cohort/context summaries, the complete 22-member inventory and explicit scope fields. Its own saved-only run completed locally with exit 0 in 0.28554874299879884 seconds. Scientific SOURCE execution/import/AST, new PCM SSE/feedback/Hamilton/forward computation, exponent/logarithm, optimizer, sampling, remote process and ref write counts are all zero. The original scientific/decomposition output was not changed.
