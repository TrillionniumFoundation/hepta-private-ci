# Exact weighted ridge FTRL and the deployed-head gap — V1

## Status and scope

This is a derivation and a prospective finite arithmetic contract. No new model, provider, Rust benchmark or Fraction control was executed for it. Arithmetic controls require independent review before execution.

A fixed-feature, fixed-anchor ridge learner has an exact online identity and a regret bound for predictions made by the exact previous-prefix minimizer. These statements do not automatically apply to a quantized head, a retained head after a guard refusal, a changed encoder or anchor, or a prediction evaluated only after its label was seen.

Current R09–R12 observes labels before proposing and evaluating heads on those same inputs. It fixes the anchor and generation-one active artifact, does not perform production adoption, and does not record task-arrival predictions. Its journals and integer objective checks cannot be relabeled prequential observations. This document defines a different, causally ordered measurement; it does not supply missing observations for that benchmark.

The theorem concerns weighted squared error of a fixed-feature readout. It does not establish useful agent behavior, a correct teacher target, source authorization, circuit stability, chain reward, or replacement of full-network backpropagation.

## 1. Fixed cohort and units

Fix p features, including bias, and K output heads. For task t, let \(a_t\in\mathbb R^p\), \(y_t\in\mathbb R^K\), \(w_t\ge0\), and \(W\in\mathbb R^{p\times K}\). Predictions are \(W^\top a_t\). Fix \(W_0\) and \(\lambda>0\). Without a factor of one half, define

\[
 F_t(W)=\lambda\|W-W_0\|_F^2+
 \sum_{i=1}^t w_i\|y_i-W^\top a_i\|_2^2,
\]
\[
 S_t=\lambda I+\sum_{i=1}^t w_i a_i a_i^\top,\qquad
 B_t=\lambda W_0+\sum_{i=1}^t w_i a_i y_i^\top.
\]

Because \(S_t\succeq\lambda I\), the unique minimizer is
\(W_t^*=S_t^{-1}B_t\). Let \(F_t^*=F_t(W_t^*)\).
Initially \(W_0^*=W_0\) and \(F_0^*=0\).

Exact FTRL predicts task t with \(W_{t-1}^*\), before revealing its target. Actual observations must retain that causal ordering to be called prequential. The algebra is deterministic and requires no independent-sampling assumption; this does not imply generalization or unbiased evaluation. Operational weights and eligible tasks must not be selected after observing losses to conceal errors.

Zero weights contribute no loss or update. They still require sample identity, authority, identity-capacity accounting and tombstones in the system. Zero feature vectors are mathematically allowed; actual Memory includes a nonzero bias feature.

### Q12/Q24 conversion

For \(Q=4096\),

\[
 a_{\rm raw}=Q a_{\rm norm},\quad
 W_{\rm words}=Q W_{\rm norm},\quad
 y_{\rm raw}=Q^2 y_{\rm norm},\quad
 \lambda_{\rm raw}=Q^2\lambda_{\rm norm}.
\]

Consequently \(F_{\rm raw}=Q^4 F_{\rm norm}\),
\(S_{\rm raw}=Q^2S_{\rm norm}\), and \(B_{\rm raw}=Q^3B_{\rm norm}\).
The leverage \(a^\top S^{-1}a\) and determinant ratio
\(\det(S_T/(\lambda I))\) are invariant. A squared-loss bound scales as
\(G_{\rm raw}^2=Q^4G_{\rm norm}^2\).

Actual p=H+1 includes bias Q. These conversions do not authorize changing cohort identity or numerically reusing the normalized regularizer unchanged in the raw system.

## 2. Exact minimum-value increment

Abbreviate

\[
 S=S_{t-1},\quad r_t=y_t-(W_{t-1}^*)^\top a_t,\quad
 h_t=a_t^\top S_{t-1}^{-1}a_t,\quad x_t=w_t h_t.
\]

The inverse in h is the previous-prefix inverse. Using \(S_t^{-1}\) instead changes the formula.

The completed square is

\[
 F_{t-1}(W_{t-1}^*+\Delta)
 =F_{t-1}^*+\operatorname{tr}(\Delta^\top S\Delta).
\]

The new increment minimizes this quadratic penalty plus
\(w_t\|r_t-\Delta^\top a_t\|_2^2\). Stationarity gives

\[
 \Delta_t=\frac{w_t}{1+w_t h_t}S^{-1}a_t r_t^\top,\qquad
 W_t^*=W_{t-1}^*+\Delta_t.
\]

The denominator is at least one. The new residual is
\(r_t^+=r_t/(1+w_t h_t)\).
The penalty equals
\(w_t^2h_t\|r_t\|_2^2/(1+w_t h_t)^2\);
the new task loss equals
\(w_t\|r_t\|_2^2/(1+w_t h_t)^2\).
Adding them proves

\[
 \boxed{F_t^*-F_{t-1}^*
       =\frac{w_t\|r_t\|_2^2}{1+w_t h_t}.}
\]

There is no missing factor of two. A half-scaled objective would half-scale the increment. The multi-output result follows by summing the columnwise quadratic terms while sharing S.

## 3. Exact regret decomposition and bound

Write \(\ell_t^*=w_t\|r_t\|_2^2\),
\(q_t=x_t/(1+x_t)\), and
\(\|V\|_{S_T}^2=\operatorname{tr}(V^\top S_TV)\).
For any fixed comparator W, define

\[
 R_T^*(W)=\sum_{t=1}^T\ell_t^*
       -\sum_{t=1}^T w_t\|y_t-W^\top a_t\|_2^2.
\]

The increment identity telescopes to
\(F_T^*=\sum_t\ell_t^*/(1+x_t)\).
Completion of squares gives
\(F_T(W)=F_T^*+\|W-W_T^*\|_{S_T}^2\).
Subtracting the comparator loss yields the exact equality

\[
 \boxed{
 R_T^*(W)=\lambda\|W-W_0\|_F^2
 -\|W-W_T^*\|_{S_T}^2+\sum_t \ell_t^*q_t.}
\]

Assume explicitly that \(\ell_t^*\le G^2\) for every task. Then

\[
 R_T^*(W)\le\lambda\|W-W_0\|_F^2
          +G^2\sum_t\frac{x_t}{1+x_t}.
\]

For x≥0, the derivative of
\(\log(1+x)-x/(1+x)\) is \(x/(1+x)^2\ge0\),
and its value at zero is zero. The determinant lemma gives
\(\det S_t=\det S_{t-1}(1+x_t)\). Therefore

\[
 \boxed{R_T^*(W)\le
 \lambda\|W-W_0\|_F^2+
 G^2\log\det\!\left(\frac{S_T}{\lambda I}\right).}
\]

All logarithms are natural. The stated G bounds the sum over K heads. If only
\(w_t r_{t,k}^2\le g^2\) is known for each head, use \(G^2=K g^2\).

An optional trace bound is

\[
 \log\det(S_T/(\lambda I))
 \le p\log\left(1+\frac{\sum_t w_t\|a_t\|_2^2}{p\lambda}\right).
\]

Fixed p and bounded weighted feature norm and G can give vanishing average regret. Growing p, changing cohorts, unbounded residuals, or frequent resets require additional analysis. The theorem does not turn covariance diversity or log determinant into semantic usefulness.

## 4. The exact gap for actual deployed predictions

Let the real head used before target t be \(\widehat W_{t-1}\), in the same fixed feature and output coordinates. Define

\[
 \delta_t=(\widehat W_{t-1}-W_{t-1}^*)^\top a_t.
\]

Its residual is \(r_t-\delta_t\), so the real loss differs by

\[
 d_t=w_t\bigl(\|\delta_t\|_2^2-2\langle r_t,\delta_t\rangle\bigr).
\]

For the same comparator and the same ordered tasks,

\[
 \boxed{R_T^{\rm deployed}(W)=R_T^*(W)+D_T,\qquad D_T=\sum_t d_t.}
\]

This is an equality. D is signed, not necessarily nonnegative. A real head can outperform the exact prefix minimizer on a future task. An upper bound which drops the cross term without accounting for its sign is invalid.

Let \(e_t=\sqrt{w_t}\|\delta_t\|_2\). Cauchy–Schwarz gives

\[
 D_T\le\sum_t(2\sqrt{\ell_t^*}\,e_t+e_t^2)
       \le2G\sum_t e_t+\sum_t e_t^2.
\]

Hence the previous regret upper bound transfers only after retaining D itself or a justified bound on these deviation terms. A persistent small prediction error can accumulate linearly. Correct sufficient statistics and a locally improving integer objective are not substitutes for these measurements.

### Quantization, numerical solve and admission are distinct

For a valid nearest-word half-up quantizer, each coordinate differs from its real input by at most one half word. For the same feature row,

\[
 \|(\mathcal Q(V)-V)^\top a_t\|_2
 \le \frac{\sqrt K}{2}\|a_t\|_1.
\]

With p raw Q12 coordinates bounded by Q, this gives a per-head bound pQ/2 in raw Q24 output units. It is not a small *relative* bound for targets close to a decision or rounding threshold.

This bound applies only to a successfully formed, in-range quantized V. If the candidate is out of i16 range or refused, the retained active head is not \(\mathcal Q(V)\). Its distance to the exact prefix optimum can be much larger. A guard or generation mismatch must not be hidden inside a half-word rounding term.

When the particular numerical proposal exists, one can decompose

\[
 \widehat W-W^*
 =(\widehat W-\mathcal Q(V))
 +(\mathcal Q(V)-V)+(V-W^*).
\]

The first term contains admission, refusal and serving lag; the second is quantization; the third is numerical error. This is a decomposition for one defined candidate, not permission to invent a candidate after an earlier failure.

For an approximate solve V against the *original* S and B,

\[
 \|V-W^*\|_F
 \le\frac{\|SV-B\|_F}{\lambda_{\min}(S)}
 \le\frac{\|SV-B\|_F}{\lambda}.
\]

A diagnostic residual computed against rounded floating-point copies of S and B is not automatically a certified residual against the original exact integer statistics. Exact or outward-bounded residual evaluation would be needed to make that certificate. Existing finite checks and exact integer candidate-objective comparisons remain useful, but they do not establish this new forward-error claim by themselves.

## 5. Changes that break the fixed-cohort premise

**Refusal or stale serving.** Keep the original exact cohort oracle as the comparator and charge the actual prediction deviation. Record the head actually consumed, not just the proposal or registry ACK. Learning refusals do not erase losses on tasks that were actually served.

**Anchor change.** A fixed old-cohort oracle can remain a mathematical reference, but a learner using a new anchor no longer minimizes that old F. One may charge its deviation, or open a clearly identified new epoch and sum per-epoch regularization/log-determinant bounds. The latter is not the original single-cohort guarantee.

**Feature expansion or encoder change.** The feature space and old sufficient statistics no longer describe the same objective. New cross moments cannot generally be recovered from old S/B. Re-extract all still-authorized original rows under the new encoder, or begin a new epoch with an explicit boundary. Reusing old statistics with an appended zero block is not an exact FTRL continuation.

**Removal or revocation.** The proof uses nonnegative additive updates and monotonically increasing S. Removing a sample does not fit that argument. A coherent remaining-data ridge objective may still be solvable, but this append-only regret proof does not apply across deletion. Removing its statistics is also not unlearning an anchor or encoder which already depended on the revoked sample.

**Overflow, cancellation and global deduplication.** The theorem requires its specified sequence. A real rejected update leaves an actual deployed prediction which must still be accounted for. Identity, authorization and global deduplication cannot be replaced by numeric equality of rows. A shard merge can reproduce final statistics with the anchor counted once; it cannot reconstruct the chronological predictions made during concurrent or stale execution.

## 6. Boundary counterexamples

These are hand-derived finite examples, not executed model results. The prospective controls below check their exact rational identities.

### 6.1 The wrong inverse gives the wrong increment

Take p=K=1, \(\lambda=1\), \(W_0=0\), and a=w=y=1.
The minimum increases by 1/2. Previous-prefix leverage h=1 gives 1/2 as required. Current-prefix leverage \(a^\top S_1^{-1}a=1/2\), incorrectly put into the same denominator, would give 2/3.

### 6.2 A residual bound cannot be omitted

Take the same scalar setting but y=2 and comparator W=1. Exact prequential loss is 4 and comparator loss is 1, so regret is 3. Falsely using \(G^2=1\) would claim \(3\le1+\log2<2\). The failure is the violated residual-bound premise; targets cannot be arbitrary while G stays fixed.

### 6.3 Always retaining the anchor can have linear regret

For T repetitions of scalar a=w=y=1 with \(\lambda=1,W_0=0\),

\[
 W_{t-1}^*=(t-1)/t,\qquad r_t=1/t,\qquad G^2=1.
\]

If an actual guard always retains head zero, actual cumulative loss is T. Comparator W=1 has zero loss. The exact learner's bound is \(1+\log(1+T)\), which cannot bound this deployment for, for example, T=8. The missing deviation is

\[
 D_T=T-\sum_{t=1}^T1/t^2.
\]

A Memory-unit embedding uses feature [0,Q], raw targets Q, raw \(\lambda=Q^2\), zero anchor and an unchanged zero deployed bias. Its losses scale by \(Q^2\); no integer-prediction execution is claimed.

### 6.4 Equal final sufficient statistics do not determine prequential loss

For scalar a=w=1, \(\lambda=1,W_0=0\), compare target orders (0,2) and (2,0). Both finish with S=3, B=2, \(\sum y^2=4\), \(W^*=2/3\), and minimum objective 8/3.

In order (0,2), prequential loss is \(0+4=4\).
In order (2,0), it is \(4+1=5\).
Thus even S, B and the objective constant together cannot establish historical prequential performance. The actual ordered prediction record is necessary.

### 6.5 Deletion is not an append-only update

After the one-row scalar example of §6.1, the minimum is 1/2. Removing the row returns the minimum to zero. The change is −1/2, whereas the nonnegative append-only increment formula cannot produce a negative value. Re-solving remaining data and maintaining numerical positive definiteness do not repair that missing regret premise.

### 6.6 Quantization can break the regret bound even with strictly improving integer objectives

This is an exact arithmetic counterexample in Memory-compatible units, not a run of the Rust admission or serving owner.

Choose p=2, K=1, feature \(a=[0,Q]\), zero anchor, raw
\(\lambda=Q^2\), and unit weights. The hidden feature is zero and only the bias coefficient matters. Use eight targets alternating

\[
 y_{2n+1}=5Q/4,\qquad y_{2n+2}=-Q/4,
 \qquad n=0,1,2,3.
\]

These are integer raw targets for Q=4096. After each target, quantize the exact prefix minimizer by nearest-word half-up rounding and hypothetically adopt it for the next task.

After odd prefix \(2n+1\), the exact bias in word units is

\[
 b_{2n+1}^*=\frac{n+5/4}{2n+2}
 =\frac12+\frac{1}{4(2n+2)}>\frac12.
\]

After even prefix \(2n\), it is
\(b_{2n}^*=n/(2n+1)<1/2\).
The quantized post-label biases therefore alternate 1,0,1,0,….
The actual pre-label biases alternate 0,1,0,1,…, starting at zero. Every actual residual has magnitude \(5Q/4\), so total deployed loss is \(25Q^2/2\).

The integer comparator with zero bias has loss
\(4((5Q/4)^2+(-Q/4)^2)=13Q^2/2\).
Its anchor penalty is zero. Deployed regret is exactly

\[
 R_8^{\rm deployed}(0)=6Q^2.
\]

For the exact reference, odd-task prior biases lie in [0,1/2), and even-task prior biases lie in (1/2,5/8]. Its odd residual is at most 5Q/4 and its even residual at most 7Q/8. Hence \(G^2=25Q^2/16\). The determinant ratio is 9. Applying the exact FTRL bound to the deployed quantized head would falsely require

\[
 6Q^2\le (25Q^2/16)\log9.
\]

The failure can be certified without a floating logarithm:
\(e^3>1+3+9/2+27/6=13>9\), so \(\log9<3\), and
\(75Q^2/16<6Q^2\).

This is not merely a candidate with a bad post-update objective. At odd prefixes, changing the current integer bias 0 to 1 improves the complete regularized integer objective by \(Q^2/2\). At even prefixes, changing 1 to 0 improves it by \(Q^2\). Both are strictly positive. Directly, the bias-dependent objective is \(Q^2((t+1)b^2-2U_tb)\), where \(U_t=\sum_{i\le t}y_i/Q\); evaluating it at b=0 and b=1 gives these differences.

All coefficients are valid i16 words. In this algebraic example a one-word active-relative bias edit has raw output drift Q and normalized head L2 distance 1/Q. A Replace-zero hard guard with residual allowance Q would permit either integer output at this same feature row. A strict Preserve-zero guard would not permit bias 1, and is not claimed here. These observations describe compatible arithmetic budgets; no source authority, actual production acceptance or adopted version is asserted.

The conclusion is precise: even successful quantization, positive whole-objective improvement and finite drift budgets cannot justify deleting D from the prequential regret equality. The eight-task counterexample does not tune a learner or compare runtimes.

## 7. What would make this useful for the real system?

The theorem gives a narrow, auditable online-learning contract. It does not close the present observable-ingress, utility or adoption gaps.

A qualifying record would bind the fixed encoder/feature epoch, fixed anchor, output semantics, regularizer and sample identity. Before the target is disclosed, it would retain the actual consumed head/version and its prediction for the arriving input. A later independent target/outcome would be attached under its real source-use permission and original identity. The canonical ordered record would retain weights, deduplication, update acceptance/refusal/cancellation and actual next-use evidence.

For asynchronous tasks, request arrival, prediction, label arrival and update order are different events. A fixed reference oracle can still be defined, but missing or delayed earlier labels and stale deployed heads enter the deviation. A final merged statistics file cannot reconstruct those event relations. The comparator also uses the same realized labeled sequence; its loss is not a counterfactual claim about outcomes another agent policy would have caused.

With such records, one could compute exact-oracle predictions for a finite cohort, or supply an independently justified numerical certificate, and report actual losses, the signed D term and any proved upper bound. Any denied or unavailable item must remain visible. Log determinant, fit improvement, source ingestion, numerical gain and independent useful work are different quantities.

The existing observed-text bridge stores generated visible text as Provisional with empty KG facts. It does not grant Verified Replay eligibility or turn that text into independently correct training targets. Nothing in this proof changes that rule. Likewise, a candidate registry ACK or publication ACK does not establish the next actual provider consumption.

### What existing Rust controls do establish

The reviewed R09–R12 paired comparison preserves complete candidate artifacts, identical hard guards, integer objective checks, original result journals and measured method costs. It evaluates already observed prefixes. Its active anchor and generation-one artifact are held fixed; it does not perform production adoption or record task-arrival predictions. A new proof cannot retroactively upgrade those records into an online regret experiment.

Relevant source is codex-rs/hepta-neuron/src/memory_ridge_rank_one_bench_tests.rs. The independently reviewed V5 pre-execution source was 23,205 bytes, SHA256 45d2226fe9676da0037ef901e11d623076cb3b02d2097d8a1aa2033d966c82c6. The independent review is ROOT/evidence/rankone-runner-runtime-independent-review-v1/INDEPENDENT_REVIEW_V1.md, SHA256 911f4e1e8c988bf07b5f1e28dadbe18732e6ea8f21a275a74d04454af887114d. Here ROOT is /Users/qianqi/hepta-f83-continuation-20261227. This is a static source boundary, not a claim about rerunning any original Rust test.

The existing fixed-feature solver and HMCELL3 proposal paths remain responsible for checked statistic bounds, all-head validation, original integer decode, source provenance and active-relative gates. A rank-one factor update can reduce a factorization term, but feature extraction, state copies, solves, full validation, original logging and actual serving all retain their real costs. This derivation is not a runtime measurement or a universal optimizer comparison.

## 8. Prospective arithmetic controls

The companion PROTOCOL_V1.json registers exactly eight finite controls. All arithmetic uses Python Fraction, integer literals and at most two feature/output coordinates. No model file, Rust crate, provider, source store, network endpoint or live owner is imported or invoked.

| ID | Fixed purpose |
|---|---|
| F01 | One-row increment and the previous-versus-current inverse distinction. |
| F02 | Multi-output prefix optima versus independent full objective evaluation, including one zero-weight row. |
| F03 | Exact regret decomposition and determinant products on the same fixed multi-output sequence. |
| F04 | Q12/Q24 regularizer and objective conversion, including leverage invariance. |
| F05 | Eight tasks with the actual head retained at the anchor; exact signed deployment gap. |
| F06 | The eight-task quantization counterexample with strict integer-objective improvement. |
| F07 | Equal final S/B/constant but different prequential losses under two target orders. |
| F08 | One real algebraic row removal and the failed append-only premise. |

Full prefix optima are solved by exact rational Gaussian elimination; the rank-one formula is a separate checked expression. Direct objective evaluation provides an independent route to each minimum-value increment. These checks can validate finite algebra and implementation transcription. They do not prove the general theorem by enumeration and do not exercise production authorization, numerical floating behavior or serving adoption.

No logarithm is estimated numerically. The logarithmic inequality is proved in §3. Controls verify the rational leverage sum, determinant products and the exact counterexample certificate using the analytic bound log(9)<3.

The protocol and runner are frozen before any control executes. There is one finite invocation, no adaptive case choice, parameter tuning or automatic retry. Every failed assertion and completed prefix must be retained. The full arithmetic-command wall/CPU cost may be reported as arithmetic validation cost only. No speed comparison or actual-user conclusion follows.

