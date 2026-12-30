# Coupled credit in a stable two-cell circuit

This package qualifies a small recurrent derivative contract before a native HIA implementation. It contains a finite, deterministic arithmetic experiment, not a claim of improved agent performance, biological fidelity, or RSI. The analytic counterexample is known before execution. The 1,152 rows are a predefined stress set, not independent observations from a population.

## Frozen system and comparisons

For two scalar cells, with exogenous input and fixed coupling,

\[
h_{t+1}=Ah_t+\operatorname{diag}(\theta)x_t,
\quad A=\begin{pmatrix}1/2&3/8\\-3/8&1/2\end{pmatrix},
\quad h_0=0,\quad y=h_{T,2},\quad L=(y-r)^2/2.
\]

The exact joint sensitivity is

\[
S_{t+1}=AS_t+\operatorname{diag}(x_t),\quad S_0=0,
\qquad \nabla_\theta L=(y-r)S_{T,2,:}.
\]

The tested local approximation keeps only each cell's diagonal trace, `d_i[t+1]=A_ii*d_i[t]+x_i[t]`, then broadcasts the same scalar output error to both traces: `g_i=(y-r)*d_i`. A separate diagnostic uses the correct direct readout with those same incomplete traces: `g=(0,(y-r)*d_2)`. This separates an incorrect readout mapping from omitted cross-cell paths. A scalar learning signal is compatible with exact learning when its eligibility already carries the appropriate output sensitivity; the experiment does not reject scalar modulation in general.

The Fraction central difference uses state-only rollouts and no sensitivity recurrence. The output is linear in theta and the loss is quadratic, so its central difference equals the true gradient for every nonzero rational epsilon, without a truncation remainder. Binary64 central differences are a numerical diagnostic with tolerances frozen in `PROTOCOL.json`.

The fixed grid is 32 horizons, four input families, three parameter pairs, and three targets. The families and all constants are defined in the protocol and code before the full sweep. Every method receives the same full forward state and terminal error. There is no candidate search, training-set selection, early stopping, or result-dependent case removal.

## Stability and the update guarantee

The infinity norm of A is 7/8. For bounded inputs `|x_i| <= 1` and a fixed finite theta,

\[
\|h_t\|_\infty\le8\|\theta\|_\infty(1-(7/8)^t),
\qquad \|S_t\|_\infty\le8(1-(7/8)^t).
\]

Also `A^T A=(25/64)I`, so the spectral norm is 5/8. Therefore

\[
\|S_t\|_2\le\frac83(1-(5/8)^t),
\qquad \|S_{T,2,:}\|_2^2\le64/9.
\]

For `s=S[T][1,:]`, an exact step of size eta changes the scalar residual to `(1-eta*||s||^2)*(y-r)`. The frozen `eta=1/4` gives `eta*||s||^2 <= 16/9 < 2`. Thus exact-gradient updates strictly decrease loss whenever the gradient is nonzero and leave it unchanged when the gradient is zero. This guarantee uses the specific fixed linear model and step size. It does not assert that arbitrary exact-gradient step sizes or adaptive unbounded parameters are stable.

## Predeclared analytic counterexample

Take `T=2`, `x[0]=(1,0)`, `x[1]=(0,0)`, `theta=(1,0)`, and target zero. Then

| Quantity | Exact value |
| --- | --- |
| Final output | -3/8 |
| Initial loss | 9/128 |
| True gradient | (9/64, 0) |
| Diagonal trace plus broadcast gradient | (-3/16, 0) |
| Diagonal trace with direct readout | (0, 0) |
| Loss change after broadcast update, eta=1/4 | +3537/524288 |
| Loss change after exact update, eta=1/4 | -40743/8388608 |

For any positive eta, the broadcast update makes `theta_1=1+3*eta/16`; its loss is `(9/128)*(1+3*eta/16)^2`, strictly larger than before. The exact step produces `(9/128)*(1-9*eta/64)^2`, strictly smaller for `0 < eta < 128/9`. This is an algebraic counterexample, not an empirically discovered special case. A contractive state transition does not determine whether an approximation assigns the correct sign to a parameter's downstream effect.

## Implication for the next HIA recurrent-training contract

The useful deliverable is a known-answer reference for a joint Jacobian interface:

- Each forward transition must bind its state and parameter versions to `J_h=partial F/partial h` and `J_theta=partial F/partial theta` for that same transition. Directed cross-cell edges are included.
- A sensitivity update must implement `S_next=J_h*S+J_theta`, or explicitly identify which paths an approximation omits. Calling a diagonal trace exact would violate this contract.
- The readout derivative and terminal learning signal must reference the same committed trajectory, output, target, and numeric profile. Reward, output error, and a correctly mapped loss derivative are different quantities.
- Topology and parameter cutover must reset or prove a migration of sensitivity state. Owner receipts must bind the recurrent state and its derivative state to the same generation and sequence.
- Native fixed-point qualification must add rounding, accumulation bounds, and long-horizon numerical error checks. This Python reference does not exercise native HIA, dynamic topology, nonlinear derivatives, or the production owner.

Exact dense sensitivities are a small reference baseline. Their general storage is proportional to state width times parameter count; this two-cell result does not establish that full exact recurrence is affordable for a large circuit. Approximation choice requires its own bounded tests and task evidence.

## Reproduction and provenance

Only Python standard-library modules are required. Run the two disclosed development cases with:

```bash
python3 -B qualification/cell-coupled-credit/coupled_credit.py development
```

The full sweep must wait for a pushed freeze commit. `FREEZE.json` records the exact source/protocol/document hashes. Substitute that commit and the SHA256 of `FREEZE.json`:

```bash
python3 -B qualification/cell-coupled-credit/coupled_credit.py execute \
  --freeze-commit FREEZE_COMMIT --freeze-sha256 FREEZE_SHA256
```

The runner verifies every frozen file against both its working copy and the specified Git commit. Remote push verification is the parent workflow's responsibility and is not claimed by the runner. It writes every rational result into `results/raw_rows.jsonl`, aggregate checks and approximation failures into `results/summary.json`, the analytic case into `results/counterexample.json`, and provenance/output hashes into `results/EXECUTION_MANIFEST.json`. Existing results are never overwritten. An interrupted or failed execution remains visible; a revision or rerun requires an explicitly documented amendment and a separate preserved result directory.

The operation counters include the coupled recurrence, all four exact finite-difference rollouts, all four floating finite-difference rollouts, and all three update evaluations per row. Wall and process CPU time are scoped to this execution. They are not a durable project-wide trial or compute ledger.
