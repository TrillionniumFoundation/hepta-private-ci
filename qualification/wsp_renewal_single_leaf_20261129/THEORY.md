# Exact inverse events for one arbitrary Q147 coefficient

## Status and answer

This is a proof and implementation recommendation, with zero new model, scalar-score, graph or optimizer executions. It does not change the frozen fixed-B cell study or the already implemented bias sweep.

An arbitrary single coefficient admits the same complete represented-coordinate policy partition as the bias, under the source and arithmetic premises below. Its event can be found by a short sequence of exact inverse rounding cuts. Every intermediate cut must be quantized back to binary64 before the next inverse operation. A single real-affine inversion is incorrect.

The result is a conditional global optimum on one declared scalar slice and supplied finite graph family. It is not a joint147-coordinate optimum, a production certificate or a claim about new worlds.

## 1. Actual computation and fixed premises

Fix action k in 1,2,3 and column j in 0,...,48. All other 146 original Q coefficients, the 49 Belief coefficients, all graph laws/masks and all hidden rows remain unchanged. For one node write h=H[j] and w=Q[k,j]. The represented product is

    y0 = RN(h*w),

where RN is binary64 round-to-nearest, ties-to-even with gradual underflow. Following the edited leaf to the reduction root gives

    yi = RN(yi-1 + ci), i=1,...,L.

Each ci is the already rounded result of a disjoint fixed sibling subtree, not the real sum of its leaves. A variable on the right of an addition has the same numerical equation. Exact-zero sign still follows the actual operation; the final default +0 produces the same numerical policy comparison.

Required premises are finite stored parameters and hidden rows, the pinned49-product tree, a separately materialized product buffer with only this one product varying, the same RN/gradual profile and finite fixed sibling values. No fused multiply-add, alternate reduction association, weight-dependent hidden state or edited Belief is admitted. Source/carry authentication is independent of baseline agreement.

The exact NumPy 2.3.5 source is [loops_utils.h.src](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_utils.h.src) with SHA256 ed85d5b99f0b457cb7a316bf8c4acb884034bbbb81a89c5cedb62be80bf7c4f8, together with [loops_arithm_fp.dispatch.c.src](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_arithm_fp.dispatch.c.src), SHA25675352da4b6a7bd3140d3893b969e3d17038446c9e25c15130f78c340238c95de.

For 49 leaves, lane l starts at product l and adds l+8,...,l+40. The eight lane results combine as

    ((r0+r1)+(r2+r3))+((r4+r5)+(r6+r7)),

with RN at each addition. Leaf 48 is then added, followed by the default outer +0.

For j=l+8m<48: m=0 contributes five later lane additions; m>=1 contributes one fixed-prefix addition and 5-m later lane additions. There are then three balanced-tree additions, the fixed bias addition and outer +0. Thus L<=10. For j=48 the path has two additions; h=+1 makes its product exact. This agrees with the existing [bias core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/478100f05cbf5075e8f34035edf8ed7d086430e7/qualification/wsp_renewal_single_bias_20261129/single_bias_sweep.py).

## 2. Two distinct orders must not be confused

Let F be finite binary64 words, ordered by the existing signed-word key: negative numbers, -0, +0, positive numbers. Both zero words remain valid parameter artifacts.

Arithmetic comparisons instead use numerical order, where -0=+0. Define prev_num(t) and next_num(t) as numerical neighbours: for either zero, these are -eta and +eta, where eta=2^-1074. An adjacent parameter word is a different concept: the word immediately before +0 is -0.

Define ceil_F(b,closed) as the first finite word whose exact real value is >=b when closed, or >b otherwise. Define floor_F analogously with <= or < and the last word. Bounds are exact rationals. Empty and universal cuts are explicit sentinels.

The existing first_represented procedure provides ceil_F with an independently checked adjacent-word bracket. Floor is obtained by reflecting both the exact bound and word order:

    floor_F(b,closed) = negate_word(ceil_F(-b,closed)).

Negation reverses ordered word keys, including the two zero words. Thus the largest word with value<=0 is +0, while the smallest with value>=0 is -0. Fractions erase zero signs only in real inequalities; stored parameter words and final tie selection do not.

Do not use a word predecessor when forming a rounding midpoint at zero. Do not use a numerical predecessor when certifying the nearest admissible parameter word.

## 3. Lemma: one RN output cut has an exact real preimage

For a finite target T above the least finite numerical value, let

    beta(T) = (prev_num(T)+T)/2,
    even(T) = (stored significand least bit is0).

For a real z whose rounded result is finite,

    RN(z)>=T  iff  z>=beta(T) if even(T),
                      z> beta(T) otherwise.

Proof: the rounding cell below T ends at its midpoint with the adjacent lower numerical value. Nearest-even assigns the midpoint to T precisely when T is even. All larger real inputs round to T or above. This statement includes binade transitions and normal/subnormal boundaries because it uses the actual adjacent values, not an assumed uniform ULP.

At T=0 the midpoint is -eta/2 and zero is even; both rounded zero signs satisfy the comparison. At T=eta the midpoint is eta/2 and eta is odd; equality rounds to zero and is excluded.

A strict comparison RN(z)>c is first converted to RN(z)>=next_num(c). If c is the maximum finite value, this is NONE under the finite-output contract. A weak cut at the least finite value is ALL. Handle these sentinels before attempting an infinite midpoint.

## 4. Lemma: exact backward inversion through a rounded addition

Suppose the current winning set is yi>=T in represented numerical values. Using yi=RN(yi-1+ci), the previous represented value must satisfy

    yi-1 >= beta(T)-ci,  if even(T),
    yi-1 >  beta(T)-ci,  otherwise.

Therefore its exact represented winning cut is

    Ti-1 = ceil_F(beta(T)-ci, even(T)).

All quantities inside the cut are exact interpretations of stored words. Convert to Ti-1 before inverting the next layer. ALL/NONE propagate on the admitted finite path.

Applying this rule from L down to 1 proves, by induction, that the final argmax condition is equivalent to one represented cut y0>=T0. Quantization does not lose any possible prefix value because every yi is itself binary64. Plateaus, cancellation and subnormal results are included.

## 5. Lemma: the final inverse multiplication

For nonzero h, apply the RN-cut lemma once to y0=RN(h*w). Let b=beta(T0) and closed=even(T0).

- If h>0: winning words satisfy w>=b/h when closed, or w>b/h otherwise. Use ceil_F.
- If h<0: winning words satisfy w<=b/h when closed, or w<b/h otherwise. Use floor_F.
- If h=+0 or -0: the numerical product is constant zero for every finite w. The entire numerical addition path is constant. Decide the fixed policy once; never divide by zero.

Division is exact rational division, not a rounded reciprocal multiplied by a rounded midpoint. A subnormal h is nonzero and uses the same rule.

For h>0 there is at most one transition from the fixed rival into k. For h<0 there is at most one transition from k to the fixed rival. The latter event is the successor word of the last winning word, not a positive-slope first-winner formula with a sign attached.

If the inferred event lies inside the admitted interval, qualify the actual path on the event word and its immediate previous word. A positive-slope event must fail then win; a negative-slope event must win then fail. Reconstruct and compare the original score bits independently. These checks catch implementation mistakes; source and arithmetic premises remain necessary for the full-domain proof.

### Backward-cut pseudocode

    certify all fixed siblings and BOTH complete endpoint traces finite
    compute original decoder rival, weak/strict comparison and endpoint winners
    if masked or endpoint winners agree: return the certified constant policy
    if h is either zero: require equal numeric endpoint winners; return constant
    T = ceil_F(rival_score, closed=(k<rival))
    for c in reversed(fixed_path_constants):
        if T is NONE or ALL: stop
        if T is the least finite numerical value: T=ALL; stop
        T = ceil_F(beta(T)-exact(c), closed=even(T))
    if T is NONE or ALL: compare with certified endpoint winners; refuse any contradiction
    else:
        b, closed = beta(T), even(T)
        if h>0: first=ceil_F(b/exact(h),closed); classify/intersect; otherwise event=first, rival -> k
        if h<0: last=floor_F(b/exact(h),closed); classify/intersect; otherwise event=word_successor(last), k -> rival
    ALL/NONE or an out-of-domain boundary must agree with the endpoint decisions
    verify actual event and previous-word winners, or certified constant endpoints

ALL/NONE are conditions on the admitted finite path. In an already certified nonconstant endpoint case, a universal or empty backward cut is a contradiction and must refuse; it is not permission to fabricate an infinite midpoint. In particular prev_num(-MAX) is never used in an inverse midpoint.

## 6. Finite domain, endpoint guards and radius

Let M be the largest finite binary64 value. The original one-coordinate slice is the exact stored-word set

    4*(w-w0)^2 <= sum(all 147 original Q words squared),  -M<=w<=M.

It is a consecutive ordered-word interval, possibly containing both zeros. Use the existing two exact-predicate radius searches with column j substituted for48. Other edited coordinates cannot silently reuse the full original radius.

Before inverse-event work, evaluate and record every intermediate operation of the complete actual path at both admitted endpoints and verify all fixed sibling subtrees are finite. The proposed admission requires these intermediate checks, not only a final-output check. RN multiplication and addition are monotone in their real argument. Thus every intermediate path is monotone in w for h>0 and antimonotone for h<0. Finite endpoint intermediates bound every interior intermediate.

If an endpoint or fixed sibling overflows, refuse the whole query under the current bias contract. Do not silently shrink the declared scalar sphere to a finite subinterval. NaN and infinite stored inputs are refused before ordering. The overflow midpoint has magnitude M+2^970; ties there round to infinity. The finite contract avoids treating infinity as another sortable finite target.

For the actual tanh hidden profile |h|<=1, multiplication of finite w cannot overflow. Addition overflow still needs the endpoint/sibling checks. Directed rounding, FTZ, DAZ, extended accumulation and contraction require separate proofs; the RN inverse formula is not automatically valid there.

## 7. From decoder threshold to one complete event schedule

For each legal edited action k, find the lowest-index maximizing unedited legal rival r with fixed represented score c. Under the original decoder, k wins iff q_k>=c when k<r, and q_k>c when k>r. Fixed masked actions have no event. The current Renewal profile always supplies an unedited legal rival.

Collect events from every state of every supplied world, including previously unreachable states. Each event stores its word and resulting winner, because some hidden values are positive and others negative. Different states may enter and exit k at the same parameter word.

Apply every event at one word simultaneously, then evaluate the affected worlds. All complete policies are constant on every interval between consecutive event words. Exact finite-DAG evaluation consequently gives a constant initial-value vector on each interval.

The existing bias objective and per-world non-degradation gate can be reused on these complete cells. Zero-weight worlds still obey their individual gate. Choosing the best feasible cell and its nearest stored parameter word exhausts the declared coordinate. KEEP is represented by the original word and remains feasible.

Use the original tie order: exact objective, exact displacement, preservation of the original word, then ordered word key. If an optimal non-incumbent interval contains both zeros and both are equally near a nonzero center, prefer -0 under that final key rule. If the original word itself is either zero, prefer that exact original word.

A budget stop, unresolved source/tree/profile identity or incomplete event enumeration gives no complete-coordinate optimum certificate. It is not an infeasibility certificate for the 147-dimensional ball.

## 8. Counterexamples and necessary controls

1. Flattening the chain is false. For h=1, c1=1, c2=-1 and w=2^-53, RN(RN(w+1)-1)=0, while the real affine result is w>0. The strict-positive event is just above 2^-53, not just above the underflow midpoint eta/2. Requantizing the intermediate target is essential.
2. Baseline agreement is insufficient. At w0=0, both the preceding rounded chain and the identity function produce zero; at w=2^-53 their outputs differ. No old-score subtraction identifies the hidden rounding path.
3. Negative h reverses the policy event. With q=RN(-w), rival STOP score0 and k>STOP, k wins only for w<0. Both zero words lose. Reusing an entering-event update makes the policy wrong on both sides.
4. Underflow is a real boundary. With h=eta and goal q>0, w=1/2 rounds to zero; next_num(1/2) rounds to eta and wins. For h=-eta the winning set is w<-1/2, with the opposite endpoint inclusion.
5. Mixed simultaneous events must be batched. A positive-slope row can enter k at w=1 while a negative-slope path RN(1-w) loses to lower-index STOP at that same word. If the two worlds' favourable k decisions are applied one at a time, an intermediate vector can falsely appear to achieve both rewards although no parameter word realizes it.
6. Zero-word artifact ties remain. A nonzero positive incumbent and an optimal interval ending at +0 can make -0 and +0 equally near. Numerical clamping alone selects the wrong final word unless the original tie rule is applied.
7. A different association or nonfinite sibling invalidates the path proof. Every lane prefix and fixed sibling must come from the original tree. Final baseline equality cannot repair an incorrect extraction away from the baseline.

These are mathematical cases and proposed manufactured controls. No new control program or actual checkpoint evaluation was run in this proof deliverable.

## 9. Implementation recommendation and cost scope

A bounded pure extension is justified. Reuse existing word/radius/quantization/DAG machinery; add a source-derived leaf-path extractor, inverse-add cut and inverse-multiply cut, and signed enter/exit events. Preserve the bias implementation as a direct regression case for column 48. Test all lane positions, mixed signs, zero pairs, ties, subnormals, cancellation and a simultaneous-enter/exit false-policy example before a separately frozen actual study.

Per row, there are at most ten inverse-add steps plus one inverse-multiply step, instead of a 64-probe numerical score search. This is an operation-count bound, not a measured speedup over the current bias solver, which already uses a direct midpoint inverse. Exact rational size limits and all failed arithmetic must be metered.

Fixed-product and sibling extraction, actual scalar path evaluations, original-score verification, event sorting, exact DPs and replay are real computation. A no-autograd coordinate solver is still an optimizer. It must not be described as zero inference, zero optimization or a free GPT-only weight understanding step.

DP evaluation can dominate when many distinct events affect many worlds. An actual study should first declare one coordinate and a complete budget. It must not scan all 147 coordinates for free, choose using previously failed fresh worlds or transfer an old complete-coordinate claim to a new coefficient.

The appropriate next artifact is this pure conditional extension with independent manufactured controls. Actual candidate serialization, full graph utility gates, rollback and external evaluation stay separate. No current scientific protocol, selected head, successful or failed result, or fresh-world conclusion is changed here.
