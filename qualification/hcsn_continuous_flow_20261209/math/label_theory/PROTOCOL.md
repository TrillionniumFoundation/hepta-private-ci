# Local mathematical checks for task labels and stationary HX heads

This is a deterministic construction on the existing baseline controller. It does not train an encoder, access a task dataset or use remote compute. Run from the parent of this directory with Python, NumPy, SciPy and mpmath installed.

    python -B label_theory/verify.py

The default writes JSON to stdout. To save a fresh result use an unused filename within this directory.

    python -B label_theory/verify.py --out RESULT.json

The script checks the SHA-256 of the direct-edit manifest and its 30 inputs before loading the financial code. The previous protocol's training targets are unused. Its binary64 cost endpoints, normalizations, fixed cell parameters and gain triangle are inherited. The reference uses 80 decimal digits and the existing independent stationary cost oracle. The baseline observation is the binary64 value 0.08. The checks are numerical diagnostics, with no interval arithmetic claim. Samples are constructed to test theorems, so they carry no out-of-sample accuracy information.

## Cases and criteria

1. Compare both components of the exact primitive from normalized cost 0 to 0.2, 0.5, 0.6, 0.601, 0.8 and 1 with direct quadrature in the threshold coordinate. Absolute error must be below 1e-45.
2. At gains (0.25, 0.25), roots 0.2, 0.5 and 0.8, and each binary endpoint label, compare the three partial derivatives of the loss and nine entries of the analytic Hessian to central differences of the loss and gradient. Step 1e-12, maximum absolute error below 1e-18. Verify both KL bounds, the centered gain derivative signs and their invariance to binary label. Also check the three-class simplex example with probabilities (0.2, 0.3, 0.5), common logit offset 0.4 and the same gains. Check the sum, KKT residual and gradient / Hessian by central differences in all nine coordinates.
3. At shared cut 0.5, construct two heads with exact roots 0.600 and 0.601 and gains (0.75, 0.125) and (0.125, 0.125). Demand a reversed score margin larger than 0.02, both scores positive, the opposite physical boundary order to the root order and reproduction by the unmodified binary64 solver to 1e-10 in score and normalized root. Check a shared-gain control on the same roots, plus a separated pair with roots 0.2 and 0.8 at heterogeneous gains.
4. Use one Bernoulli population of mean 0.8, gains (0.25, 0.25) and intercept penalty 0.25 times half the intercept squared. A unique penalized optimum must miss the raw mean by over 0.01. Its first-order residual must be below 1e-40. Confirm the unpenalized centered loss strictly decreases in the direction of the predicted vertex at the tested interior points. No gain interpretation is inferred from this example.

An exception or failed criterion produces a failing exit code. The program refuses to overwrite saved evidence.
