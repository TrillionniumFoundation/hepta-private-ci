# Invertible margin/Risk geometry

On a declared compact boundary interval, **margin = x-b** and **Risk = P(x;b)** uniquely determine x and b. Their inverse remains differentiable at both spatial contacts.

Call and Risk continue to define the internal forces. Communication uses a different pair because Call/Risk alone has rank one at the lower contact. Two transmitted scalars do not reconstruct the third internal state v without additional known controls and a noiseless margin derivative.

## Deliverables

- [THEORY.md](THEORY.md): positive fixed-margin shape derivative, global injectivity, feasible image, inverse Jacobian, uniform perturbation bounds and known-input observability.
- [geometry.py](geometry.py): guarded encoder/decoder and stable positive derivative formula.
- [qualify.py](qualify.py), [QUALIFICATION.json](QUALIFICATION.json), [QUALIFICATION.npz](QUALIFICATION.npz): independent 90-digit formulas, round trips, finite differences, perturbations and complete grid values.
- [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md): separate mathematical and source review.

## Executed results

Forty cases cover both cost-box endpoints and both spatial contacts, together with stopped/interior/upper-extension points. Maximum independent first-partial discrepancy is 3.33e-16; state round-trip error is 3.33e-16; decoder scaled finite-difference discrepancy is 1.43e-9. The original uniform analytic lower bound is approximately 0.00118635, versus a recorded grid minimum of 0.0231398.

The grid is a diagnostic; the global result follows from the proof. A floating-point residual divided by the bound is an error indicator, not an outward rounding-error enclosure. Saved examples retain zero evaluated residual with nonzero round-trip error at machine precision.

The peer review derives a stronger optional endpoint bound. It has not replaced the qualified implementation or recorded numerical constant.

No data fitting or parameter updates occur here. Task quality, temporal learning, finite-bit communication and large-model advantage require their own evaluation.
