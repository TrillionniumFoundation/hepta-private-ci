# Native HIA coupled state and sensitivity step

This package moves the fixed two-cell recurrence and its full 2-by-2 smooth sensitivity into one native HIA buffer call. It qualifies arithmetic and the relationship to the previously frozen Fraction reference. It does not implement a complete learner, BPTT, a state owner, or RSI.

## Mathematical object

The real-valued reference has fixed shared parameters theta, exogenous inputs x, and zero initial state and sensitivity:

\[
h_{t+1}=Ah_t+\operatorname{diag}(\theta)x_t,
\quad S_{t+1}=AS_t+\operatorname{diag}(x_t),
\quad A=\begin{pmatrix}1/2&3/8\\-3/8&1/2\end{pmatrix}.
\]

Here `S[i,j]` is the derivative of the smooth real-valued state coordinate i with respect to the shared parameter j. **The native S is a fixed-point approximation to that smooth-model sensitivity. It is not the derivative of the rounded discrete implementation.** A rounded program is not differentiated by silently treating rounding as an identity operation.

The host must keep theta and the trajectory/model generation consistent with S, and reset or qualify a migration at a parameter/topology cutover. The kernel accepts bounded arithmetic states; it cannot authenticate whether their claimed derivative history is valid.

## One-step native contract

The only exported function, `cell_coupled_step`, borrows exactly 112 bytes. The protocol fixes every offset: a 32-byte header, four Q24 inputs `(theta0,theta1,x0,x1)`, and six state words `(h0,h1,S00,S01,S10,S11)`. The parameters and inputs have absolute value at most 1; every incoming state/sensitivity entry has absolute value at most 8.

The kernel validates every header and input field before arithmetic. It computes all six outputs from the same old state, validates all six output bounds, and then writes only those six words. Core rejection returns exactly 1; an oversized buffer is rejected by the foreign ABI with exactly 4294967296. Both preserve the entire buffer. This is a staged checked buffer operation; the six stores are not a hardware-atomic or durable transaction. The caller still owns committed generation, ordering, and publication.

The byte-load/store, signed-bound, and signed ties-to-even helpers are copied verbatim from the frozen native linear-inference source at commit `616e2c1794badfeca74f1a612eef00a3b04f12ad`. The hosted compiler is pinned to `1f42d962952a9ab76ac9d09be453d074e587b7fb`. A fresh object and shared ELF are built for each execution, with source, Core, compiler-module and artifact identities retained. Every loaded `hepta` source module, including the package initializer, is compared with its blob in the pinned Git commit before native calls and again at completion; a clean tracked checkout alone is insufficient.

## Accumulation, invariant bounds, and error

Let `Q=2^24`. The matrix coefficients are exactly representable in Q24. A state coordinate accumulates its two recurrent products and `theta_i*x_i` in Q48, then rounds the complete sum once. A sensitivity coordinate similarly accumulates both recurrent paths and its diagonal injection `x_i*Q` where appropriate. There is no per-product rounding.

The largest absolute complete or partial accumulator is bounded by

\[
(\tfrac12\cdot8+\tfrac38\cdot8+1)Q^2=8Q^2=2^{51},
\]

well within signed 64-bit range. The complete real next-coordinate magnitude is at most 8. Since 8 is exactly represented on the Q24 lattice, nearest rounding preserves the same bound. Both the native kernel and the oracle check the output bounds.

One round-to-nearest operation contributes absolute coordinate error at most `1/(2Q)`. Since `||A||_infinity=7/8`, each state vector and each sensitivity column obeys

\[
E_{t+1}\le\tfrac78 E_t+\frac1{2Q},\qquad
E_0=0\quad\Longrightarrow\quad
E_t\le\frac4Q(1-(7/8)^t).
\]

This bound compares the quantized recurrence with the smooth reference using exactly the same Q24-representable theta and x. It does not absorb input quantization, parameter changes, or mismatched initial states. For nonzero initial error, the additional term `(7/8)^t*E_0` would be required.

## Frozen qualification

The formal grid has 384 trajectories: four frozen input families, every length from 1 through 32, and three fixed parameter pairs. All trajectories begin from zero. There are 6,336 trajectory steps and 38,016 coordinate comparisons. Each smooth state and sensitivity comes from the existing, hash-pinned Fraction reference, independently re-evaluated through that trajectory prefix. The native one-step byte result is separately checked by a Fraction/RNE oracle operating on the actual incoming quantized state.

A further 156 cases cover zero, signed rounding for every state/sensitivity input coordinate, complete cancellation with near-half-unit residuals, closed state boundaries, malformed lengths/headers, and out-of-range values at all ten numeric positions, including the last sensitivity field. There are two identical native calls per case/step to test deterministic replay: **12,984 formal native calls**. Replay of this stateless buffer function does not establish exactly-once execution or durable owner recovery.

Before freeze, the development mode executes only two distinct declared cases: a coupled second step and a rejection at the last field. Each development attempt performs four native calls. Every attempt is preserved and the freeze manifest records their total, including any repeated attempt after an implementation change. The formal run waits for review and a pushed freeze commit; no full-grid result is inspected before that freeze.

All cases and all steps, including both calls and the complete input/output bytes, are preserved in `STEPS.jsonl.gz`. Per-step records include the exact unrounded smooth values, local rounding errors, cumulative coordinate errors and the analytical bound. `REPORT.json` records counts, provenance, source/compiler/artifact hashes, failures and scoped timing. Existing run directories are never overwritten.

## Run commands

Only the existing pinned Hepta checkout and Python standard library are needed. No GPU is useful for this finite exact-arithmetic qualification. From the repository root:

```bash
python3 -B qualification/cell-hia-coupled-credit/qualify.py development \
  --hepta-root /absolute/Hepta-1f42d962 --run-name development_01

python3 -B qualification/cell-hia-coupled-credit/qualify.py execute \
  --hepta-root /absolute/Hepta-1f42d962 --run-name formal_01 \
  --freeze-commit FREEZE_COMMIT --freeze-sha256 FREEZE_SHA256
```

The second command must use the reviewed commit and the exact hash of this package's `FREEZE.json`. The runner checks the local and committed frozen files. Remote publication is verified by the coordinating workflow, not claimed by the runner.

This result will establish only the bounded native recurrence and its approximation error. A native loss/gradient readout, parameter update, cost/evaluation admission and production state-owner binding remain separate implementation work.
