# Prospective outcome interpretation

The preregistered primary difference, global exact conditional CE (rho = 2), is +0.0016776562 for NDU minus conditional NLL. This is a small positive finite-cohort difference, with heterogeneous participant results. All three existing checkpoints were retained; no training, hyperparameter change, output selection or resampling followed scoring.

| Participant | CE difference | Expected missing accuracy difference | Exact-caption probability difference |
|---|---:|---:|---:|
| all | +0.0016776562 | +0.0057948298 | +0.0164969485 |
| P01 | +0.0179437623 | +0.0126718379 | -0.0011776897 |
| P13 | -0.0120839732 | -0.0113845927 | +0.0006334494 |
| P19 | +0.0194679286 | +0.0272589375 | +0.0423353819 |
| P27 | -0.0131403837 | -0.0100387710 | +0.0005715249 |
| P30 | -0.0012173249 | +0.0061351228 | +0.0286752362 |
| P31 | +0.0032584658 | +0.0101264442 | +0.0279437880 |

The global CE is computed after averaging the 48 conditional risk ratios; it is not the average of participant CEs. Three participant CEs increase and three decrease. The per-participant tables and same-seed output pairs are retained in full.

The actual three-seed bridge sample has lower missing accuracy for NDU (0.5164973144) than for conditional NLL (0.5201955067), although the exact expectations have the reverse order (0.5122495548 versus 0.5064547250). This difference is consistent with finite output sampling and illustrates why the exact-law primary endpoint was prespecified. MAP missing accuracy is also lower for NDU (0.5315927128 versus 0.5365116943); both MAP arms recover 6 of 48 full captions. The actual bridge full-caption counts are 16/144 and 15/144, respectively.

The local-mask arm also falls for NDU relative to conditional NLL. Optimizing the fully conditioned generator does not imply improvement under a different local inference law. Neither the primary difference nor these samples establish superiority for every metric, participant, or inference method.

The cohort is prospective relative to the documented historical selections: all 28 historical participants and 112 historical caption/input records were excluded, with a fixed six-participant quota and source-hash ranking. The annotation repository itself is public and has previously been used; no claim of universal external-data novelty, pretraining absence, or unknown-population significance is made. This addresses the earlier reused-cohort limitation only within this finite-model follow-up.

Source and predictions were published before scoring under the commits recorded in RESULTS_ZH.md. The scorer was frozen locally before target admission. All identities passed; the first scoring execution completed successfully. The second DP verifies all 144 exact model/context pairs, 80-digit decimal verifies all global and participant CE groups, and an independent edit-distance DP checks all 1,008 output rows. No target narration is reproduced in these score files.
