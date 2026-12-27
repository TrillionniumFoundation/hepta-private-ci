# Two-channel common descent with retained shared controls

This independent follow-up addresses the observed Risk deterioration under an
aggregate-only loss. It reuses the exact frozen feasible-target arrays, original
initial parameters, two input coordinates, six stored parameters, four retained
free coordinates and 64-step horizon. Earlier results and sources remain intact.

The rule is the established two-objective minimum-norm gradient combination,
documented in [Sener and Koltun, NeurIPS 2018, Section 3.2, equation (4)](https://proceedings.neurips.cc/paper/2018/file/432aca3a1e345e339f35a30c8f65edce-Paper.pdf).
We use the actual full-trajectory gradients in the retained parameter subspace,
not that paper's representation-level upper-bound approximation. This is a
gradient method, even though it uses forward sensitivities and makes no VJP call.

`THEORY.md` proves the common-descent inequality and states its differentiability
and numerical limits. `pareto.py` computes the segment projection and returns a
stateless update suggestion. `qualify.py` runs the fixed protocol in
`PROTOCOL.json`, with no change to the frozen dynamics or derivative code.

## Fixed execution

After static review, invoke once from the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/pareto_shared_control_20261227/qualify.py --out tools/hcsn/pareto_shared_control_20261227/results/prespecified
```

The output directory must be new. The main budget is eight iterations, with
candidate alpha initially one and at most sixteen halvings. There is no direction
normalization, trust clipping or per-channel rescaling. Both actual channel SSEs
must pass their own Armijo and resolvable-decrease checks. A failed search returns
the unchanged parameters and stops; it does not trigger a target/weight sweep.

Two fixed negative controls are included and counted: opposite analytic
gradients giving a zero combination, and a faulted derivative sign tested
against actual free replays. The latter uses a fresh Trace made by the original
factory, not a manually re-signed modified record. Sixteen zero-input retained
steps are independently replayed before and after main fitting.

`QUALIFICATION.json` retains the protocol, source/evidence identities, every
coefficient and candidate, channel losses, retention and complete work. The NPZ
retains exact input/target bytes, initial/final states and predictions, accepted
loss/parameter paths and retained trajectories. Failure records preserve partial
work and are not silently overwritten. Dependencies are the frozen Python
modules, NumPy and SciPy; no GPU or dataset download is needed.

`passed` means the fixed procedural, gate and accounting checks succeeded. It
does not require any accepted main update, and does not mean a global optimum
was reached. Inspect both channels and the rejection reasons. A computed zero
combination is not a global Pareto or NDU proof; finite line-search rejection is
not even a stationarity proof. The exact zero-combination theorem is only a
first-order statement on the retained affine subspace.

This is one synthetic adaptive follow-up. No novelty, gradient-free training,
speed advantage, real-data performance, generalization, global NDU/optimality or
multimodal superiority is claimed. Results are preserved even if common-descent
progress is negligible or the main run immediately refuses to update.
