# Fresh-data calibration of a finite Riccati controller

This result turns a frozen continuation critic and fresh conditional transition
samples into a policy-value error bound. It avoids treating a training residual
as a Bellman-optimality guarantee. The state and information assumptions are
those of [the encoder control error analysis](ENCODER_CONTROL_ERROR.md).

The result applies to the declared finite public-information model. It does not
infer that an arbitrary encoder is sufficient, or that the existing eight-pair
capture is a random population sample.

## 1. Freeze the problem and the critic

At stages \(t=0,\ldots,T\), use finite public state sets and nonempty finite
action menus \(A_t(s)\). The fixed terminal objective is
\(g(s)\in[-4,0]\). The row clocks \(E_t(s,a)\ge1\) are known, registered and held
fixed through their declared information intervals. Public disclosures and
decisions occur at the boundaries represented by this model. Write
\[
 \Phi_E(m)=\frac{4Em}{4+(1-E)m},\qquad
 Q_t(v;s,a)=\Phi_{E_t(s,a)}
       \bigl(P_t(\cdot\mid s,a)v_{t+1}\bigr).
\]
The optimal operator takes the maximum over the full feasible menu; a
deterministic Markov policy selects one action from that same menu.

Condition on the complete prior training history \(\mathcal H\). Freeze the
encoder, state definition, dynamics/model version, objective, clocks, legal
menus and a critic \(v_t(s)\in[-4,0]\). The critic may have been obtained by any
training or weight-editing procedure using that history. It remains fixed
through this calibration.

For every admitted row \((t,s,a)\), collect \(n_{t,s,a}\ge1\) fresh draws
\(S'_{t,s,a,i}\) with conditional law \(P_t(\cdot\mid s,a)\). Within each row
these draws are independent and identically distributed conditional on
\(\mathcal H\). Fix the row set, sample counts and error allocation before
reading their outcomes. Cross-row independence is not required.

The sampling assumption is substantive. Arbitrary on-policy transitions,
repeated prompts for one image, or measurements after selecting a favorable
state do not automatically provide these conditional draws. The sampled state
and action must have the same meaning as the deployed state and action.

## 2. Simultaneous action-value intervals

Allocate numbers \(\alpha_{t,s,a}>0\) with
\(\sum_{t,s,a}\alpha_{t,s,a}\le\alpha\), and define
\[
 \widehat m_{t,s,a}
   =\frac1{n_{t,s,a}}\sum_i v_{t+1}(S'_{t,s,a,i}),\qquad
 r_{t,s,a}
   =\min\!\left\{4,\;
      4\sqrt{\frac{\log(2/\alpha_{t,s,a})}{2n_{t,s,a}}}\right\}.
 \tag{1}
\]
Assume \(0<\alpha<1\). By the bounded independent-sample inequality, conditional
on \(\mathcal H\), each row fails
\(\lvert\widehat m-P_tv_{t+1}\rvert\le r\) with probability at most its
allocated alpha. If the radius is clamped to four, the bound is deterministic.
A union bound therefore gives the simultaneous event with probability at
least \(1-\alpha\). No union over possible training histories is necessary:
the conditional inequality holds for each admissible frozen history.

On that event put
\[
 \begin{split}
 m^-_{t,s,a}&=\max\{-4,\widehat m_{t,s,a}-r_{t,s,a}\},\\
 m^+_{t,s,a}&=\min\{0,\widehat m_{t,s,a}+r_{t,s,a}\},\\
 L_{t,s,a}&=\Phi_{E_t(s,a)}(m^-_{t,s,a}),\qquad
 U_{t,s,a}=\Phi_{E_t(s,a)}(m^+_{t,s,a}).
 \end{split}
 \tag{2}
\]
Monotonicity gives \(L_{t,s,a}\le Q_t(v;s,a)\le U_{t,s,a}\)
simultaneously for every row. These intervals retain the nonlinear transform;
they need not replace it by a derivative bound.

For comparison, if \(\widehat Q=\Phi_E(\widehat m)\), then
\[
 |Q_t(v;s,a)-\widehat Q_{t,s,a}|
 \le \min\{4,E_t(s,a)r_{t,s,a}\}.
 \tag{3}
\]
Equation (3) follows from the derivative bound in the encoder error analysis.
The numerical implementation must also enclose the actual sample means and
the transform. Rounded point values substituted for interval endpoints do not
by themselves preserve (2).

The probability inequality used in (1) is the range-rescaled, two-sided form
of Hoeffding's Theorem 1, equation (2.3), for independent bounded variables:
[W. Hoeffding, JASA 58(301), 13–30 (1963)](https://doi.org/10.1080/01621459.1963.10500830).
The action intervals and recursive residual propagation below are deductions
for this declared control model.

## 3. Observable residuals imply true value bounds

Let
\[
 L_t^*(s)=\max_{a\in A_t(s)}L_{t,s,a},\qquad
 U_t^*(s)=\max_{a\in A_t(s)}U_{t,s,a}.
\]
For a feasible deterministic Markov policy \(\pi\), define
\[
 \begin{split}
 d_t^*&=\max_s\max\{
       |v_t(s)-L_t^*(s)|,\ |v_t(s)-U_t^*(s)|\},\\
 d_t^\pi&=\max_s\max\{
       |v_t(s)-L_{t,s,\pi_t(s)}|,\
       |v_t(s)-U_{t,s,\pi_t(s)}|\}.
 \end{split}
 \tag{4}
\]
These are computable upper bounds for the optimal and policy Bellman
residuals of the frozen critic. They do not require the training procedure
to find a global minimizer. The complete menu is needed for \(d_t^*\);
calibrating only the deployed action supplies no optimality bound.

Set \(b_T^*=b_T^\pi=\|v_T-g\|_\infty\), which is at most four, and
\(\overline E_t=\max_{s,a}E_t(s,a)\). Define
\[
 b_t^*=\min\{4,d_t^*+\overline E_t b_{t+1}^*\},\qquad
 b_t^\pi=\min\{4,d_t^\pi+\overline E_t b_{t+1}^\pi\}.
 \tag{5}
\]
Then, on the same simultaneous event,
\[
 \|V_t^*-v_t\|_\infty\le b_t^*,\qquad
 \|V_t^\pi-v_t\|_\infty\le b_t^\pi,\qquad
 0\le V_0^*(s)-V_0^\pi(s)
      \le\min\{4,b_0^*+b_0^\pi\}.
 \tag{6}
\]

For a computable terminal bound, the true terminal values must be available
on the declared terminal state set. Otherwise use a separately justified upper
bound on the terminal error (or four), rather than treating a fitted terminal
assessor as the true objective. Any statistical terminal bound needs its own
failure-probability allocation.

**Proof.** Equation (2) places every true action value of \(v_{t+1}\)
in its declared interval. Taking maxima yields
\(L_t^*\le T_tv_{t+1}\le U_t^*\), while selecting an action yields the
policy interval. Equation (4) thus bounds the respective residuals.

For any two bounded child-value functions, each action operator is
\(E_t(s,a)\)-Lipschitz in sup norm. Its conditional expectation is a
contraction, and \(\Phi_E\) has derivative at most \(E\). Taking maxima
preserves the common Lipschitz constant; selecting a policy action does too.
Split
\(V_t^*-v_t=(T_tV_{t+1}^*-T_tv_{t+1})+
(T_tv_{t+1}-v_t)\), apply the induction hypothesis and (4), and clamp
by the common range length four. The policy argument is identical.
At the root, add and subtract the same \(v_0\). This proves (5)–(6).
\(\square\)

The policy can be selected after seeing this calibration, provided the critic,
state definition, clocks and complete interval table remain fixed and the
selected policy uses only the declared actions. The simultaneous event bounds
all those actions at once. Changing the critic or encoder after inspecting
the outcomes does not have that protection.

A small empirical residual without the confidence radius does not imply (6).
Nor is a neural optimizer's training loss a substitute for either quantity
in (4). The range clamps can make (6) uninformative; that is a stated lack of
precision, not permission to remove them or narrow the sampled population.

## 4. Comparing two candidate policies

A candidate and baseline may use separate critics frozen before the same
fresh calibration. Allocate alpha across both sets of row evaluations; the
two sets can use the same sampled successors. Cross-critic independence is
not needed for a union bound. Propagate the policy bounds in (5) for each.

For a fixed initial state, a sufficient condition for a strictly positive
true value difference is
\[
 v_0^{\mathrm{cand}}(s)-b_0^{\mathrm{cand}}
 >
 v_0^{\mathrm{base}}(s)+b_0^{\mathrm{base}}.
 \tag{7}
\]
This compares policies under the same external objective, state chronology,
resource accounting and admitted transition mechanism. If a random initial
context is disclosed after a nonlinear clock interval, include that initial
transition explicitly. Averaging conditional values instead can change the
global initial utility.

If this calibration is used to select a candidate, it is selection evidence.
An independent final task-quality/cost evaluation still needs new data. The
original CLIP validation split cannot be relabeled as that final evaluation.

## 5. Representation and repeated research rounds

This theorem assumes the sampled finite state already represents the true
public control problem. For an abstract encoder model, use the separate
uniform pushforward, clock and terminal conditions in
[ENCODER_CONTROL_ERROR.md](ENCODER_CONTROL_ERROR.md). If they supply
\(\epsilon_0\), and (6) applies to the abstract model, the lifted policy obeys
\[
 V_0^*(x)-V_0^\pi(x)
 \le\min\{4,2\epsilon_0+b_0^*+b_0^\pi\}.
 \tag{8}
\]
This follows by comparing true and abstract optima once, applying the
abstract policy bound, and comparing the deployed policy values once.
The fresh scalar-value samples here do not estimate the uniform encoder
pushforward error needed for that separate comparison.

If the representation bound itself is probabilistic, (8) holds on the
intersection of its event and the calibration event. A representation failure
budget alpha_repr and a calibration budget alpha_cal give joint coverage at
least 1-alpha_repr-alpha_cal; independence is not required. Include any other
statistical terminal or clock bounds in the same allocation.

For repeated adaptive research rounds, allocate a deterministic sequence
\(\alpha_j>0\) whose sum is at most \(\alpha_{\mathrm{total}}\), for example
\(\alpha_j=\alpha_{\mathrm{total}}2^{-(j+1)}\), \(j=0,1,\ldots\).
At each round, freeze the current artifacts conditional on all prior results
and obtain the required fresh conditional samples. The conditional failure
bound and a countable union bound control any erroneous declared bound across
the rounds by \(\alpha_{\mathrm{total}}\).

This is not a fixed-sample interval that can be watched continuously until it
passes. Within a round, counts and allocation are fixed in advance. An aborted
or unsupported row remains unavailable. Reusing the same validation outcomes
to tune weights, change state bins, pick clocks or choose an unregistered
sample count violates the stated construction. Natural environment drift
also needs a separate model; this result does not equate different laws.

## 6. Executable protocol obligations

A concrete implementation records the frozen state/action enumeration,
objective and chronology; each row's independent sample unit, planned count
and alpha; full successor observations; critic inputs and words; outward
mean/transform intervals; residuals (4); and backward bounds (5).

Correlated prompts from one image are one source group, not independent
replicates. Shared uncertainty across modalities remains in the joint
successor. Data collection, all candidate actions, all critics and rejected
work incur their actual costs. Missing actions or an empty row cannot be
filled with a zero score.

No new reference, model, encoder or head execution accompanies this note.
The native capture pilot remains a fixed-input integration experiment.
Implementing this calibration against actual controlled generation and
independent source groups is a separate empirical step.
