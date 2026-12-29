# Decoder-state cache: original failure, correction and executed qualification

The scientific cache keeps all 21 generation paths and the full differentiable state graph. It reuses a modality's decoder output only when that path carries the same unchanged modality state. It does not prune actions, detach tensors, replace the actor or alter the original causal run.

## Original execution history

1. Original owner `87519397195a2e55c86c5c4013432057e5df0c01`, request `109db62b7b9470f2b194c6774cd6407c764c55c6`, H `rog/1a2c0d2b213-49c7-1369b` exited 1. Its first candidate module load raised `ModuleNotFoundError: No module named 'support'`. The scientific main was not entered: zero model forward/backward calls. Its complete original reports and logs are retained under failed/.
2. A local stdlib-only import-path fixture reproduced a negative finder-cache condition after creating a previously nonexistent PYTHONPATH directory. This supports a mechanism for the old failure; the old process did not itself record that cache entry.
3. Corrected owner `7c05f7e53300cb6daf540629fa46612c17f22dee`, request `a69cd19992d670e62e656a60038723ffbc10051d`, uses a distinct root/key. It invalidates import caches after deployment, verifies the loaded module origin, and records the pre-invalidation cache state. The six scientific Python bodies, seeds, tolerances and work profile are unchanged.
4. Original corrected H `rog/1a2c0e0b7f9-49c7-138c5` exited 0, with complete durable logs, both EOFs and no automatic retry. Request digest `e048dd00d2876d3b7045fcb2ef0f544a5e0341a467f810854f7316e55350edda`; fingerprint string `16161410258420854075`.

The corrected process recorded cached_none=true before invalidation and the expected deployed support.py origin after it. Transport timeouts during later result retrieval were recovered by reading the same original file/version; no model run was repeated for retrieval.

## Qualified scientific scope

Two seeds and three objectives (NDU, risk neutral, fixed-mu) are compared, original versus cached. There were 4 initializations, 12 forwards, 12 backwards and zero updates, with synthetic batch 8 / dimension 768.

- All 307 original assertions passed.
- All six prediction, path-probability, actor-logit and objective-value comparisons were bitwise equal.
- Maximum recorded parameter-gradient error: 5.204170427930421e-18.
- Maximum recorded input-gradient error: 3.049318610115481e-20.
- NDU and risk-neutral cases retained all 29 parameter gradients. Fixed-mu retained 27 with the two actor gradients absent as intended.
- Original absolute/relative comparison rule: 2e-12 + 2e-11 times the larger absolute value.
- Total work: 1056 Linear calls, 101831136 forward weight MACs, 203662272 backward matrix-MAC reserve, 4040160 bias additions, 4001854 comparison cells and 72494496 tensor-hash bytes.
- The corrected qualifier's original elapsed time was 1.4396685920000891 seconds.

The cache reduces enumeration readouts from 84 to 24 and Linear calls from 118 to 58 per forward. Under the same declared batch/dimension, forward weight MACs decrease from 12909608 to 4062248, a 68.53314213723608% reduction. These are verified graph-work counts. Original always ran before cached in each comparison, so the recorded durations do not establish a randomized latency benchmark. The original causal inference path already decodes only once at termination; this cache does not claim a causal inference speedup.

## Independent root recovery

All five original successful files were recovered in full with stable before/after size, version and SHA256. ROOT_SAVED_RESULT_REVIEW.json records 1384 successful independent identity, domain, schedule and report-arithmetic checks. The original qualifier compared every coordinate. Gradient coordinates are not included in its report, so the root review checks the saved complete-domain summaries and maximum errors rather than claiming a second coordinate recomputation.

The source, proof, protocol and corrected owner are published at experiments/multimodal_output_portfolio/decoder_cache_q338_v1/. This qualification does not imply natural-data quality, HIA-native execution, global parameter optimality or closure of the overall multimodal-training goal.
