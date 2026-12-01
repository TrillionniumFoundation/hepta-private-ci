# Frozen CUDA comparison, December 1, 2026

Parent source: bba0205d677fb42bbecf570df7d08dc55883b30b. This extension tests the
same convex two-head first-passage objective as ../study.py on an actual T4.
It does not train a multimodal encoder or infer private hidden targets.

- Cases (unique observations, feature dimension): (8192,13), (65536,13),
  (65536,65). Seeds: 61001, 61027, 61043. Independent held-out keys: 8192.
- Each input has one sampled exact first-passage time or independent right
  censoring. Positive drift includes its defective hitting probability.
- Identical objective, boxes, ridge .0001, initialization, float64, and
  L-BFGS-B stopping rule. Analytical derivatives and PyTorch autograd use the
  same scalar loss. Order alternates by paired case; this is a small
  descriptive device benchmark, not a hardware-independent speed theorem.
- Time includes tensor preparation and every CPU optimizer / CUDA transfer.
  Data generation, Python imports and device initialization are recorded
  separately. Label acquisition and upstream encoder training are absent.
- Quality gate: both projected gradients <=1e-5, objective difference <1e-8,
  maximum held probability difference <1e-5, and independent NumPy objective
  error <1e-8. Finite-difference and independent CPU derivative checks precede
  training. Every failed gate stays in the artifact.
- CUDA must be present; an actual double-precision matrix product must return
  10416. Missing CUDA is a failure, not permission for silent CPU fallback.
- Publish all nine paired cases, source/data digests, true device identity,
  total wall time, optimizer calls, peak allocated memory and quality checks.
  Do not treat a speed difference on this head as a full-network BP result.

Reproduce: `python benchmark.py --device cuda --output result.json`.
CPU portability preflight: `python benchmark.py --device cpu --smoke`.
