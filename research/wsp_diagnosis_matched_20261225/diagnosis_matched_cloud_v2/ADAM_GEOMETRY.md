# Why this frozen projected Adam is not a strong constrained optimizer

The executed baseline is exactly `torch.optim.Adam` on the shared quadratic in D, followed by Euclidean sphere normalization after each step. The moments remain unprojected. Its correctness qualification checked the implementation against an independent NumPy reference; it did not prove that this optimizer solves the constrained problem.

For a constant positive diagonal preconditioner P, a fixed point of normalization of D − αP∇J can require P∇J to be parallel to D. The sphere KKT condition instead requires ∇J + μD = 0. These conditions need not coincide. With Adam, a constant gradient gives the same issue through its componentwise moment normalization. A decreasing learning rate is not, by itself, a correction of this metric mismatch.

## Exact positive-epsilon counterexample

Let R = 1 and e > 0. Set G = eI, N = e(21/10, 24/5), and D = (3/5, 4/5). Then the gradient is e(−3/2, −4). If Adam epsilon is e, constant-gradient moments started at zero have bias-corrected first moment g and second moment g² at every step. Therefore g/(|g| + e) = −D. For any positive step, D − αg/(|g| + e) = (1 + α)D, and Euclidean sphere projection returns D exactly. Yet the two ratios g_i/D_i are −5e/2 and −5e; no single KKT multiplier exists.

This example also obeys the active-radius condition R ≤ ||N||/(2||G||F). Its quadratic is isotropic, so the exact minimizer is the source-independent initialization N/||N||. A non-scalar Adam preconditioned first step can leave that minimizer. This is a mathematical counterexample, not another model run. The numerical inward factor used by the implementation is a separate small perturbation; the exact example explains the underlying projection mismatch, not an assertion of bitwise identity for that code.

## What was actually observed

All six executed Adam finals have higher shared training loss than their retained first step and than the reconstructed initialization. The original traces only retain powers of two and the final step. Their minimum is a **minimum of retained trace points**, not a claimed minimum over all 1024 updates. No first-step or trace-minimum model was selected using validation or test results.

Consequently the measured direct-versus-Adam result applies to this frozen baseline. It does not establish superiority over optimized Adam, metric-consistent projection, ordinary projected gradient descent, or model training in general. The independent exact lower bound remains useful: it establishes how far each actual retained candidate lies from the same quadratic optimum.

The next research revision must keep this result intact, freeze a stable ball-projected gradient rule before any new fits, preserve the original H/T/R and parameter sets, and report any extra surrogate evaluations or new model calls separately.
