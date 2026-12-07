# Independent HCSN review: finite horizons, numerical mass and message age

Review date: 2026-12-06 America/New_York.

## Reviewed scope and conclusion

The review read the following files at research head `2f5f76f7d1acc38b8ebd408b25da8241c8e51673` in `TrillionniumFoundation/hepta-private-ci`:

- `qualification/decentralized_learning_20261206/hcsn_gain_analysis/HCSN_BLOCK_GAIN_PROOF_02.zh-CN.md`
- `hcsn_gain_analysis/HCSN_COMMON_NORM_ASYNC_01.zh-CN.md` and `HCSN_DELAY_SPARSE_ADDENDUM_01.zh-CN.md` under the same prefix.
- `hcsn_interval_gain/HCSN_SIGNED_SELF_METRIC_01.zh-CN.md` and `SHORTEST_PATH_MINORISATION_CEILING.md`.
- `hcsn_signed_self_certificate/HCSN_SIGNED_STRUCTURE_AND_FINITE_HORIZON.zh-CN.md`, `PATH_AGE_RESET_NECESSARY_CONDITION.md`, `ABSORBING_DERIVATIVE_INDEPENDENT_REVIEW.zh-CN.md`, `source_v2/contract.py` and `source_v2/PROTOCOL.md`.

The actual FP32 rate and step implementation was independently fetched at upstream commit `951e6f06b6b5a0595a3714df7767426f8e71c546`, path `qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py`, blob `46cf2c980f9017da7ea00bd606e6543fb7e4654f`.

No algebraic error was found in the reviewed real-arithmetic arguments: the full absorbing/reset operator, two-step minorization, common zero-mass norm, bounded-age/fair-update windows, improved absorbing-state derivative constant, and finite-horizon matrix powers are valid under their stated assumptions. They already distinguish the exact real reference from the rounded FP32 implementation, fixed delivery schedules from state-dependent routing, finite search failure from mathematical impossibility, and full-simplex statements from narrower reachable-set statements.

This review did not rerun the signed-self LP searches, receiver fits or fresh evaluations. It does not turn their negative or inconclusive results into passes. The new derivations below turn two remaining obligations into explicit implementable quantities.

## 1. Why the existing exact reference has an invariant state domain

For finite nonnegative rates, `Q` is the active substochastic generator and `R=(I−hQ)^{-1}` is nonnegative. With `f^T=h d0 e0^T R`,

\[
\mathbf1^T R+f^T=\mathbf1^T.
\]

With a nonnegative reset vector `r` of total mass one,

\[
A(u)=\begin{pmatrix}R(u)&r&0\\0^T&0&1\\f(u)^T&0&0\end{pmatrix}
\]

is nonnegative and column stochastic. Thus the complete active-plus-two-age simplex is forward invariant for arbitrary allowed driving inputs. The reset transition is part of this result, not an omitted external event. The same conclusion cannot be assigned to the FP32 source merely because its algebra resembles this matrix: intermediate rounding changes the actual map.

The common-norm construction requires all products of two allowed `A(u)` maps to obey the declared bound on zero-mass states. Its asynchronous result additionally requires a common schedule, bounded ages `D` and a fairness window `B`. Under these premises, the `B+D` replacement window is justified. The separate direct two-step delayed proof needs `D+2` stored state points and its initial `(1+g)` transient factor; those terms are present in the reviewed document.

## 2. A finite-horizon error system that explicitly retains mass drift

Let `y_i(t)` be an ideal real-reference state in the simplex and let `x_i(t)` be the actual finite FP32 state interpreted as an exact real vector. The latter need not have exact mass one and need not be assumed nonnegative for the following inequality. Define

\[
e_i(t)=\tfrac12\|x_i(t)-y_i(t)\|_1,\qquad
m_i(t)=\mathbf1^T x_i(t)-1.
\]

Here `e` is a half-L1 error; when the masses differ it is not the total-variation distance between two probability distributions. For any message coefficient `c_ij=F w_ij`, write

\[
C_{ij}=\max c_{ij}-\min c_{ij},\qquad
a_{ij}=(\max c_{ij}+\min c_{ij})/2.
\]

For `z=x_j−y_j`, the centered coefficient has infinity norm `C_ij/2`. Consequently

\[
|c_{ij}^T z|\le C_{ij}e_j+|a_{ij}|\,|m_j|.\tag{1}
\]

This identifies precisely the term lost by applying the zero-mass oscillation bound to FP32 states.

Suppose the stored actual drive `u_hat_i` is finite and lies in the declared drive interval. Let `nu_i` bound its difference from evaluating the intended saturated raw-input expression on the actual state, including arithmetic and permitted external-input/message error. Let the actual next state have the exact decomposition

\[
x_i(t+1)=A(\widehat u_i(t))x_i(t)+\xi_i(t),
\quad\tfrac12\|\xi_i(t)\|_1\le\eta_i(t).
\]

The first term is a real-reference transition at the actual numeric drive; `xi` is the actual one-step arithmetic defect, not a guessed universal tolerance. The reference probability state permits use of the already proved drive bound `beta_star` even when `x` has drifted outside the simplex:

\[
\begin{aligned}
e_i(t+1)&\le e_i(t)+\beta_\star\sum_j C_{ij}e_j(t)
+\beta_\star\sum_j|a_{ij}|\,|m_j(t)|
+\beta_\star\nu_i(t)+\eta_i(t),\\
|m_i(t+1)|&\le|m_i(t)|+2\eta_i(t).\tag{2}
\end{aligned}
\]

**Derivation.** Split the state difference into `A(u_hat)(x−y)`, `(A(u_hat)−A(u))y`, and `xi`. A column-stochastic matrix is L1 nonexpansive on every signed vector, so the first term does not require equal masses. The second term uses the simplex reference `y`, the saturated raw map's unit Lipschitz constant, and (1). Taking total mass gives the second line exactly before the triangle inequality. No probability renormalization has been introduced into the implemented model.

Let `E=(e,|m|)^T`. For synchronous fixed-topology updates, (2) is a nonnegative augmented comparison system:

\[
E(t+1)\le
\begin{pmatrix}I+\beta_\star C&\beta_\star |a|\\0&I\end{pmatrix}E(t)
+\binom{\beta_\star\nu(t)+\eta(t)}{2\eta(t)}.\tag{3}
\]

Matrix powers and the finite convolution give a rigorous finite-horizon budget whenever `nu` and `eta` are valid. This does not prove long-run contraction: the mass block has eigenvalue one and persistent defects can accumulate. Directly measured exact mass discrepancies may be substituted for the looser accumulated bound. Plain FP32 `state.sum()-1` is not itself an exact measurement of `m`; sum the decoded IEEE values exactly or enclose the reduction.

## 3. An implementable a posteriori arithmetic-defect bound

The pinned source computes an FP32 active solve `v_hat`, adds `r*a0`, shifts ages and writes a bottom event. Evaluate the real-reference rates at the stored finite drive `u_hat`, using rigorous intervals if transcendental evaluation is required. Put

\[
K=I-hQ(\widehat u),\qquad \rho=p-K\widehat v.
\]

Then `v_hat−R p=−R rho`. The combined active/escape transfer

\[
L=\begin{pmatrix}R\\h d_0 e_0^T R\end{pmatrix}
\]

is nonnegative with unit column sums. Therefore its induced L1 norm is one, and the combined active-plus-escape error from the solve is at most `||rho||_1`; counting the escape contribution a second time would unnecessarily loosen the bound.

Define defects from the actual next-state bytes:

\[
\begin{aligned}
q_p&=p^+_{\rm actual}-(\widehat v+r a_0),\\
q_0&=a^+_{0,\rm actual}-a_1,\\
q_1&=a^+_{1,\rm actual}-h d_0\widehat v_0.
\end{aligned}
\]

All reference products in these definitions are exact real products of the pinned coefficients or their rigorous enclosures. Then

\[
\boxed{\tfrac12\|\xi\|_1\le\tfrac12\left(\|\rho\|_1+\|q_p\|_1+|q_0|+|q_1|\right)=:\eta_{\rm verified}.}\tag{4}
\]

The bound covers the observed linear solve, reset addition, shift and event multiplication at this step. It works with signed input `p`; nonnegative initial mass is only needed to maintain the ideal reference simplex, not to justify `||L rho||_1≤||rho||_1`. When `Q` uses rigorous continuous-reference rates, (4) also covers rate approximation because that error appears in the residual. If instead `Q` is built from the computed FP32 rate bits, (4) proves a different real-reference transition and a separate rate-discrepancy term is necessary. This choice must be stated in the receipt.

An actual implementation must capture the original `v_hat`, drive and next-state bytes without changing the operation order, verify finite rates and positive reference pivots, bind physical/table/compiler identity, and calculate `nu` from the complete raw-input/tanh path. This review derives the interface; it has not implemented or validated the complete FP32 verifier.

## 4. Message age: a usable bound needs temporal variation

For two simplex reference states, define one-step variation `V_j(k)=TV(y_j(k+1)−y_j(k))`. A stale state at `tau≤t` satisfies

\[
|c_{ij}^T(y_j(\tau)-y_j(t))|
\le C_{ij}\sum_{k=\tau}^{t-1}V_j(k).\tag{5}
\]

Thus a bounded age `t−tau≤D` gives a small perturbation only when the corresponding temporal variation is small. The generic simplex bound `V≤1` merely gives `C_ij D`, which can be vacuous. Quantization of a three-component message adds `||w_ij||_1 epsilon_infinity` if each component error is at most `epsilon_infinity`. Duplicated, reordered, expired or never-initialized messages need an explicit receipt/sequence/lease rule; they are not automatically bounded-age observations.

For same-delivery delayed trajectories, use errors `e_j(tau)` and `m_j(tau)` in (1). To compare a stale circuit with a current-message circuit, add (5). If the two state-dependent policies choose different paths, the operator-family or switching/routing margin must also be bound. The reviewed same-schedule theorem already excludes this case and is not erroneous for excluding it.

### Exact one-tick reset witness from the fixed model

The fixed table is at `qualification/decentralized_learning_20261206/hcsn_interval_gain/export-attempt-01/TABLES.json`, SHA256 `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79`, Git blob `0993ee42752389f1f44ce81e382726c85e4392ec`.

For every drive, the valid full-simplex state `s=e_age0` updates to the reset distribution `r`. Decoding its original IEEE binary32 feature table as exact rationals gives

\[
F^T e_{\rm age0}-F^T r=
\left(
\frac{671088653}{67108864},
-\frac{52912877}{67108864},
-\frac{74437231}{134217728}
\right)
\]

or approximately `(10.000000193715096, −0.7884633094072342, −0.5546005889773369)`. Hence even one stale tick can produce a large first-coordinate message discrepancy; shrinking the physical time step does not shrink the discrete age0→reset feature jump in this operator. A small drive derivative `beta_star` measures sensitivity to different driving values at the same state, not temporal variation of the state/message under the same drive.

This is a valid counterexample to any proposed full-simplex `O(h*D*beta_star)` age-error bound without additional hypotheses. It is not a counterexample to the existing documents, which do not assert that bound. Nor is `e_age0` proved reachable from the current initialized reset distribution; a theorem restricted to that reachable domain would need a separate invariant-tube argument. No training examples, fresh task inputs or model-quality scores were used for this witness.

The accompanying exact-rational checker only decodes the pinned table and checks this age/reset identity. It performs no model forward pass, fit, candidate selection, LP, stochastic sampling or reference tolerance adjustment.

## 5. Consequence for the current development work

The next native HCSN step can be a finite-horizon error receipt with (3)–(4) and an enforced message-age/variation budget. It need not wait for an unavailable global strict-contraction proof, and it must not assume one. Emit a reject or a bounded-horizon expiry when the error budget is exceeded, preserving the original state and model identity for diagnosis. Whether such a bound is tight enough for the frozen task margins remains an experiment.

The current fixed-table proofs and exact age witness are compatible with constructing efficient cells. They do not yet establish end-to-end training speed, distributed production stability or foundation-model emergence. Those require the actual full pipeline and independent utility measurements.

## 6. Follow-through: exact replay and a reusable trace receiver

The original review above is preserved; the following implementation work was completed on 2026-12-07 UTC (2026-12-06 America/New_York). Its source and actual stdout/stderr are bundled in this directory.

`check_residual_contract.py` implements explicit scalar IEEE binary32 rounding with exact `Fraction` operands, an operation-by-operation Thomas/escape/reset emulator, and an independent exact Gauss-Jordan reference. It checks the exact defect decomposition, stochastic residual transfer, inequality (4), and mass drift on 1,848 declared finite cases: 8 nonnegative rational rate fixtures, 3 time steps including the pinned binary32 `dt`, 70 full-simplex grid states, and 7 additional signed/mass-drift/small-age states. All passed. There were 1,375 nonzero exact mass defects, and omitting reset/age/event defects invalidated the residual-only bound in 492 cases. These counts describe the declared emulated fixtures, not the original 26-state nonlinear rate function or native deployed model. Enumeration is implementation evidence, not the proof of (4).

`verify_trace.py` is a reusable receiver requiring exact rational reference coefficients and the observed input, active solution and output as finite binary32 byte fields. It computes (4) directly with a linear number of vector arithmetic operations; it performs no solve, matrix inverse or model forward. Every one of the 1,848 cases is also passed through this independent receiver and compared against the exact reference. The example trace shows an exact active solve (`rho=0`) with a complete-step half-L1 defect `1/268435456` and exact mass loss `1/134217728`, caused by reset addition rounding. It is an emulated three-active-state fixture with zero rates, not a captured run of the fixed physical HCSN.

The receiver's certificate is conditional on the declared rational coefficients. It deliberately emits `reference_rate_matches_original_nonlinear_model_proved=false`, `trace_origin_authenticated=false`, and `drive_error_nu_certified=false`. It does not promote caller metadata or supplied rate bits into a continuous-reference or execution-origin proof. A separate exact rate-mismatch counterexample shows why this restriction matters: an observed zero-rate step has zero defect against its own rate bits, but half-L1 error `1/5` against the declared nonzero reference transition.

The matrix positivity required by (4) is structural, not established by those finite cases. For every permitted finite nonnegative rate vector and `h>0`, write `K=D-B`, where `D` is positive diagonal and `B` is nonnegative with zero diagonal. Every column sum of `B D^{-1}` is strictly below one because `D_jj=1+h(up_j+down_j)` and the missing bottom escape only decreases that column sum. Thus `K^{-1}=D^{-1} sum_{k>=0}(B D^{-1})^k` is nonnegative. The column balance identity then makes `L` column stochastic, proving the residual-transfer inequality for every signed residual, independently of enumeration.

`results_attempt_04/RUN.json` binds the final executed source bytes and original outputs. Earlier successful attempt logs are retained to expose the addition of the receiver, parser restrictions and per-case receiver cross-check. No new task samples, fits, neural-network forwards or task-utility evaluations were performed. The native byte capture, nonlinear rate/drive enclosure, horizon budget evaluation, and task-margin comparison remain outstanding integration work.
