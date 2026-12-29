# Encoder-state error in a Riccati output controller

This result gives an explicit acceptance target for an encoder-driven output
controller. It applies to the scalar Riccati recursion already used by the
registered finite-state references. It connects representation, transition and
clock estimation errors to policy value. The terminal objective and feasible
action sets remain fixed.

## 1. The controlled recursion

Let a finite-horizon model have finite state and action spaces and stages
\(t=0,\ldots,T\). Every state has a nonempty feasible action set. The selected
action is known before the next transition. Let \(P_t(\cdot\mid s,a)\) be a
probability row, \(\kappa_t(s,a)\ge0\), and \(E_t(s,a)=e^{\kappa_t(s,a)}\).
For \(m\in[-4,0]\), define
\[
 \Phi_E(m)=\frac{4Em}{4+(1-E)m}.
\]
The terminal utility \(g(s)\in[-4,0]\) is measured against the immutable task
objective. The Bellman recursion is
\[
 V_T^*(s)=g(s),\qquad
 V_t^*(s)=\max_{a\in A_t(s)}
 \Phi_{E_t(s,a)}
 \left(\sum_{s'}P_t(s'\mid s,a)V_{t+1}^*(s')\right).
\]
A deterministic Markov policy replaces the maximum by its selected action.
Finite action sets make the maximum attainable. Monotonicity of the recursion
then gives an optimal deterministic Markov policy by backward induction.

The decision state is public information: the full public history or a
sufficient publicly observable information state. Each displayed flow row is a
declared information interval with its held clock fixed at entry and no
unrepresented intermediate public disclosure or control opportunity. Additional
public events during generation require a refined model with matching event
and clock order; retaining only the final observed history does not by itself
preserve this recursion. Random completion is not replaced by its mean duration.
The theorem does not assert that every continuous observation process has such
a finite representation.

This model makes the location of randomization explicit. A public lottery that
first reveals the action averages completed action values. It is not silently
replaced by mixing transition rows inside one nonlinear flow. Resource use,
termination and correlations between generated outputs belong in the declared
state and transition law. Costs must enter that registered model or its terminal
objective; the theorem does not permit deleting them.

## 2. Two sensitivity constants

For \(E\ge1\) and \(m\in[-4,0]\), the denominator is at least four, the image
remains in \([-4,0]\), and
\[
 \partial_m\Phi_E(m)=
 \frac{16E}{[4+(1-E)m]^2}\in[1/E,E].
\]
In particular, if both clock factors are bounded above by \(\bar E\), then
\[
 |\Phi_E(m)-\Phi_{\widehat E}(\widehat m)|
 \le \bar E|m-\widehat m|
       +|\log E-\log\widehat E|.
\tag{1}
\]

To prove the clock term, put \(q=-m/4\in[0,1]\). Differentiation with respect
to \(\kappa=\log E\) gives
\[
 \left|\partial_\kappa\Phi_{e^\kappa}(-4q)\right|
 =\frac{4Eq(1-q)}{[(1-q)+Eq]^2}\le1.
\]
The last inequality follows from
\[
 [(1-q)+Eq]^2-4Eq(1-q)=[(1-q)-Eq]^2\ge0.
\]
The bound is attained in the derivative at \(q=1/(1+E)\).
Integrate this bound along the clock interval, and the \(m\) derivative bound
along the utility interval, to obtain (1). Both endpoints and the connecting
clock interval obey \(1\le E\le\bar E\).

Thus an error in the log clock has an absolute local sensitivity of at most one.
An error in continuation utility can be amplified by \(E\). These two errors
should not share an arbitrary uncalibrated loss weight.

## 3. A finite-horizon model-error bound

Compare two models on the same state and feasible-action spaces and the same
public observation/decision chronology, with utilities \(g,\widehat g\), rows
\(P,\widehat P\), and clocks \(\kappa,\widehat\kappa\). Both terminal utilities
lie in \([-4,0]\), both log clocks are nonnegative, and the error bounds below
are nonnegative. The approximate utility estimates the same fixed task
objective; it does not introduce an actor-controlled assessor. Assume uniform bounds
\[
 \|g-\widehat g\|_\infty\le\delta_g,\qquad
 \operatorname{TV}(P_t,\widehat P_t)\le\delta_{P,t},\qquad
 |\kappa_t-\widehat\kappa_t|\le\delta_{\kappa,t},
 \qquad \max(E_t,\widehat E_t)\le\bar E_t.
\]
Here total variation for a finite probability row is one half of its
\(\ell_1\) distance. Each bound holds for every state and every feasible action,
including actions that the current policy rarely chooses.

Define
\[
 \epsilon_T=\min(4,\delta_g),\qquad
 \epsilon_t=\min\!\left\{4,\;
 \bar E_t(\epsilon_{t+1}+4\delta_{P,t})
       +\delta_{\kappa,t}\right\}.
\tag{2}
\]
Then
\[
 \|V_t^\pi-\widehat V_t^\pi\|_\infty\le\epsilon_t
 \quad\text{for every common deterministic Markov policy }\pi,
 \qquad
 \|V_t^*-\widehat V_t^*\|_\infty\le\epsilon_t.
\tag{3}
\]

**Proof.** At the terminal stage, (3) follows from the terminal bound and the
common utility range. Suppose it holds at stage \(t+1\). For any common action,
write the two continuation means as \(m,\widehat m\). Then
\[
 |m-\widehat m|
 \le \epsilon_{t+1}
       +|(P_t-\widehat P_t)\widehat V_{t+1}|
 \le \epsilon_{t+1}+4\delta_{P,t}.
\]
The last step uses the range length four and the total-variation convention,
not an assumption that probability errors have one sign. Apply (1), then use
the fact that both action values remain in \([-4,0]\). A fixed policy selects
one such pair of actions. For the optimal recursion, the difference of two
maxima is bounded by the maximum absolute actionwise difference. Induction
proves both claims. \(\square\)

If \(\widehat\pi\) is optimal for the approximate model, its regret in the
original model satisfies
\[
 0\le V_0^*(s)-V_0^{\widehat\pi}(s)
 \le \min\{4,2\epsilon_0\}.
\tag{4}
\]
Indeed, add and subtract \(\widehat V_0^*=
\widehat V_0^{\widehat\pi}\), and apply (3) twice. If the approximate solver
instead has a proved value suboptimality at most \(\eta\), replace the right
side by \(\min\{4,2\epsilon_0+\eta\}\).

Here \(\eta\) bounds the deployed policy's value gap to the approximate
model's Bellman optimum over the stated feasible policy space. Optimization
within a restricted shared-parameter actor class does not establish this gap.
Alternatively, the common-policy bound in (3) transfers a supremum over the
same restricted policy class in both models; that is a different comparator.

Dropping the range clamps in (2) yields the useful explicit upper bound
\[
 \epsilon_0\le
 \left(\prod_{j=0}^{T-1}\bar E_j\right)\delta_g+
 \sum_{t=0}^{T-1}
 \left(\prod_{j=0}^{t-1}\bar E_j\right)
 \left(4\bar E_t\delta_{P,t}+\delta_{\kappa,t}\right).
\tag{5}
\]
An empty product equals one. Equation (5) explains why a long effective clock
can require a substantially more accurate state/transition model even though
the one-step clock sensitivity is bounded.

## 4. Applying the bound to an encoder

Let \(x\) be a full Markov state and \(z=h(x)\) its encoded state. Assume all
states in an encoder fibre have exactly the same feasible action set, equal to
the abstract state's action set. Compare
the original model with a lifted abstract model
\[
 \widetilde g(x)=\widehat g(h(x)),\quad
 \widetilde\kappa_t(x,a)=\widehat\kappa_t(h(x),a).
\]
For transitions, compare the original pushforward distribution of \(h(X')\)
with \(\widehat P_t(\cdot\mid h(x),a)\). If the same uniform terminal, clock and
total-variation bounds hold for every original state and feasible action, the
induction above compares original values with
\(\widehat V_t(h(x))\). The lifted abstract policy consequently obeys (4).
One need not invent a distribution over states inside an encoder fibre:
the proof uses only the abstract next-state values and the actual pushforward.

Exact state abstraction is the zero-error case. If observations arrive during
generation, the encoded state must also account for the observed history,
remaining resources, current outputs and any latent-state belief needed for
these conditional bounds. Equality on a few observed transitions does not
supply the required uniform bounds. A statistical estimate needs coverage and
an uncertainty bound before it can be inserted into (2).
Deployment also needs a valid online update of the encoded information state,
or must retain the public history needed to recompute it. The value bound
itself does not construct that update.

A two-state counterexample makes the representation obligation concrete.
At an initial state, an exogenous fair observation \(x\in\{0,1\}\) is about to
arrive; the clock on this initial transition is \(E=2\). After observing it,
the controller chooses \(a\in\{0,1\}\). This decision-to-terminal transition has
\(E=1\). Terminal utility is zero for \(a=x\) and minus four otherwise.
A full-state controller obtains value zero at the initial state. If the
decision-state encoder maps both observations to one state, every deterministic
encoded controller, and every lottery independent of \(x\), has mean terminal
utility minus two. Its value at the initial state is therefore
\[
 \Phi_2(-2)=-8/3,
\]
so its initial-state regret is \(8/3\). With a unit initial clock, the regret
is two instead. More accurate downstream optimization cannot remove this
information loss. The explicit initial transition matters: a clock applied
before the observation is not interchangeable with one applied after the
observation. The decision transition has a unit clock, so lotteries there are
linear and do not introduce a different nonlinear averaging convention.

## 5. What the next experiment must measure

The initial frozen CLIP capture establishes actual encoder execution and a
source-bound feature interface. Feature normalization, reproducible hashes and
a nonzero head update do not estimate \(\delta_g,\delta_P,\delta_\kappa\).

A controlled-output experiment needs held-out evidence for the conditional
next-state law of each admitted allocation, the registered clock or resource
mapping, and the terminal joint-output score. Shared uncertainty between text,
image, audio and video outputs belongs in the joint state/law. Treating these
outputs as independent assets is an additional modeling hypothesis.

The relevant comparison includes a fixed allocation, an equally resourced
contextual controller and the NDU controller. A common encoder, common feasible
actions, a fixed external objective and matched computation make a policy-value
difference interpretable. For a state abstraction claim, report the actual
coverage and uncertainty entering (2), together with the observed policy value.
This finite-state theorem supplies a sufficient error budget; it is not a
measured error budget for the current CLIP pilot or a theorem for every NDU
generator.
