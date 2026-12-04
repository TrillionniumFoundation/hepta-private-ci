# Exact WAIT-head affine obstruction on already exposed supports

This is a post-outcome mathematical diagnosis, not a new efficacy evaluation. The original 64 schedules, oracle labels, native hidden words and fixed-B terminal scores have already been inspected. Both old bounded native-F64 certificates are public prior artifacts. Their 50 positive supports each use only WAIT coefficients 0..48, with tiny but nonzero residuals. That observation motivates this check; it is not itself an exact-nullspace proof.

## Fixed input and distinction

Use only q147_evidence.tar.gz (672711 bytes, SHA c05c7610f2a31e0a095d86c66ec5b69250aa78bb3aec58524dff4a0fff47cf32), specifically PROOF_INPUTS.json and the two original 50-row EXACT_VERIFICATION.json supports, in their existing row order. Neither rows nor labels may be selected anew. Original source/native/oracle provenance remains conditional on the prior qualification.

For each case, freeze the 49 native F64 hidden/bias words as exact rational constants and freeze the native STOP/PUT/CALL scores from that B as exact rational constants. WAIT is now an ideal real-arithmetic affine function of those constants with arbitrary real coefficients. The other two continuation heads may be arbitrary; ignoring them weakens necessary conditions.

If the fixed restricted-oracle unique target is WAIT, require h.w >= T. If it is the fixed terminal winner, require h.w <= T. T is the maximum fixed legal terminal score. These zero-margin inequalities are necessary, including with either tie convention. All selected oracle gaps must still exceed epsilon = 2^-20. Remove the original bounded-F64 dot-error relaxation and use the full affine coefficients, not displacements. This defines a distinct idealized class; it does not extend the old native rounding envelope to unbounded weights.

## Exactly one fixed algebraic attempt per case

1. Revalidate archive/member hashes, each native hidden/B/terminal/unique-target binding, and the equality of the old row to the new full-weight row shifted by the old anchor plus its original B=16 error envelope.
2. Write A with exactly 50 rows and 49 columns and b with the signed frozen T.
3. Fix the multiplier on the last original support row to 1. Solve the 49x49 system A[0:49]^T y[0:49] = -A[49]^T using deterministic fraction-free Bareiss elimination, first nonzero row pivot, then exact rational back substitution. There is one solve per case, no optimizer or alternate chart.
4. A singular fixed chart, a negative multiplier, zero multiplier sum, or a nonnegative weighted RHS is INCONCLUSIVE. Do not choose another support, chart, tolerance or scaling after failure.
5. If successful, normalize y to sum 1. Require exact rational A^T y = 0, y >= 0, and kappa = -y^T b > 0. Store all 50 rational multipliers, source row IDs, raw archive/member pins, exact kappa and row-data digest.
6. An independently written checker rederives signed h/T rows directly from the original native words and oracle intervals and checks the certificate without importing the solver or its row constructor. Retain corrupted-weight, nonzero-residual and forged-kappa rejection controls.

## Execution, limits and reporting

Seal PLAN, THEOREM, constructor, solver, checker and exact input pins before the real-data solves. Deterministic small fixtures may run before sealing; no real exact solve has run at seal time. One local CPU execution, <=120 CPU seconds, <=150 wall seconds, <=1 GiB address space. Zero native/model calls, zero schedule/world draws, zero optimization calls, zero candidate weights, zero live changes. Failure/unknown and timing are retained. No repeat of the historical LP/FISTA experiments.

Report precisely whether an ideal real WAIT head can satisfy all 50 necessary comparisons for each fixed hidden/B case. Successful infeasibility excludes reproducing all these strictly unique local targets (and therefore their local epsilon-oracle objective), not improving mean/root return. It does not prove a defect in one particular input feature, general NDU impossibility, or unbounded native-F64 impossibility.
