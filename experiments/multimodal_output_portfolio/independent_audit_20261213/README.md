# Independent audit of NDU output control

User date: 2026-12-13 (America/New_York).

This directory contains an independent mathematical audit and extensions of
the existing multimodal output research. It is not a replacement for V7–V10.

Source anchors:

- Main implementation: `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`.
- V7/V8 research: `54d88766abcdf72399b77e1e2dcf93a24a2adacf`.
- V9/V10 research: `b06697dcd64f41ab740f00a82ea3be3b0047927a`.

The latest research already contains real media training, conditional control,
native HIA kernels, and explicit negative results. Main's two-row V6 fixture
does not describe the completion of those unmerged research branches.

## Mathematical calibration

`analytic_checks.py` implements a small strictly concave portfolio problem with
nonnegative weights and residual cash, a random-initial-law Doob counterexample,
and an analytic Gaussian control oracle. `test_analytic_checks.py` compares them
with independent scalar formulas, rational arithmetic, SciPy SLSQP, quadrature,
and finite-difference HJB residuals. No test output is a natural-media quality
measurement or a proof of global optimization of a neural network.

```sh
python -m unittest -v test_analytic_checks
python analytic_checks.py
```

NumPy and SciPy are required. There is no network access or model download in
these checks. The known target in the Gaussian oracle is part of that declared
mathematical problem; real inference cannot use unknown evaluation labels.

## Interpretation

Input encoding, learned generation dynamics, utility estimation, and resource
control are separate obligations. Exact optimization of a supplied finite model
establishes a result for that model. It does not establish correct conditional
probabilities, semantic generation, physical compute efficiency, or generalization.
The full audit and experiment records in this directory keep those claims separate.
