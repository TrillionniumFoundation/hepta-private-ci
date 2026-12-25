# Frozen full-backpropagation secondary baseline

Completed once, exit 0. The original E6 tanh encoder and three continuation heads were trained with manual NumPy backpropagation for exactly **4,096 full-batch Adam updates**. All 4,287 editable words changed. Preparation, finite-difference qualification, fitting and checkpoint construction consumed **10.865969008 CPU seconds**, including **5.542640973 seconds** in fitting, under the 240-second hard CPU limit. Source-freeze construction separately consumed 0.010093739 CPU seconds. There were no failed fit attempts, retries, hyperparameter searches or new-world evaluations.

## Fixed comparison

This is a secondary comparison specified after fresh2 entropy already existed, according to the user's ordering declaration, and before any fresh2 outcome access by this worker. Fresh1 was already exposed. It is outside the original 12-candidate family and 96 primary comparisons. `RESULT.public.json` is the completed fit summary; it contains no fresh2 qualification or model-quality acceptance claim.

| Editable block | Shape | Words |
| --- | --- | ---: |
| W1 | 48 × 85 | 4,080 |
| b1 | 48 | 48 |
| First three W2 rows | 3 × 48 | 144 |
| First three b2 entries | 3 | 3 |
| Explicit risk coefficients | 3 × 4 | 12 |
| Total | | **4,287** |

The 159-dimensional affine class is contained in this class in real arithmetic by holding W1 and b1 fixed. This is a comparison between different parameter counts and different optimization problems. No nonlinear global-optimality guarantee is asserted.

## Source-bound input and objective

Training used only the original 177 worlds: 1,052 fixed teacher-support states and 2,765 adjustable teacher-versus-legal-competitor constraints. The original constraint matrix, right-hand sides and weights were rebuilt and matched byte-for-byte. Margin remains `2^-20`; each constraint retains weight `1/(177 * its world's adjustable constraint count)`; there is no added regularizer.

Original `Actor.represent` constructs the 85 inputs from 43 public features, 33 belief-mass entries and nine bank entries. Its renewal tables and confusion data remain fixed and do not depend on edited network tensors. All 1,052 reconstructed original single-state hidden/output rows matched the original cached words exactly. The original physical state's `charges` feature is preserved; canonical fee remains a separate explicit risk feature.

At every gradient step, the encoder is recomputed as `tanh(X @ W1.T + b1)` and the three outputs as `hidden @ W2[:3].T + b2[:3] + risk_features @ coefficients.T`. The hinge uses the saved original rhs and the signed difference between new continuation outputs and saved original continuation outputs. Initial objective equals the original zero159 objective, `0.0056285508236391954`. The fixed step-4096 objective is **0.0013108783936485685**. Earlier checkpoints are retained as a trace and were not used to select the final checkpoint.

Adam uses learning rate 0.01, beta1 0.9, beta2 0.999 and epsilon `1e-8`. Every step projects the joint displacement from original E6 plus zero extras to `float(708199901541993/1125899906842624) * (1-2^-40)`. Final displacement norm is approximately `0.6290078693827796`. An exact Fraction check of the serialized checkpoint words relative to original checkpoint words proves that the joint squared norm is within the original radius squared.

## Numerical qualification

The deterministic four-row synthetic fixture checks 15 central-difference coordinates across all five blocks plus one full-vector direction. Maximum coordinate error was `9.992484812683389e-13`; directional error was `2.282991504176657e-13`. This used one synthetic backward call and 32 finite-difference forward calls, counted separately from **4,096 real training encoder backward calls**.

Batch-versus-original-single-state initial output discrepancy was at most `5.551115123125783e-16`; the direct159 subspace check differed by at most `6.551562677786782e-16`. Both were below the predeclared `1e-12` tolerance. These checks do not establish action equivalence on untested worlds.

## Frozen outputs and decoder contract

`run1/PARAMETERS_FROZEN.json` was written at `2026-12-25T11:31:54.484437+00:00`, after all 4,096 steps and before this worker accessed fresh2 data. Its SHA-256 is `9cd7e0b92a46bdf496a60c98bbcf5a5a6c34cee6968241a43e6422ce74e50faf`.

`run1/PARAMETERS.f64le` contains 4,287 little-endian F64 words in the table order. SHA-256: `241581305a9e1de799f54e33388a98f241f41fac31cf4871fe4a0a332398e45c`. `DELTA.f64le` contains the corresponding F64 differences from initialization. `CHECKPOINT.private.json.gz` preserves the original complete checkpoint and changes only the four specified network slices. The additional 12 weights are in `RISK_COEFFICIENTS.f64le`. Exact identities for all four artifacts are in the freeze receipt.

Evaluation must use the fixed analytic terminal decoder and learned-law posterior. The original fourth head's parameter words are preserved, but its learned sigmoid is not the terminal decoder for this experiment. `core.decode` supplies the declared single-state analytic decoder for comparison; an evaluation protocol may separately designate the original Actor's single-state F64 continuation output as authoritative.

## Reproduction and retained evidence

All source and input identities were frozen in `SOURCE_FREEZE.json` before preparation and fitting. With the same verified private inputs supplied through `INPUTS.private.json`, the executed fit command was:

```bash
python -B run.py --output run1
```

`run1` already exists and the runner refuses to overwrite it. A separately authorized reproduction must use a new output directory. `ATTEMPTS.private.jsonl` retains the single exit-0 attempt; raw result, preparation evidence, row mapping, training fixture and step trace remain private under `run1`. No runtime, native source, global code, Library, Git or deployment changes were made.
