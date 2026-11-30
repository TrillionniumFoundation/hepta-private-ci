# Shared-alpha ray bounds on original Hepta Neuron checkpoints

## Actual result

The complete original twenty-interval cover now has an upper bound of **0.2534218023212183**, compared with **0.3019491337045922** before this study. The unchanged authenticated incumbent is **0.23065749044398426**. The remaining bound gap is **0.022764311877234034**, a **68.06875134857158%** reduction. Twelve intervals are dominated by the existing incumbent; eight remain unresolved.

This is a tighter bound, not a new candidate or quality gain. It covers four original readout-edit rays for fit53 and the same thirty-two historical GEN worlds. It neither proves the best point on those rays nor a global optimum in all 147 readout coordinates. All original candidates and the fixed Belief49 channel remain unchanged.

| Original ray | Complete intervals | Original upper | New upper | Dominated intervals |
| --- | ---: | ---: | ---: | ---: |
| RAW_DIRECT | 8 | 0.301114069989302 | 0.242364775614473 | 5 |
| RAW_GD | 2 | 0.301949133704592 | 0.253421802321218 | 0 |
| ALIGNED_DIRECT | 8 | 0.301504694989302 | 0.241635928872501 | 6 |
| ALIGNED_GD | 2 | 0.301902258704592 | 0.249631596631777 | 1 |

The means above are exact rational sums of the original ordered-F64 DP words, subsequently formatted as decimals. The source numerical assumptions remain conditional: the pinned 49-product reduction, round-to-nearest with gradual underflow, and the original ordered acyclic-value computation.

## What changed mathematically

An independent coordinate box discards the fact that all 147 edited weights share one alpha. For each hidden row and action, the new component retains the exact affine center `a + b*alpha` and an exact rational roundoff allowance. The allowance covers interpolation, multiplication, the literal49 reduction, subnormal absolute error, and finite-intermediate admission. It does not require the actual score to be monotone in alpha; a manufactured cancellation counterexample explicitly violates that assumption.

Intersecting this envelope with the original independent box can remove impossible actions. The unchanged tie-aware action rule and ordered upper-value DP then propagate the stronger bounds. The detailed proof is in `source/THEORY.md`. The original independent bound remains part of the intersection, and a conflict refuses pruning.

## Completed work and retained failures

The first frozen execution contained four independent owners. Both two-interval rays completed. The two eight-interval rays each completed seven intervals before reaching their fixed 110-CPU-second body budget during the last interval. Both failed owners were fully reaped; their statuses remain FAILED. All 128 complete per-world coefficient archives and eighteen complete interval artifacts were retained.

A separately frozen continuation read the original complete archives, authenticated the known failures and their completed prefixes, and decoded the already calculated coefficients. It computed only the final interval of each unfinished ray. It did not rebuild coefficients or rerun the seven completed intervals. The two continuation owners completed in externally waited 4.643952 and 4.794950 CPU seconds.

The complete six-owner computation cost is **326.113757 CPU seconds**, including the two budget failures. Its source-bound result composition verified **180 retained member files and 120 arrays**, reproduced every interval mean from its saved initial-value words, and checked the complete nonoverlapping cover. The reader cost was **0.671865763 cumulative self CPU seconds** and **0.5611491379968356 wall seconds**; the differing scopes include interpreter/import CPU before its body wall timer. The reader performed zero new model, head, hidden, or DP calls. Neither budget caps nor nested body times are added as spent independent cost.

The initial seven manufactured numerical controls passed, with externally waited 0.121219 CPU seconds. The continuation received a separate static source/custody review; it reused the unchanged numerical core instead of repeating those controls.

## Reproducibility and source boundaries

- Initial frozen source: [c56c7b36](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c56c7b36afd784e9a524eddf08064f68b7f1e573/qualification/wsp_affine_ray_bound_20261130).
- Frozen continuation: [a9c0f68b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a9c0f68bac0bb22f59b26a15bf34da2273604afb/qualification/wsp_affine_ray_bound_20261130/continuation_v2).
- Independently implemented Rust numerical core: [hepta-runtime 5bdd9002](https://github.com/TrillionniumFoundation/hepta-runtime/tree/5bdd9002a02f6efed341eff4108af24396dd8274/qualification/renewal_affine_ray_envelope_20261130).

The public files contain our source, proofs, commitments, and aggregate outcomes. Original checkpoint tensors, hidden arrays, per-state masks and values, graph payloads, and input locations remain in the complete private evidence package. No new neural training, parameter write, candidate selection, fresh-world draw, or production adoption occurs in this study.

The current bound still lets different actions at one state, and actions at different states, choose incompatible alpha values inside an interval. A next refinement can intersect all necessary affine rival comparisons at a single state, including strict tie conditions and the existence of an actual represented F64 parameter. That is a separate method and is not included in the result reported here.
