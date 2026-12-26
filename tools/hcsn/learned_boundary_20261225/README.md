# Learned boundary: true first passage, joint fitting, and identification

## Outcome

This research module jointly learns Brownian drift weights and a positive distance/boundary parameter from final-symbol supervision. It provides exact-real local derivatives, a stable scalar inverse for an explicitly supplied survival target, a terminal forward/backward likelihood, a conditional drift EM + observed-boundary descent solver, and a real Torch autodiff comparison.

The argument and limitations are in [PROOF_ZH.md](PROOF_ZH.md). **The membrane restarts every window; only the stored symbol persists.** The separately implemented persistent finite-grid model is in ../persistent_passage_20261225/.

## Established results

| Question | Result and limit |
|---|---|
| Can distance/boundary be trained with drift? | Yes in the declared fixed-noise independent-window model, from final labels. |
| Are boundary derivatives derivatives of genuine first-passage risk? | Yes; high-precision scalar references, dimensional checks, history enumeration, finite differences and genuine Torch gradients agree within recorded errors. |
| Can the earlier drift-only quadratic EM be reused unchanged for boundaries? | No. Its displacement augmentation has boundary-dependent support/base terms. The implemented boundary update uses observed likelihood. |
| Is distance/drift identifiable? | One window is insufficient. For known noise, two durations probing the same scalar pair give a globally injective probability map. The terminal network additionally needs design rank. |
| Is mixed GEM faster than direct joint fitting? | No in this panel: every GEM fit used all 160 calls and had worse test NLL than direct joint L-BFGS-B. |
| Is analytic differentiation faster than real AD? | The 40-pair CPU3 follow-up had AD/analytic median ratios of 1.127 wall time and 1.113 CPU time; analytic was faster in 30/40 pairs, with substantial dispersion. No foundation-model speed claim follows. |

## Source and evidence

- [boundary.py](boundary.py): risk/distance derivatives, monotone survival inverse, final-symbol likelihood, drift GEM and observed-boundary descent.
- [torch_backend.py](torch_backend.py): ordinary Torch autodiff through the same qualified likelihood, without a custom backward.
- [fit.py](fit.py): frozen single-thread comparison; only training objective selects parameters.
- [check.py](check.py) and [CHECKS_LOCAL.json](CHECKS_LOCAL.json): 63 scalar points, 9 dimensional points, 18 inversions, 6 joint-gradient points, 32 compatible enumerated histories, 120 monotone updates, and 10 rejections.
- [identify.py](identify.py) and [IDENTIFICATION_GENERAL.json](IDENTIFICATION_GENERAL.json): independent 90-digit checks supporting the two-window identification argument.
- [PROTOCOL.json](PROTOCOL.json): 4 seeds × 2 sizes × 2 starts × 4 methods. The earlier one-start protocol remains in [PROTOCOL_PRE_MULTI_START.json](PROTOCOL_PRE_MULTI_START.json); revision occurred before any fit.
- [PANEL_CPU.json](PANEL_CPU.json), [PANEL_CPU.stdout.jsonl](PANEL_CPU.stdout.jsonl), and [SUMMARY_CPU.json](SUMMARY_CPU.json): every fit/preflight, optimizer status, evaluation/time trace, data/source hash and environment.
- [TIMING_PROTOCOL.json](TIMING_PROTOCOL.json), [timing.py](timing.py), [TIMING_CPU3.json](TIMING_CPU3.json), and [TIMING_CPU3.stdout.json](TIMING_CPU3.stdout.json): timing-only follow-up motivated by the retained noisy first panel; no model, objective, optimizer, data, start or budget retuning.

The fixed first-passage dependency is ../first_passage_credit_20261225/first_passage.py from commit 829c8f4e7397e323ebed94058566d423aaaa2a6f, SHA256 e53528e5a2def00b00d2c39fee5f06e2455a6b1a95a1b61e1691cf87bd6fac83. Its identity is checked before import.

## Panel findings

For 2,048 training examples, mean held-out test NLL was 0.491113 for both joint analytic and joint AD L-BFGS-B, 0.499841 for hybrid GEM, and 0.501009 for the fixed-boundary ablation. At 512 examples the values were 0.492371, 0.492371, 0.501039 and 0.501900.

Joint boundary learning beat the fixed-boundary ablation in all 16 same-design/same-start comparisons. These are not 16 independent datasets: there are four generating seeds, two sizes and two starts. The synthetic generator contains a varying boundary, so this is a declared mechanism check.

Analytic/AD final objectives and test NLLs agreed within 1.12e-16. Real Torch preflight gradient discrepancy was at most 6.91e-17. Both use the same SciPy L-BFGS-B and objective; the comparator is not a finite-difference or deliberately weak baseline.

Common caps are 160 full-data evaluations, 64 outer iterations, and 15 training seconds. Evaluation types have different costs, so calls and time are both reported. Early convergence is not padded; GEM moments/backtracking/checks count. A cap interruption returns the best evaluated penalized training objective for every method and is not called convergence.

## Reproduction

Use a fresh working copy or a new evidence filename where the CLI permits one. Scripts refuse to overwrite evidence.

The complete panel actually used /workspace/scratch/4ee13ef21c5c/py/bin/python, Torch 2.10.0+cpu, NumPy 2.3.5 and SciPy 1.17.0. Mathematical references used mpmath 1.3.0. Set BLAS/OpenMP to one thread; fit.py sets thread variables before importing NumPy and sets Torch thread counts before timing.

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B check.py --out CHECKS_FRESH.json
    python -B identify.py
    python -B fit.py --out PANEL_FRESH.json

The timing follow-up uses retained PANEL_CPU.json and declared CPU3 affinity. It rejects unavailable CPU3 rather than silently changing protocol. Its process-time/wall-time clocks include model setup and solving; internal training time is also retained. Affinity reduces scheduling differences without eliminating other workloads or shared cache/memory effects.

## Remaining boundaries

The two-window theorem concerns observable risk probabilities for the same scalar pair. It does not prove global identification of arbitrary neural features, unknown noise, or every terminal-symbol design. Unknown noise has an explicit scale-invariance obstruction.

The inverse primitive needs a supplied probability target. Final labels do not expose all hidden branch targets, and no hidden truth is supplied to training. Analytic gradients and closed-form local risks do not themselves remove credit assignment.

This module does not establish the complete He–Xiong dual cash-flow model, deterministic free-boundary phase transitions, biological equivalence, production candidate acceptance, HIA floating-point training, or SNN/Transformer/full-modal superiority.
