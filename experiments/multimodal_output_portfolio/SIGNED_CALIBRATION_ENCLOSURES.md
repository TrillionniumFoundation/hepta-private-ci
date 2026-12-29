# Signed nonlinear calibration envelopes

The fresh-data result in [FRESH_CRITIC_CALIBRATION.md](FRESH_CRITIC_CALIBRATION.md)
supplies simultaneous intervals for conditional means of a frozen critic.
This note propagates those same intervals without discarding the direction of
continuation error. It uses no additional samples or failure-probability budget.
The fixed objective, legal actions, clocks and disclosure chronology of that
finite public-information model remain in force.

## 1. The common probability event

Let \(v_t(s)\in[-4,0]\) be the frozen critic. Work on the simultaneous event
\[
 m^-_{t,s,a}\le P_t(\cdot\mid s,a)v_{t+1}\le m^+_{t,s,a},
 \qquad -4\le m^-_{t,s,a}\le m^+_{t,s,a}\le0.
 \tag{1}
\]
The fresh-data construction gives this event conditional on the complete prior
training history with probability at least \(1-\alpha\). Exact known transition
rows can instead supply deterministic intervals. These two sources of intervals
must be identified separately in experimental records.

Write
\[
 \Phi_E(m)=\frac{4Em}{4+(1-E)m},\qquad E\ge1.
\]
Its denominator is at least four on the declared range. The transform is
increasing, with derivative at most \(E\).

Use \(K=*\) for the optimal value and \(K=\pi\) for a feasible deterministic
Markov policy's value. A policy selected from the simultaneous action table
is permitted under the fresh-data theorem. This does not change the frozen
critic, model, clocks or objective.

## 2. A signed backward recursion

For fully known terminal functions initialize
\[
 \ell_T^K=\min_s\{g(s)-v_T(s)\},\qquad
 u_T^K=\max_s\{g(s)-v_T(s)\}.
 \tag{2}
\]
Otherwise an independently justified terminal-error enclosure is required;
its probability of failure, if any, must be added to the overall error budget.
For that case, intersect the admitted error enclosure with \([-4,4]\),
reject an empty intersection, and use
\(L_T^K(s)=\max\{-4,v_T(s)+\ell_T^K\}\) and
\(U_T^K(s)=\min\{0,v_T(s)+u_T^K\}\) as computable terminal endpoints.
Reject any empty terminal interval as well. These endpoints enclose the unknown
terminal value; they do not evaluate an unknown \(g\).
For every row at the preceding stage, define
\[
 \begin{split}
 c^{K,-}_{t,s,a}&=\max\{-4,m^-_{t,s,a}+\ell_{t+1}^K\},\\
 c^{K,+}_{t,s,a}&=\min\{0,m^+_{t,s,a}+u_{t+1}^K\},\\
 A^{K,-}_{t,s,a}&=\Phi_{E_t(s,a)}(c^{K,-}_{t,s,a}),\\
 A^{K,+}_{t,s,a}&=\Phi_{E_t(s,a)}(c^{K,+}_{t,s,a}).
 \end{split}
 \tag{3}
\]
The intersection with \([-4,0]\) must be nonempty. An empty intersection is an
inconsistent or unsupported input row; an implementation reports that failure
instead of replacing it with a point.

For optimal values, take
\[
 L_t^*(s)=\max_a A^{*,-}_{t,s,a},\qquad
 U_t^*(s)=\max_a A^{*,+}_{t,s,a}.
 \tag{4}
\]
For policy values, select the action \(\pi_t(s)\):
\[
 L_t^\pi(s)=A^{\pi,-}_{t,s,\pi_t(s)},\qquad
 U_t^\pi(s)=A^{\pi,+}_{t,s,\pi_t(s)}.
 \tag{5}
\]
Then retain both signed endpoints
\[
 \ell_t^K=\min_s\{L_t^K(s)-v_t(s)\},\qquad
 u_t^K=\max_s\{U_t^K(s)-v_t(s)\}.
 \tag{6}
\]

### Theorem

On event (1), for every stage and public state,
\[
 L_t^K(s)\le V_t^K(s)\le U_t^K(s),\qquad
 \ell_t^K\le V_t^K(s)-v_t(s)\le u_t^K.
 \tag{7}
\]
With known terminal functions take \(L_T^K=U_T^K=g\); otherwise use the
admitted terminal endpoints specified above. No independence between state
errors, action errors or recursion stages is needed beyond the sampling
conditions already used to obtain (1).

**Proof.** Equation (2), or the admitted terminal enclosure, gives the terminal
statement. Suppose the signed
child-value bound holds. Positivity and unit mass of the true transition row
imply
\[
 P_tv_{t+1}+\ell_{t+1}^K
 \le P_tV_{t+1}^K
 \le P_tv_{t+1}+u_{t+1}^K.
\]
Combining with (1) and the known range of \(V_{t+1}^K\) gives (3).
The intersection contains the true conditional mean and is nonempty.
Apply the increasing transform. Taking maxima over all legal actions preserves
both inequalities for the optimal operator; selecting the declared policy
action does so for the policy operator. Subtract \(v_t(s)\), then take the
minimum and maximum over states. This gives (6)–(7).
\(\square\)

## 3. Comparison with symmetric residual propagation

Let \(b_t^K\) be the radius constructed from the same critic, intervals and
terminal functions in the fresh-data theorem:
\[
 b_T^K=\|v_T-g\|_\infty,\qquad
 b_t^K=\min\{4,d_t^K+\overline E_t b_{t+1}^K\}.
\]
Here \(d_t^K\) uses unshifted transformed mean intervals and
\(\overline E_t=\max_{s,a}E_t(s,a)\). The displayed terminal norm is for
known terminal functions. When only a terminal-error enclosure is admitted,
compare with the symmetric radius from that same enclosure,
\(b_T^K=\max\{|\ell_T^K|,|u_T^K|\}\), not an unavailable exact norm.
Then
\[
 -b_t^K\le\ell_t^K\le u_t^K\le b_t^K.
 \tag{8}
\]
The signed construction is therefore at least as precise at every stage.

**Proof.** The terminal assertion is immediate. If both signed child endpoints
lie in \([-b_{t+1}^K,b_{t+1}^K]\), each shifted, range-intersected mean endpoint
in (3) differs from its unshifted endpoint by at most \(b_{t+1}^K\).
The transform changes it by at most \(E_t(s,a)b_{t+1}^K\).
Maxima and policy selection preserve the common bound. The unshifted endpoints
differ from \(v_t(s)\) by at most \(d_t^K\). Transformed and critic values lie
in \([-4,0]\), so their difference is also bounded by four. Apply (6).
\(\square\)

The same event gives a direct initial policy-regret bound
\[
 0\le V_0^*(s)-V_0^\pi(s)
 \le\min\{4,U_0^*(s)-L_0^\pi(s)\}.
 \tag{9}
\]
Its right side is no larger than \(\min\{4,b_0^*+b_0^\pi\}\).
On event (1), the difference in (9) is nonnegative because the feasible
policy is included in the optimal comparison.

For separately calibrated frozen candidate and baseline critics, allocate
the original error probability across both. A sufficient improvement condition
is
\[
 L_0^{\mathrm{cand}}(s)>U_0^{\mathrm{base}}(s).
 \tag{10}
\]
Use the same external objective, chronology and transition mechanism.
The endpoint comparison is stronger than replacing each endpoint with its
symmetric critic-radius bound. Calibration remains selection evidence,
separate from an independent final task evaluation.

## 4. A nonvacuous exact example

Consider one action, one parent and one terminal state, with \(E=4\),
\(g=-2\), \(v_T=-3\) and \(v_0=\Phi_4(-3)=-48/13\).
Suppose the admitted conditional-critic-mean interval is
\([-13/4,-11/4]\), which contains its true mean \(-3\).

The symmetric construction has \(b_T=1\), \(d_0=64/637\), hence \(b_0=4\).
The signed terminal error is \(\ell_T=u_T=1\). Equation (3) yields
\[
 [L_0,U_0]=[-144/43,-112/37],\qquad V_0=-16/5,
\]
and therefore
\[
 [\ell_0,u_0]=[192/559,320/481].
\]
The positive sign is retained and the interval contains the exact answer.
These are rational identities in a declared model. They are not CLIP
measurements or an estimated population confidence level.

If the frozen critic's complete range is known, each mean interval may also
be intersected with
\([\min_s v_{t+1}(s),\max_s v_{t+1}(s)]\).
Here the constant terminal critic gives the exact mean \(-3\); that
intersection makes the signed recursion return exactly \(-16/5\).

## 5. Implementation and research use

Inputs include the frozen critic, terminal values, complete action menus,
registered clocks, mean intervals and their provenance. Record which source
groups supplied stochastic rows and how alpha was allocated. Floating
implementations need outward enclosures; an exact reference may use rationals.

For a fixed policy or the finite optimal operator the recurrence is linear
in the number of enumerated rows. It needs one interval per state/action row
and two signed error endpoints per stage and value type. It invokes no encoder,
generator, optimizer or transition sampler. This counts interval operations;
precision, bit complexity and physical I/O are separate costs.

It can replace the symmetric step after the same frozen-critic calibration.
Missing actions, model misspecification, changed disclosure schedules and
clocks chosen after outcomes remain separate defects. Encoder abstraction
error still needs the uniform conditions in
[ENCODER_CONTROL_ERROR.md](ENCODER_CONTROL_ERROR.md); probabilistic
representation bounds require their own allocation of failure probability.

## 6. Fixed exact reference

The [reference source](signed_calibration_reference/signed_calibration_exact.body.js)
and [original result](signed_calibration_reference/RESULT.json) cover a frozen
grid of 648 finite two-stage, two-state, two-action models and all 16
state-dependent deterministic policies in each model. All 10,368 policies
satisfy the exact value and regret enclosures. The program completed 944,257
rational domain, equality and enclosure checks, including every displayed
fraction in Section 4.

Among the 22,032 root-state intervals evaluated for the optimal value and
16 policies per model, 5,698 are strictly narrower than the range-clipped
symmetric intervals. All 106 candidate-versus-policy-zero comparisons whose
intervals separate have positive exact value differences. These counts describe
this fixed algebraic grid; they are not success rates on a sampled population.
The mean intervals were constructed to contain known model means. There was
no transition sampling, CLIP call, head update, H job or deployment.

The immutable source was sealed and read back before its one V8 BigInt
execution. [The reference instructions](signed_calibration_reference/README.md)
state its entry format and limits. The known-terminal reference does not test
the external unknown-terminal branch; that branch follows the stated proof
and requires its own valid input enclosure.
