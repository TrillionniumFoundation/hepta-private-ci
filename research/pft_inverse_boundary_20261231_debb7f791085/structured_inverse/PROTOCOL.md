# Structured clean_d2 candidate protocol — awaiting independent review

Purpose: one target-specific structured candidate using the exact formulas in ../hcsn_structural_inverse_reduction.md. The old async source, freeze, history and outputs remain unchanged.

Target: exact clean_d2 decimals from the original target file. Same original parameter box, coordinate scales, maturity, coupon, 2^-48 storage grid and 1e-10 normalized root-distance tolerance as the actual async trajectory.

Measured prior baseline: original local-v2 async run reached target after26 coordinate events/29 complete point observations. Complete child CPU21.556816s, wall26.447009s; final posterior2.2009087678650662e-14; logical encoded bytes171152. These are one physical worker and seven logical owners. No speedup is claimed before this new execution. Its comparison will be to that particular execution, not to an optimized synchronous solver, real distributed network or LLM training.

Setup reuse: the already executed exact-binary whole-box q result provides the unchanged graph identity, q<.3 and exact center observation intervals. Its complete cost remains a separately reported setup cost (child CPU5.378357s, wall5.777305s); it is not silently made free or charged as a new graph evaluation. Target admission is recomputed exactly from these center intervals.

Candidate: 80-digit scalar mpmath arithmetic; analytic3D F Jacobian; F line search in projections of the original box; monotone safeguarded1D G/R solve; 3x3 linear elimination chosen from four rows; safeguarded1D secant in the original r range. Caps: F8 iterations/16 line-search trials, G12 iterations, r12 iterations,15000 scalar CDF calls, internal90 wall seconds. Candidate scalar results/pivot checks are numerical diagnostics, not outward interval bounds.

Final decisive gate: recover original seven coordinates; round to exact2^-48 grid; require the stored point in the original box; invoke the unchanged strict point_observer via unchanged instrumentation exactly once. Complete seven-observation rational endpoints and original exact A must give transformed residual/(1-.3)<=1e-10. No model capability or convergence outside this fixed box is claimed.

Accounting: scalar CDF/density calls, source A/B basis evaluations,3x3 solves, candidate determinants by stage; partial iterations; strict observer constructor/four-asset/seven-observation counts; complete-child wall/CPU/RSS, parent CPU and source identities. Distinct operation types will not be pooled into an undifferentiated oracle count.

Limits: one CPU affinity,512MiB address space,90/91 CPU seconds,120 wall seconds,8MiB per file,one attempt,no automatic retry. Preserve failures without changing the target, precision or tolerance.

Before execution, the root agent independently reviews this concrete script. No new user confirmation is needed because this review is part of the authorized active research.
