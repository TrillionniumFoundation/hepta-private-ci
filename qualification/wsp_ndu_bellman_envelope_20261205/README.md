# TRAIN64 finite-cost Bellman envelope and cost-observation certificate

This archive establishes remaining **policy-class value**, using the already retained TRAIN64 graphs. It performs no new model forward, sampling, parameter edit, gradient step, or LP. The producer does optimize a policy: it runs 64 exact dynamic programs. Its policy may observe the world, the complete native State, and an additional accumulated Q32 cost. No claim is made that the existing 85-feature network or its 147 editable Q coordinates can realize it.

Both the producer and a separately implemented checker completed all 64 worlds, 29,215 native States, and 199,931 finite cost contexts. The checker passed 6,391,045 checks. The source graph domain, probability intervals, fee conversion, original checkpoint, and prior candidate are fixed before the producer runs.

## Results

All values below are dimensionless utility under the declared unit-discount, cost-only, clip-to-[-1,1] research objective. They are uniform means over the original 64 TRAIN roots. The exact fractions in the archived results are authoritative; displayed decimals are rounded for reading.

| Quantity | Certified lower | Certified upper |
| --- | ---: | ---: |
| Enriched policy-class optimum | 0.3522880392139093 | 0.35228803921660384 |
| Original trained608 policy | 0.2772890316130593 | 0.277289031615673 |
| Previously qualified joint91 policy | 0.2861772250941750 | 0.2861772250967431 |
| Optimal value minus original policy | 0.07499900759846499 | 0.07499900760354455 |
| Optimal value minus joint91 | 0.06611081411739483 | 0.06611081412242888 |

For each root, an optimal policy is allowed to retain either fixed policy. This permits truncating the *optimal-value gap* lower bound at zero. It does not permit truncating the guarantee for the particular policy selected by maximizing the lower Bellman bound. Its untruncated mean guaranteed gains are 0.07499900759823634 versus original and 0.06611081411716618 versus joint91. Six roots have negative interval lower guarantees for this selected policy, while 58 are positive; no all-root or all-state noninferiority is inferred from the mean.

In 43 native States, the selected lower-bound policy changes its action with the additional cost. All 43 have at least one pair of contexts where different actions are *strictly* optimal even after the enclosing probability uncertainty; there are 302 such pairs. At the fixed lexicographically first example (world 3, State 6), WAIT is strictly optimal at additional cost zero and SUBMIT0 is strictly optimal at cost 569083167 / 2^32. SUBMIT0/1 are task labels, not authenticated financial Call/Put contracts.

The separately checked observation corollary strengthens this example. For any identical first-action distribution at the two costs, its worst-context regret is at least 0.0005787870104390958 (rounded display). For a deterministic cost-blind first action it is at least 0.0006284819731234104. This remains true even if subsequent decisions are granted optimal cost-aware control. The extra cost is distinct from the existing native State.charges feature. These are contexts in the qualification closure seeded at every State; the result does not prove that a real C=0 root trajectory visits both with positive probability. It is not a root-average or market-loss bound.

## What the proof computes

Every native State starts at cost zero. The domain is then closed under **all legal edges**, adding the exact RN-even Q32 fee of each observed F64 fee. It retains distinct costs instead of merging them. The DAG is evaluated in strict reverse tick order.

For a terminal action, realized payoff atoms {-1,0,+1} are reduced by the accumulated cost and clipped *before* taking their posterior expectation. A continuation action goes to the child at the accumulated cost plus its fee; it does not subtract the fee a second time.

For each action, exact probability-simplex minimization of child lower values gives its lower bound; maximization of child upper values gives its upper bound. The Bellman envelope takes the maximum across legal actions. The lower policy chooses the action with largest lower value, breaking ties by the original action index. Its subsolution guarantee and the upper supersolution hold for every single, source-bound consistent law inside the qualified probability intervals. Treating interval rows independently only makes the bounds more conservative when physical parameters are shared.

The original fixed policy is separately propagated through the same domain. Every exact root interval equals the prior native NDU result. The joint91 root intervals are read from that already verified, hash-bound result; no new joint91 model call occurs here.

The new producer uses exact Fraction simplex **vertex enumeration**. The independent implementation imports neither the producer nor its helpers: it decodes IEEE words itself, uses exact **greedy mass allocation**, reconstructs the full closure, and checks every Bellman equality, chosen action, baseline value, diagnostic, and aggregate.

## Timing and identities

| Execution | Actual wall time | Work |
| --- | ---: | --- |
| Producer H1a24477ad83-e37d-d742 | 14.931841714 s | 64 policy DPs; 199,931 exact contexts |
| Independent checker H1a2447cbfa0-e37d-d7b5 | 13.971231842 s | 6,391,045 independent checks |
| Observation corollary | Recorded in its result | Algebra on one already fixed witness; no new DP |

Both primary executions used one ROG CPU and a 1 GiB memory limit. No GPU was allocated. The declared producer caps and both actual resource receipts are retained. Compilation, training, LLM search, market evaluation, and application of a patch are absent from this experiment.

Key SHA256 identities:

- Producer PLAN: ac25e36c352ca97b75093fad9f379d8477a259589164f6f420a572470d972694
- Producer source: 0a05bfe50bb41897f06bc5e0fb985fbb99c7f9f2f3ada6c0e121e218502d1c5e
- Producer RESULT: 91867e50ee82168deb42055fe9f142cec2c26a5e1e5962136bdd5a8c7ec40d78
- Independent PLAN: 107c3acde589791569ced3c0931c1f0f63923254554326b9e8a41a215aab61cf
- Independent source: 4c6a5fdb63bfaac065c3159476ab0894dda567a55e0f5738815a5a0588b718a8
- Independent RESULT: a16b1c1531d39c02b76d9f149b49ffa9a16374b9634eaa9733f32bf3de7a701e
- True trained checkpoint: 608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937
- Fixed hybrid reference: 776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7
- Prior joint91 candidate: 1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead

The reference uses normalized physical rows and the previously TRAIN-fitted observation decoder. It is not an authenticated market law or an exact reproduction of the historical raw-law training Oracle.

## Archive and replay

The producer directory preserves all nine frozen source/plan/control files and all 257 output files, including every complete compressed Fraction certificate and cost diagnostic. The independent directory preserves its original preseal version, 24 arithmetic controls, explicit metadata-only successor, execution receipts, final proof, and observation corollary. Frozen files and their original wording have not been rewritten.

Run `python verify_archive.py` for standard-library archive validation: exact file identities, gzip payload identities, complete certificate rows, exact root/aggregate comparisons, and the corollary arithmetic. This is a storage/readback check, not a replacement for the independent Bellman proof over the physical graphs.

Full numerical replay also requires the 32 original request/response pairs listed in `INPUT_GRAPH_MANIFEST.json`. Their exact bytes remain at the pinned ROG locations. PR8034 at commit d6cc22589a7ab173265e80e5e90fe771b482c021 retains their original SHA/path manifest and the prior complete result in reconstructible semantic form. The large graph streams themselves are not included in that Git archive or duplicated here. This archive includes the prior complete result compressed without loss, and lists all graph bytes/hashes. It does not claim that Git alone reconstructs omitted raw graphs or performs a new forward.

On the retained host, use the original frozen PLAN and source paths for a separately identified replay; do not overwrite the original output directory. The second checker can validate the preserved certificates without running a neural model. Relocation requires an explicit path-mapping execution successor; never silently edit the frozen PLAN or its hash. No replay is necessary to inspect the already completed proof and full exact evidence.

## Limits relevant to weight editing

This is a TRAIN-domain, finite-cost, enriched-observation policy envelope. It is not a weight-space optimum, a representability proof, an automatically accepted edit, an all-real-cost optimum, a fresh holdout, a priced net-return estimate, or deployment authority. Existing linear and NDU guards remain separate and unchanged.

The observation obstruction explains one type of failure that more gradient steps cannot repair when the inputs truly remain identical. It does not prove that the current network cannot improve at its C=0 roots. The useful next decisions are to check the state contract and parameter-class feasibility before spending more training compute, while evaluating any actual proposal under the same protected-state and cost-domain contract.

