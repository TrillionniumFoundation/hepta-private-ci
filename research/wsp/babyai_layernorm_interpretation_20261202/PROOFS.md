# What the fixed-epsilon edit and the final noninferiority gate can establish

This is analytic interpretation of the already frozen study. It creates no model, activation, task or new checkpoint; it does not alter the final source, candidates, seeds, budgets or hypothesis family. The final evaluation remains locked pending its complete execution closure.

## 1. A sharp real-arithmetic bound for scaling before LayerNorm

Let a LayerNorm input be x in R^d, with mean mu, population variance v, positive epsilon e, learned gain gamma and bias beta. For a positive scale s,

    LN_e(s*x)_i - LN_e(x)_i
      = gamma_i * (x_i-mu)
        * [1/sqrt(v+e/s^2) - 1/sqrt(v+e)].

This identity is for real arithmetic and ideal scaled preactivations. It is not a claim about two finite-precision executions, parameter rounding, intermediate overflow, FMA ordering or the actual reachable-state set.

If s<1, the coordinatewise normalized amplitude contracts. With fixed epsilon, a constant gain correction cannot make the two functions equal for every positive variance: the required correction depends on v. The special cases are a restricted constant-variance domain, zero centered coordinates, zero gain, or s=1.

For any centered vector, Cauchy-Schwarz gives

    |x_i-mu| <= sqrt((d-1)*v).

Equality is attained when the other d-1 centered coordinates all equal -(x_i-mu)/(d-1). Thus

    |LN_e(s*x)_i - LN_e(x)_i|
       <= |gamma_i| * sqrt(d-1) * f(v/e),

where for 0<s<1,

    a = 1/s^2,
    f(t) = sqrt(t/(t+1)) - sqrt(t/(t+a)),  t>=0.

The endpoints t=0 and t=infinity give zero. Differentiating for t>0 yields

    f'(t) = [1/(t+1)^(3/2) - a/(t+a)^(3/2)]/(2*sqrt(t)).

Set b=a^(1/3). The unique interior maximum is

    t_star = b^2/(b+1),
    max f = (b-1)/sqrt(b^2+b+1).

Consequently the uniform bound is sharp over unrestricted real vectors:

    |Delta LN_i| <= |gamma_i| * sqrt(d-1)
                   * (b-1)/sqrt(b^2+b+1),  b=s^(-2/3).

A centered equality vector with variance e*t_star achieves it. This is an existential LayerNorm counterexample, not a claim that the fixed checkpoint produces that vector for any legal BabyAI observation.

For the already selected s=1/32 and d=256, b is approximately10.07937, t_star approximately9.16963, and the maximum normalized factor is approximately0.85535. The corresponding coordinate bound is approximately13.65890 times |gamma_i|. The exact expressions above, rather than these rounded displays, define the result. A low-variance regime can therefore change substantially under a pure fixed-epsilon FC rescaling even when the disclosed task outcomes were unchanged.

By contrast,

    LN_(s^2*e)(s*x) = LN_e(x)

holds in real arithmetic for every s>0. This explains the mathematical role of the separate coupled-epsilon profile, while the successful fixed-epsilon ablation shows that changing epsilon was unnecessary on the evaluated disclosed corpus. Neither statement implies global Half bitwise equivalence. The actual qualification separately checks finite parameters, intermediate values, native LayerNorm cache agreement and task outcomes.

## 2. A basic sufficient action-margin certificate

If the LayerNorm output goes through coordinatewise ReLU and then a linear action head H, the change in an action difference is bounded by

    |Delta(logit_a-logit_b)| <= sum_j |H[a,j]-H[b,j]| * |Delta LN_j|.

ReLU is1-Lipschitz. Thus a positive pre-edit action margin larger than this bound is a sufficient preservation certificate for that state. For a state set, every state must satisfy the certificate, or the bound must be made uniform over that set.

This yields a useful future distinction. A parameter-level analytic identity can certify ideal functional equivalence. A finite-precision enclosure plus a margin lower bound can certify action preservation. A finite task suite establishes the observed task behavior under the fixed evaluation profile. These are different claims and should remain separately labelled.

For the current checkpoint, no global margin or reachable-state lower-variance certificate has been computed. The bound does not select another k, modify a weight, access a final seed or authorize another qualification.

## 3. A stronger certificate that respects the actual post-LayerNorm ReLU

The captured FilmPolicy source explicitly computes

    u = ReLU(LayerNorm(fc(z)))
    logits = head(u).

A direct linear-head argument that omits this ReLU is not valid for this checkpoint. Let q be the gain-multiplied normalized centered vector before adding LayerNorm bias beta. Write the action head as W and b. For the original and ideally rescaled FC preactivation,

    y_old = q + beta,
    y_new = r*q + beta = r*y_old + (1-r)*beta,
    z_old = W*ReLU(y_old) + b,
    z_new = W*ReLU(y_new) + b,
    r = sqrt((v+e)/(v+e/s^2)).

For 0<s<=1, r lies in [s,1]. For s>1, r lies in [1,s]. In every case r is positive.

### A global sufficient condition requiring only the stored parameters

Suppose every component of head bias b is equal, and for each coordinate j with beta_j nonzero, W[:,j] is constant across actions. Then, for every real preactivation vector and every s>0,

    z_new[a] - z_new[c] = r*(z_old[a] - z_old[c]).

To prove it, the head contributions from coordinates with beta_j nonzero cancel in every action difference. In all remaining coordinates beta_j=0, so ReLU(r*q_j)=r*ReLU(q_j). The common head bias also cancels. This preserves every strict ordering and every tie, hence also the first-index argmax.

A useful special case is beta=0 and common head bias. The test is sufficient; failure does not prove action drift or model degradation. Equal values of the hypothetical no-ReLU offset W*beta+b alone are not enough, because an intervening ReLU can select different subsets of those terms.

This condition can be tested with exact dyadic arithmetic on the pinned checkpoint words without a model, activation, environment, task or label. The accompanying audit is a separate read-only mechanistic diagnostic, not a new final qualification gate, and has not yet executed at this document's creation.

### A sharper uniform residual bound when the exact condition fails

For 0<r<=1, define

    e_j = ReLU(r*q_j+beta_j) - r*ReLU(q_j+beta_j).

Monotonicity and the unit Lipschitz constant of ReLU give

    (1-r)*min(beta_j,0) <= e_j <= (1-r)*max(beta_j,0).

For actions a,c, let w_j=W[a,j]-W[c,j], delta_b=b[a]-b[c], and m_old=z_old[a]-z_old[c]. Then

    r*m_old + (1-r)*L_ac <= m_new <= r*m_old + (1-r)*U_ac,
    L_ac = delta_b + sum_j min(w_j*beta_j,0),
    U_ac = delta_b + sum_j max(w_j*beta_j,0).

The bounds require no assumption that the ReLU mask is unchanged. They are exact real-arithmetic inequalities, with L and U computable as exact dyadics from the parameter words. They are sharp over independent unrestricted q coordinates; actual normalized-vector constraints can make the bounds conservative.

For a unique old winner a with m_old>0, L_ac>=0 implies positive new margin for every r>0 in this range. If L_ac<0, s*m_old+(1-s)*L_ac>0 is sufficient for all r in [s,1]. A simpler two-sided bound uses C_ac=abs(delta_b)+sum_j abs(w_j*beta_j):

    |m_new-r*m_old| <= (1-r)*C_ac.

These certificates still require an actual or certified old margin to make a state-level claim. No global reachable-state margin is asserted here.

### Fixed masks and finite state certificates

If the same diagonal ReLU mask M applies before and after scaling, then

    d_M = W*M*beta + b,
    z_new = r*(z_old-d_M) + d_M.

A common d_M across actions preserves the ideal argmax within that mask. A general state can instead be analyzed as a function of r: the only possible breakpoints are r=-beta_j/q_j when q_j is nonzero. Between the finitely many breakpoints, each action difference is affine. Therefore its minimum on a closed r interval occurs at an endpoint or a breakpoint. To preserve an old first-index winner a on the entire interval, require m_a,c>0 at every endpoint and breakpoint for c<a, and m_a,c>=0 there for c>a. This explicitly handles ties at a ReLU kink and preserves the declared first-index rule. Piecewise affine interpolation then extends these comparisons to the whole interval. This gives a complete real-arithmetic interval test for a fixed q, without assuming a mask remains fixed. Actual finite-precision errors need their own enclosure; reading stored caches does not turn these ideal identities into an F32/Half word proof.

## 4. Exact interpretation of the frozen K10 retention gate

The approved retention family uses per-candidate alpha1/400 and target conditional break probability3/500. N is the number of baseline successes on the old mission; B is the number of those successes lost by a fixed candidate. For this1024-seed design, the exact acceptance gate is

    BinomialCDF(N,B,3/500) <= 1/400.

The previously verified integer boundary is N=995,B=0 fails and N=996,B=0 passes. For N<=1024 and B>=1, monotonicity in N and B gives

    CDF(N,B) >= CDF(1024,1) > 1/400.

Therefore, within this frozen design, retention acceptance is exactly:

    N >= 996 and B = 0.

A single observed break does not pass this strong confidence gate, even though its empirical rate1/N can be below0.6%. Non-acceptance means the declared upper-confidence-bound requirement was not established; it does not automatically mean the observed break fraction exceeded the target.

Conditioned on N, an ideal IID population with true conditional break probability q can pass the zero-break condition with probability (1-q)^N, provided N>=996. This is a power limitation of the intentionally strict gate. It is not a reason to relax the predeclared test after seeing final outcomes. Descriptive task quality, the31-comparison exact McNemar/Holm family, and retention qualification must all be reported separately.

The fixed1024-suite scores are deterministic. Population interpretation of CP and McNemar depends on the seeded task generator approximating IID task sampling and on each test's assumptions. The four exact KEEP aliases are structurally the same policy as base; their presence in the frozen K10/M31 labelled family is retained without adaptively reducing multiplicity.

## Evidence anchors

- Original final design: SHA298feec3dd3237b7c5b059f13a059ee4038809156890df8a24535563f903996d.
- Exact statistics core: SHA8c2becf57b5905b3cb156747cc4ffdfe18eab9766b1f3bb24ac38ca06832add5, unchanged in Git d893481bc03cfd4c67f72fc288d836cae4ca7fdd.
- Captured official FilmPolicy source: SHA599385fa07fb1b323be7c35fa45495d6b1ce8ab3bbb4ebc8dcaf910ec94e39ce; the current hidden dimension is256 and fixed original epsilon is1e-5.
- FC_ONLY historical complete results: SHA2595f4a161e3a39300e71ba945e02c54366b0c034efcbb6b87fd1113e8d08c55; both old/new disclosed tasks were127/128 in both dtypes, not127/0.
- Independent all15 stored-artifact audit: SHA0090dfe0eee3d62f236ec8af11d372483052d3c6b09f90e4711e9fa157a2a095; it does not regenerate rewards or prove behavior on all possible states.

All analytic observations here are independent of the unread final outcomes. No additional model execution or final-qualification gate is requested by this note.
