# Complete V1 paired evaluation of the actual BVLS candidate

The actual candidate improved balanced accuracy but failed the predeclared Brier-gain threshold. The original parent was retained. No candidate next-use was dispatched.

## Original result

| Metric | Parent | Candidate | Candidate improvement |
| --- | --- | --- | --- |
| Subject/class-balanced Brier score | 0.25000388071936747 | 0.24937363315770023 | 0.0006302475616672422 |
| Subject/class-balanced accuracy | 0.4724096225412015 | 0.7466330599225336 | 0.2742234373813321 |

The unchanged gate requires Brier gain strictly greater than `1/512 = 0.001953125` and balanced-accuracy change at least `-1/50`. The accuracy condition passed and the Brier condition failed. The exact Brier improvement is `467162309982400933 / 741236203669841510400`; the exact accuracy change is `36107 / 131670`. All exact integer fields are preserved in the original JSON text; binary64 JSON parsers must not round those large integers before verification.

The original decision is `NUMERIC_REJECT`; the retained outcome is `CANDIDATE_REJECTED_PARENT_RETAINED`. Thresholds, candidate identity, input order and window count were not changed after observing the result.

## Actual bounded work

| Item | Observed value |
| --- | --- |
| HeptaRuntime job | `1a2ac1f4b52-d253-24497` |
| Parent / candidate windows | 135 / 135 |
| Chunks per head | 64 + 64 + 7 |
| Actual Reader calls | 270 |
| Actual label-file opens | 1 |
| New native / solver / E calls | 0 / 0 / 0 |
| Observed wall time | 117.882905714 s |
| Observed complete-tree CPU time | 93.219951000 s |
| Recorded phase peak memory | 208,764,928 bytes |
| Recorded retained unit output | 13,652,029 bytes |
| Ledger phases / unresolved phases | 10 / 0 |
| Original outer completion | exit 0, complete and durable output |

The new evaluation had one prospective 1200-second budget. It retained the original profile and lease without renewal. The previous sixteen-window observation was not reused as a full validation population. All six original A2 invocations were rechecked and both complete prediction groups were durably retained before the sole V1 label-file read. The conditional 271st call would have used the accepted candidate's actual owner selection and the predeclared first V1 window; rejection kept the executed count at 270.

The last internal timing sample excludes terminal-write/exit tails. Physical writes remain unknown. The original generic ledger's `recorded_costs_complete` and `scientific_completion_established` flags remain false. This independent evaluation does not close or relabel the historical formal StudyChain.

## Source closure and original controls

The full manifest has 93 members: all 90 source members from [the bounded integration](../learning_bvls_v1/README.md) unchanged, plus the three files in `source/`. `SOURCE_MANIFEST.json` is the exact actual manifest. `ASSEMBLY.json` records how to materialize this closure from the published base and overlay. The original inputs and explicit new GO are preserved in `evidence/` with their actual source and output bindings.

V2 changes only the controller's standard-device rule relative to the unexecuted V1: `Popen(stdin=DEVNULL)` may open the actual non-symlink Linux `/dev/null` character device `(1,3)` with noncreating, nontruncating `O_RDWR`. Old ordinary files remain immutable. The six exact A2 dispatches, original clock, source identities, single label access and conditional next-use still have their fixed checks.

## Next research question

The candidate's continuous surrogate optimum is already tightly verified, while its Brier score remains close to 0.25. The observed accuracy/Brier separation makes output amplitude, feature scale, regularization and actual Reader arithmetic concrete diagnostic targets. It does not by itself establish which mechanism caused the small Brier improvement. A revised method requires an explicit new training-only selection rule and fresh validation; this V1 observation remains part of its development history.

The retained parent owner is the actual selection from the third parent chunk. Future work must start from that observed result, preserving the actual owner/receipt chain. No accepted candidate, new utility, deployment authority or RSI is inferred from this rejected update.
