# One-probe comparison: budget and baseline decision

**Decision:** Do not run the 32-by-25 calibration inside one 2-GiB job. No comparison was launched. The one-episode native trace and the post hoc byte audit are actual measurements; the frozen-policy comparison remains a draft.

## Quantity and sample

The four main policies are an independently calibrated fixed pair, a selector that only sees the input masks, the frozen actor, and one-probe. Evaluation uses the same freshly sampled public class across arms, with independent within-arm siblings; simulation never supplies a delivered child. Keep `CALIBRATION` distinct from `EVALUATION`, freeze global and stratum schedules after all 32 calibration blocks, then evaluate all 32 registered blocks without screening. Require at least four complete calibration blocks in a stratum; otherwise use the predeclared global schedule. These are new draws from the same small synthetic catalog, not generalization to new sources.

An actual delivery has two deployed decisions and one terminal codec. Its single terminal kernel score is not recursive NDU. Separately, a J=4 two-layer value readout needs 4+16 deployed transitions and 16 terminal codecs per public evaluation root; planner work is extra. With `C=2q/(1+q)`, the estimator uses independent factors `(1-X_j)/2` in a truncated product sum. Conditional expectation is the corresponding fourth-degree polynomial. The population root-reciprocal approximation is biased upward by at most **283/259200 = 0.001091821**. The certificate concerns the model-defined finite law before floating-point effects. It is not the error bar on an empirical estimate. True global utility is 1/E[C_root], not the average of per-root inverses.

For four fixed policies and six paired comparisons, the preregisterable 95% simultaneous Hoeffding half-width for a 32-block paired reciprocal difference is **0.12348**, including the deterministic approximation bound. Therefore this pilot can measure routing and cost but is not powered to establish a small positive utility gain. Do not condition later sample size or success declarations on the present one-episode outcome.

## Measured and unavoidable bytes

The original single H2 episode contained 1,550 files / 57,531,948 raw bytes. A deterministic gzip-6 USTAR of the complete original tree measured **9,149,222 bytes** in a counting sink; this result did not replace the original durable tree. Fixed catalog bytes alone were 40,597,729; source, model and associated fixed receipts 14,498,627. The measured native run cost 4.155 wall seconds / 2.777 CPU seconds before indexing; these are neither per-transition costs nor a hard upper bound for a larger run.

Every one of the 240 typed public packets was checked: the six separately cloned FP64 image/audio/video values and masks total **77,824 bytes** before tokens. The draft as written retains them once in each deployed transition packet and in each separate leaf START packet. At a leaf, the native fixed-shape generation packet also stores 44,608 tensor bytes (three raw Gaussian arrays, the 63- and 17-way text probabilities, and the owned emission RNG state), plus a 2,092-byte PCM WAV. These files and tensors are not zero-cost just because posterior targets or schedules repeat.

A 32-block calibration over all 25 two-action schedules produces 16,000 deployed transitions and 12,800 terminal codecs. Counting only the items above gives **2,839,091,200 raw bytes**, before most data, source/model/index, any archives, and any transfer copies. It already violates 2 GiB. Extrapolating the smallest old measured core and codec subtrees would suggest 5.03 GB, but this is a comparison of layouts, **not** a guaranteed size. The original one-episode compression ratio cannot certify a whole study under the 128 MiB export cap. Without an independently reviewed all-attempted shard plan, exact retention, and per-task capacity, the comparison is blocked on execution resources. A shared planning quota also does not imply equal realized wall time or useful delivered samples. Report raw resource vectors and calibration amortization separately.

## Existing strong fixed comparator

The old, actual SELECTION table covered **44 models, 34,496 requests, 49 schedules**. It included the same hepta17 initial parameter hash and all 25 current two-content-action pairs. Its selected schedule was empty at service credit 65, text at 90, and shared at 115/140/190. The old service clock allowed an eventual STOP and optimized a service-only **terminal exponential moment**; none of those selected schedules is a two-action positive-flow policy as deployed here. The table has no validated input-only selector for the new recursive objective.

There is a legitimate zero-new-calibration **transfer comparator**: if selection is restricted in advance to the old table's 25 legal length-two pairs, the best old terminal-service statistic was candidate 26, **text then image** (old CE 0.8158067324; 16 old requests). This can be frozen before the new evaluation and reported with its true provenance. It cannot be called the optimum fixed schedule for the new NDU, and comparing against it cannot close the global/per-input calibration study. This review opened the original SELECTION record, not TEST.

## Original evidence (SHA256)

- Single native result: `b0dc35da3868bc756e11f16afdffc792acd5a035056163cbc86350b217ff115d`; complete raw index: `d5bc4993ab89fe66924f0103993cb0341a36a6fc10af6db763009abb80e8b6c4`.
- Actual size audit: `dfc89d50fde4381e3da01b080d1abb0302caf68a57ac0787092872a19685db1c`; 240-case resource and baseline recheck: `4273b37caeb0853c326dbd5fd85aac5bcaf27ca80ecb3705434b5ab5f56deaed`.
- Old raw SELECTION.json: `7aefcdc98886125517dfe1cf00119725944a6e36fa3df9a510ab2077c81f20ff` (2,732,850 bytes); old model state: `c6bdc0649541a2062f41470b7dc2501015db09d9390ebd3faf223fd96fd88966`.
- Pure recursive reference result: `4e0fea95b6f9b0dfa36354897782bdd8a4b1e05822067338dbf9e1cec4188731`; comparison design draft: `fb16a84007151efddda5205897000020b0238c633092c6d58b08b86b34519e5e`.
