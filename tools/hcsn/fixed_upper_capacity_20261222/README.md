# Static capacity and explicit finite-anchor weights

The actual phase-network family contains a continuous sigmoidal subfamily. Under its stated nonzero-gain condition, classical sigmoidal approximation theory applies to its linear readouts. A separate construction directly realizes supplied finite input/target anchors with n-1 cells and explicit weights.

## Evidence

- [THEORY.md](THEORY.md): continuous-flow and finite-RK4 gain, uniformly bounded nonlinear remainder, and embedding into the actual margin/Risk head.
- [CONSTRUCTIVE.md](CONSTRUCTIVE.md): separating projection, exact rational remainder bound, explicit drive weights and target-difference head.
- [qualify_capacity.py](qualify_capacity.py), [QUALIFICATION.json](QUALIFICATION.json), [QUALIFICATION.npz](QUALIFICATION.npz): 45 synthetic cell forwards over M=1,2,3,4,5 and seven exact gain/stability checks. Maximum RK4 decomposition discrepancy is 2.69e-16 in the recorded scale.
- [constructive.py](constructive.py), [CONSTRUCTIVE_QUALIFICATION.json](CONSTRUCTIVE_QUALIFICATION.json), [CONSTRUCTIVE_QUALIFICATION.npz](CONSTRUCTIVE_QUALIFICATION.npz): eight supplied anchors, seven real network cells, three output coordinates. Initial anchor error is 2.22e-16; changing two targets by an algebraic head edit gives error 1.25e-16 and retains the other six to 2.22e-16.
- [QUALIFICATION_CORRECTION.md](QUALIFICATION_CORRECTION.md), [CORRECTION_REVIEW.json](CORRECTION_REVIEW.json): independent review corrected general-parameter rational arithmetic and complete construction-cost accounting. The original source and reports remain under original_qualification_v1. All original default arrays remain bitwise equal; the constructive NPZ is byte-for-byte identical.
- [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md): separate mathematical and source review, including the two corrected issues and the exact scope of the result.

The reference rational helper implements the qualified family with exact kappa=epsilon*gamma and positive gain. It uses exact rational multiplication and dt/M, while the actual dynamics are evaluated in binary64. The general mathematical argument has broader nonzero-gain conditions than this reference API.

Construction uses no neuron forward or reverse and no optimizer iterations; physics-box and channel setup are counted separately. Its 56 cell forwards evaluate the constructed network at the eight anchors. A later head edit uses the stored sample ordering and amplitude, with no neuron work.

## Cost and interpretation

The implemented all-pair separation verification makes construction O(n^2 d+nq+n log n) scalar operations, plus exact-rational bit costs and physics setup; a subsequent head edit is O(nq). Model width and inference cell count grow with n. Small projected gaps can require large weights. No generalization, finite-width efficiency, temporal-memory universality, training-time superiority or multimodal result follows from exact anchor interpolation.

The 0.1 model-time horizon is a mathematical duration, not elapsed research time. This package has read no real dataset and has not selected parameters against development accuracy.

## Reproduction

Use a new output directory:

```bash
python tools/hcsn/fixed_upper_capacity_20261222/qualify_capacity.py --out /tmp/hcsn-capacity-check
python tools/hcsn/fixed_upper_capacity_20261222/qualify_constructive.py --out /tmp/hcsn-capacity-check
```
