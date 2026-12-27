# Supervised targets for a moving-implicit HCSN cell

This module connects external numeric supervision to the existing exact
control inverse. It addresses a small, explicit part of hidden-target discovery:
one cell, one step, a fixed affine head, and a squared-error objective.

## Interface and mathematical result

`targets.plan_targets(operator, before, current_pairs, head, goals)` takes
actual forward pairs `(margin, Risk)`, a head of shape `(3, outputs)` including
its intercept, and external task targets. It projects output residuals into
the head's attainable row space, limits the pair step, and checks the existing
strict geometric/control reachability conditions. It returns both the desired
pairs and their inverse drive/logit controls.

For residual `R` and linear head `A`, the direction is `D = R A^+`. With
`P = D A`, a reachable scale `0 < alpha <= 1` gives the real-arithmetic identity

`loss_before - loss_target = alpha * (2 - alpha) * ||P||_F^2`.

The implementation uses least squares, verifies the numerical projection
residual and loss identity, and rejects unresolved positive improvement.
`reachability='exact'` rejects goals outside the head range; the default
`'projected'` mode returns the irreducible output residual explicitly.
The full derivation is in [THEORY.md](THEORY.md).

The returned target is not an accepted model. Fit its controls with
[`AtomicEditor`](../sequential_preserved_edit_20261227/README.md), then replay
the actual task and retained trajectories. A head or feature change requires
new targets and an updated caller-owned version. The planner checks the actual
legacy module paths to avoid silently importing another research module named
`edit` or `implicit`.

## Reproduction

From the repository root, with NumPy, SciPy and mpmath installed:

```bash
python3 tools/hcsn/supervised_target_edit_20261227/qualify.py --output /tmp/hcsn_supervised_fresh.json
```

The destination must not already exist. `QUALIFICATION_current.json` binds the
final planner and the optimized sequential editor. `QUALIFICATION.json`
retains the earlier run against its then-current source hashes.

The twelve checks cover the projected loss identity, trust radius, independent
physical realization, actual task improvement, zero retained-trajectory drift,
no cell VJP calls, incompatible output goals, explicit rank deficiency,
constant heads, nonfinite targets, and exhausted retention capacity. They use
two deterministic synthetic regression examples and no real dataset.

In the retained run, squared task loss falls from `0.04992640313388681` to
approximately `0.03591025465248206`; the ideal target loss is
`0.03591025465137492`. Independent physical pair error is about `2.8e-17`;
after shared-weight fitting the anchor error is about `4.4e-12`. The retained
12-step state trajectory has zero observed drift. These are local functional
results, not a generalization or training-speed comparison.

The partial work ledger counts 4 setup/independent realization cell steps,
2 anchor steps, and 28 actual old/candidate evaluation steps: 34 in total,
with zero cell VJPs. Inverse geometry, SVD, failed target trials, source checks
and I/O also cost work and are not separately metered by these counters.

## Scope

The head stays fixed; the method neither chooses a multimodal encoder nor
solves deep temporal credit assignment. A target can be geometrically
reachable yet incompatible with shared affine weights or a saturated retain
space. The sequential editor rejects those cases and checks the real task
again before its in-process atomic state replacement.
