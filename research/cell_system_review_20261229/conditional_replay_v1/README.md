# Frozen conditional comparison: actual ROG result

This is the missing comparison of the unchanged conditional controller. The only new scientific command was the original `conditional_ndu_control_20261229.compare`. It completed once on ROG, job `1a2c179d17c-49c7-14e1a`, exit 0, without timeout. No training, actor update, repeat qualification, new DP search, or repeat 296-policy HCSN replay ran.

## Frozen inputs and scope

Scientific source ref: `8062c188d558b116635b6491d886f3ea558ce719`. The original conditional source freeze is `09b7548a4f91ec9cb556973c24aaa4bee686862799bf2f4ee0f49c43a75f3ed7`; all 19 bound source hashes matched. `EXACT_SCIENTIFIC_SOURCES.json` lists them without changing the original freeze.

The reused actual replay was published at fixed `fb4bb534f9fbb6f133a0f092e74ce516e75b2cb7`. Its report SHA is `f97ddb4d46a34ad2cf1cc526034e8fce17da540b1f962081448d80bb78a8155d`, covering 4 seeds × 37 already observed contexts × raw/refined = 296 actual HCSN policies. All 14 published replay artifacts were checked against their manifest, including the saved NPZ. The reused conditional qualification SHA is `ca12bb08c9a09ce8df017930e96dfbc03cd26b28db62fb096f38d1cb653a7742`.

The nine original actor/assessment artifacts were copied byte-for-byte from the original ROG directory; no checkpoint was reconstructed from a summary. The original 296 report/NPZ and all nine actor inputs were unchanged afterward. Continuous choices were sealed before the frozen compare code decoded old integer-oracle values. These are file identity and recorded ordering checks, not an independently immutable registration service.

The new comparison uses the frozen analytic `PolicyBatch` for conditional and corrected policies. The prior actual Torch replay remains evidence for the original raw/refined policies; it is not a new actual-flow replay of every new conditional policy.

## Actual numerical results

| Item | Observed result |
|---|---:|
| Cold decisions | 61: 24 original train + 36 observed development + 1 known regression |
| Warm decisions / forced original SLSQP | 148 / 148 |
| Raw and late-only diagnoses | 244 |
| Integer policy scores | 1184; old K12/K24 oracle values reused |
| Largest conditional observed gap | 1.8509660275217573e-13, target 1e-8 |
| Largest forced SLSQP observed gap | 7.775029518918358e-7, target 1e-5 |
| SLSQP optimizer/target successes | 148 / 148 |
| SLSQP function calls / iterations | 702 / 677; maximum 8 iterations |
| Largest train mean-value reconstruction error | 0 |
| Largest warm/cold value difference | 2.220446049250313e-16 |
| Largest SLSQP/cold value difference | 4.879430193227563e-13 |

The read-only saved-array review found exact agreement with original raw policies, original copied raw/refined integer regrets, and `old_oracle_value - new_value`. Shapes, finite values, carry constraints, and the continuous seal were checked. The complete and “partial” continuous NPZ files are byte-identical because execution completed; both original filenames remain preserved.

The old raw actor gates remain failed: heldout failure counts 31, 28, 28, 26; the historical 113 heldout + 4 known SLSQP triggers and 31 untriggered heldout cases are unchanged. This new comparison deliberately forces SLSQP on all 148 observed cases as specified by its existing protocol.

## Costs and limits of comparison

| Method, observed 37 contexts | Calls | Policy evaluations | Total seconds | Median seconds/call |
|---|---:|---:|---:|---:|
| Cold | 37 | 268 | 0.0928197190 | 0.0027055520 |
| Warm, four seeds | 148 | 1059 | 0.3764106680 | 0.0027384135 |
| Forced SLSQP, four seeds | 148 | 998 | 0.4129039630 | 0.0025084140 |

Warm initialization is not established as faster. It used more evaluations than SLSQP and had a larger median in this single run; the numerical targets also differ. Cold has 37 calls here because it is deterministic; its values are repeated across seed axes only for aligned integer tables.

SLSQP's 998 counts comprise 702 optimizer function calls plus 296 before/after evaluations. An additional 148 comparison-verification evaluations sit outside those timed refinement calls. Full comparison also includes 488 raw/late batch policy evaluations, 1184 integer scores, and 457 evaluations for all 61 cold contexts. The resulting 4334 per-policy evaluation count is a source-derived accounting figure, not a hardware-operation count.

The compare report clock is 1.583972422 s; its subprocess including imports/startup took 2.422920045 s. The launcher recorded 2.476773640 s before subsequent archive/transfer work. Native-tool latency, retrieval, review, and the failed 60-second cloud-readiness probe are additional costs. Actual controls were one CPU affinity, single-thread environment, 512 MiB address-space limit, and 60-second scientific timeout; peak child RSS was 84,996 KiB. Python 3.12.3, NumPy 2.3.5, and the existing original-run SciPy 1.18.1 overlay were used. No package or environment was modified. The earlier image-venv SciPy metadata failure and cloud-readiness timeout remain recorded.

## Integer regret: retain the non-improvement

Means below use only 36 observed development contexts × four seeds.

| K | Original raw | Original gated refined | New cold/warm/forced SLSQP | New late-only |
|---|---:|---:|---:|---:|
| 12 | 0.01929919961 | 0.0005512787423 | 0.0006034485014 | 0.002819624319 |
| 24 | 0.01773034679 | 0.0002117142947 | 0.0001833015227 | 0.002285688125 |

The new three solved families have identical saved integer regrets in this run. K12 mean regret is worse than the original gated-refined result; K24 improves. A better continuous solution does not guarantee a better value after the fixed rounding rule. Tiny negative recorded regrets down to -1.1102230246251565e-16 are within the original F64 tolerance, not negative mathematical regret.

Late-only corrections increased saved value in all 244 cases, but residuals need not decrease. The detailed review retains descriptive counts and their reporting threshold; they are not a new acceptance gate.

These are fixed-model F64 observations on already observed contexts, not a fresh heldout result, a complete floating-point proof, or formal Cell/natural-decoder deployment adoption.

## Publication packaging and restoration

The raw `run1/comparison/COMPARISON.json` is 1,051,260 bytes. Publish `run1/comparison/COMPARISON.json.gz` instead: gzip level 9, mtime 0, no embedded filename. `PACKAGING.json` records both identities.

- Raw SHA-256: `561d54ce2835218f14a6082516a291b3c25b18cc5e75f9ab762ec7991a3ec280`.
- Gzip: 179,077 bytes; SHA-256 `dc87fa35ee7eb4e5531ff577ac5ced2db8adcf9783512f7e854a9c23d5f492c6`.
- Original complete ZIP: 245,098 bytes; SHA-256 `b48f8e4adba37dbffc5f85b13b398bb80f0a3e8ac11a911a6376054bf2407a5c`.

Decompress into a separate review directory and check the raw byte count and SHA before reading it. The original `OUTPUT_MANIFEST.json` remains unchanged and describes logical restored raw paths; do not replace its raw JSON identity with a gzip identity. The complete ZIP restores the exact original run tree, including executed launcher sources before root formatting. Formatting a current source copy does not change those historical executed identities.

Large artifacts are available as Git blobs, without any branch/ref update:
- Gzip: `70fc6dd68aa805a51505f34357ca1882d9a24d9f`.
- Original ZIP: `38424dc65a169a804ff433e4dc24f20ad6b1efa9`.

Root owns final formatting, review, and publication. The worker did not run Rust, format source, commit, or push.
