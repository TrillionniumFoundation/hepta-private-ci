# Independent mathematical review

Reviewer: inverse_theory, 2026-12-19. This is a static review; no independent test rerun or remote execution was performed.

Reviewed protocol SHA256: `653695805b93c479952381c1ec974110f0c940ed7679c36ddf194d946b2ee4f5`.
Reviewed script SHA256: `28c578bf62131377a98e61b2ad3c2dd1d460e0db14388fc365623b67d1acbae5`.
Reviewed RESULTS SHA256: `3f1ac7a72225ca57e38659a683c001885ca1d189466c33f4e64a11bd17c29edc`.
The actual protocol/script hashes agree with the identities embedded in RESULTS.

The weighted minimum-norm/KKT reduction is correct for disjoint parameter coordinates and fixed SPD block Q. Inconsistent targets give output projection, not an equality solution.
The data-row counterexample correctly retains the missing-cross-term distinction; the block-error root-sum-square bound is sharp.
The composite residual identity has the correct signs and includes local solves, Gram assembly error, installation error, Jacobian error and nonlinear remainder.
The metric-whitened formulation correctly rescales Jacobian errors and curvature; finite-dimensional assumptions and the additional infinite-dimensional requirements are explicit.
A small output residual alone does not certify minimum parameter energy, historical weight recovery or global nonlinear identification.

The revised independent SVD oracle and nullspace computation use sqrt(RCOND)=1e-6, aligned with the Gram eigenvalue cutoff 1e-12.
The binary32 word comparison now uses assert_array_equal rather than a floating tolerance; this matches its exact-byte claim.
RESULTS records six passing checks in 0.352331596 seconds. These are the author's execution results, not a second execution by this reviewer.
The derivation's remaining 0.186763-second sentence should be labeled as the first run or updated to the final recorded timing before freeze.

No mathematical blocker was found in the reviewed formulas or revised two implementation points. The standard linear algebra is correctly attributed; no physical owner, speedup, real-model or uniform-error guarantee is inferred from these synthetic checks.
