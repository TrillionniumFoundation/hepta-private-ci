# B49 terminal-direction conditions and finite exact certificates

Status: mathematical/source audit; no new candidate, model, DP, optimizer, or certificate screening has been executed. The B49 proposal construction is the existing PR7651 method, with an existing weaker cell in PR7672. This document does not claim a new optimization method.

## 1. Fixed object and action order

Fix the stored finite DAG, masks, edge order, true terminal rewards, H49, Q147, original B row beta0, and every nonhead word. The six actions in the original program are STOP=0, WAIT=1, READ=2, REPAIR=3, SUBMIT0=4, SUBMIT1=5. All three terminal actions are legal in the decision nodes accepted by the old B49 core.

The source has no B49 feedback into features, H, transitions, legal masks, fees, or oracle rewards. This is a source-specific statement about the frozen own-law path, not a claim about arbitrary neural belief-state models.

For a node let m be the maximum *legal* continuation score, or minus infinity if none is legal. Let u be the stored true reward of action5, so actions4/5 have rewards -u/u and STOP has reward0. The real-arithmetic idealization is

z = h beta,
s = tanh(clip(z,-700,700)/2),
terminal scores = (0,-s,s).

It is useful for reasoning but is not the literal binary64 program. The literal program evaluates exp, reciprocal, multiplication and subtraction in their original separate operations.

## 2. Real-arithmetic class conditions, including ties

An old continuation winner has m>0: at m=0 the earlier STOP would win. Its action among 1,2,3 is unchanged when Q and masks are unchanged.

- For 0<m<1, preserving that continuation requires |s'|<=m. Equality is permitted because every continuation index precedes4/5.
- For m>=1, every bounded terminal pair is unable to displace the continuation; equality at1 still loses to its earlier index.
- To force submit direction sigma in {-1,+1}, the desired terminal score must satisfy sigma*s' > max(0,m). Equality loses to STOP or a continuation.
- For nonzero u, achieving the optimal true terminal payoff requires sigma=sign(u). For u=0, no submit direction has a payoff advantage; a direction used by the proposal is an additional choice, not a required oracle label.

For 0<=m<1 define T(m)=log(1+m)-log(1-m). Within the unclipped inverse range the conditions become

|h beta'| <= T(m)                           (continuation),
sigma*h beta' > T(max(0,m))                (forced submit).

For a generic real m extremely close to1, clipping must also be respected: the requested score must lie below tanh(350). For a stored finite binary64 m<1, the largest possible m is 1-2^-53, so the ideal T(m)<=log(2^54-1)<54<700. This elementary bound says only that the *ideal real inverse* is not outside the clipping interval. It does not certify the implementation of exp/log or the separately rounded terminal words.

The original constructor treats a supposed old terminal with m>=1 as an input contradiction and an old continuation with m<=0 as a STOP-tie contradiction. All five saved runs completed system construction and reached the solver; neither contradiction was their observed failure.

## 3. Literal SIGN and the strong/weak cells differ

The original SIGN intervention exchanges two existing F64 terminal words according to the oracle direction. It preserves the maximum of that pair, each continuation action, and STOP as its own class. It does not solve for one shared beta.

The strong B49 core requires the new action to remain terminal exactly where the old action was terminal, while each old continuation remains the same continuation. It allows STOP to become a payoff-optimal submit and requires every old terminal to attain maximum true terminal reward. It constrains all states of all32 old worlds. These are stronger terminal-payoff requirements and a coarser STOP class than literal SIGN.

The weak prior safe-cell already allows other wrong terminals to keep their old direction, selects one occupied wrong-submit target and its exact-H class, and protects old correct terminals and continuations. A failed solve of one such cell would not establish infeasibility of the whole union of safe policies.

If all old positive-support reachable continuations are unchanged and old reachable terminals stay terminal, no new node becomes reachable, by induction on path length. Occupancy and fees are unchanged. If each reached terminal's true reward weakly increases, every exact stored-DAG value weakly increases by reverse-topological induction. Checking all nodes, as the old implementation did, is a simpler stronger sufficient test.

If a future reduction checks only reached states, use positive-edge graph reachability, not merely a recorded floating occupancy >0: a product of positive stored probabilities may underflow. No such reduction is part of the current plan.

For ordered binary64 DP, with the same finite inputs and operation order, nonnegative edge weights, and no NaNs/overflow, each sub/multiply/add operation is monotone in the descendant values. This supports weak value monotonicity under those premises; a positive exact gain may still round to zero. Graph row sums need not be exactly1 for this monotonicity argument. None of these conclusions is a market-return or fresh-generalization claim.

## 4. What the old halfspaces actually mean

Write delta=beta'-beta0. Each saved row has

a_i = sign_i*h_i,
b_i = ceil_F64(recorded_lower_i - sign_i * exact_dot(h_i,beta0)),

and the proxy is A delta >= b. The original fixed positive margin is the represented value of1e-8:

- continuation lower magnitude uses T(m)-min(margin,T(m)/2);
- forced terminal lower magnitude uses T(max(0,m))+margin.

Here T is computed by two host math.log1p calls. Exact anchor arithmetic and an outward F64 conversion preserve the recorded affine proxy inequality. They do not prove that log1p is an exact inverse of the actual strict-score program, nor that the proxy is a necessary condition for every good F64 policy.

The actual code therefore labels affine_proxy_feasibility_implies_f64_policy=false and admits candidates only after serialization, protected-word checks, the exact represented ball, original strict score readout, policy gates and value/occupancy/fee gates. No such candidate gate ran in the five abstained trials.

A proxy certificate can rule out the old margin cell. It must not silently rule out literal SIGN, a margin-free class, a weak union of safe directions, or all B49 edits.

## 5. Exact Farkas and radius certificates on this fixed proxy

For any exactly represented nonnegative vector lambda, define

w=A^T lambda, alpha=b^T lambda.

Every proxy-feasible delta obeys w^T delta>=alpha.

- If w=0 and alpha>0, the proxy has no real feasible point. This is an exact Farkas certificate.
- If alpha>0 and w is nonzero, Cauchy--Schwarz gives ||delta|| >= alpha/||w||.
- Consequently alpha^2 > R0^2*||w||^2 excludes the entire closed original ball R0^2=||Q0||^2/4 from that proxy.
- Equality does not exclude the boundary. alpha<=0 supplies no positive lower bound through this argument.
- These are exact rational tests of saved binary64 inputs; no square root or floating comparison is required.

Single-row witnesses use lambda=e_i. Their positive necessary radius is max(0,b_i)/||a_i||. Every authentic H row has a bias1, so these rows are nonzero.

If two rows use the same H words and opposite signs, lambda=e_i+e_j gives w=0 exactly. A positive b_i+b_j is a support2 Farkas certificate. For each exact-H group, it suffices for this pair family to compare the largest b in each sign, breaking ties by original row index. Original row words and their SHA remain part of the witness, including signed zeros; the rational proof treats both zeros as zero.

This is a predetermined small witness family. No Farkas contradiction or strict ball-exclusion witness found means only NO_EXCLUSION_IN_THIS_FAMILY. A valid single-row necessary radius bound can still be reported below or at R0. It proves neither feasibility nor absence of a more general Farkas/radius witness. The old numerical trace lacks the multiplier vector, so its dual scalar cannot be substituted for lambda.

## 6. When a conflict can be stronger than a margin failure

A special same-H contradiction has a direct semantic proof: suppose two old terminal states have identical H words under the same deterministic score arithmetic, nonzero opposite true payoff preferences, and the specification requires both to attain optimal terminal payoff. One state requires action4 and the other action5. The shared B head produces the same terminal score pair for both. Because STOP is legal and earlier, each desired nonzero-reward submit must beat STOP; the same antisymmetric pair cannot support both opposite winners. This rules out that *all-terminal oracle specification*, independently of the hard margin and of the ball.

To report this stronger statement, authenticate the two states' H words, masks, old terminal class and nonzero true rewards, and the fixed score arithmetic. A CORRECT_TERMINAL label alone is insufficient: the old constructor can choose an arbitrary old direction when true reward is zero. Opposite proxy rows involving such a zero-truth choice, a continuation slab, or margin padding do not automatically prove an oracle-direction impossibility.

Another immediate bound is m>=1: no bounded terminal pair can beat the earlier continuation. It would exclude a forced terminal request, but it was not observed as the cause in the five saved trials.

## 7. Counterexamples to overinterpretation (hand derivations only)

### Hard margin can eliminate an otherwise valid shared direction flip

Take two states with the same scalar observable h=1. Let their ideal inverse continuation thresholds be T and T+epsilon, where 0<epsilon<2*margin and T>margin. The first state should terminate, the second should continue. An old logit -(T+epsilon/2) and a new logit +(T+epsilon/2) preserve those classes and flip the terminal direction in exact real arithmetic.

The old proxy instead requires new z>=T+margin for the terminal and new z<=T+epsilon-margin for the continuation. These are inconsistent. Thus excluding this padded proxy does not exclude the desired class-preserving terminal flip. This is a hand-constructed real example, not an observed fit53 case or a F64 guarantee.

### Lack of identical-H conflicts does not imply linear realizability

Embed the following three rows in H49, using one active coordinate and the constant bias:
h_minus=(-1,1), h_zero=(0,1), h_plus=(1,1).
Require the two outer rows to have positive logit at least epsilon and the middle to have negative logit at most -epsilon, with epsilon>0. The oriented rows h_minus, h_plus, -h_zero have nonnegative weights(1,1,2) whose sum is0 and RHS sum4epsilon>0. This is a support3 Farkas contradiction with no repeated H.

The proposed support1/2 screen will not be a complete test for such higher-support obstructions. It deliberately does not reproduce the active-set solve.

## 8. F64 scope that must remain explicit

The actual sigmoid has rounding plateaus, and its nonlinearity has a source-specific approximation. A real logit sign or an atanh threshold is not automatically an exact statement about its F64 terminal words. A later universally safe affine B49 cell would need both:

1. a certified enclosure of the original 49-term product/reduction over the declared beta domain; and
2. a valid enclosure/monotonicity argument for the original clipped exp/reciprocal/separate terminal arithmetic.

The existing fixed-B Q147 enclosure holds terminal scores fixed and cannot simply be reused for a varying B row. Parity on retained points is not a global error theorem. No such new global enclosure is claimed here.

An actual serialized candidate could instead be admitted by the existing original strict-score and full-DAG gates, with all computation counted. This audit does not produce or evaluate that candidate.
