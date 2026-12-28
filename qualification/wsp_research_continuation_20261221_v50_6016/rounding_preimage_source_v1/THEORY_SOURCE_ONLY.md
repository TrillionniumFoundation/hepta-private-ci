# Exact rounding preimages for one fixed-H48 Q coordinate

Status: new derivation; no new model, native, numerical or training execution. The independent old33/Q56 experiment with at most 28 queries is unchanged.

The bound literal kernel computes x0=+0; pi=RN64(wi*hi); x(i+1)=RN64(xi+pi), i=0..47; q=RN64(x48+b). Each operation rounds separately, with no FMA or reduction reassociation. H48, the other weights, legal masks and fixed STOP/Call/Put words remain bound. A single binary32 weight is lifted exactly to binary64. Numeric comparisons identify both zeros; storage still preserves their distinct words. The current negative weight family does not cross zero.

## Rounding lemma

Let prev(t) and next(t) denote adjacent distinct finite binary64 numeric values. Let m(t)=(prev(t)+t)/2, computed exactly. For a finite interior threshold t,

RN64(z)>=t iff z>=m(t) when t has even significand parity, and z>m(t) when t has odd parity.

Proof: the boundary between adjacent representable values is their exact midpoint; ties select the even value. Monotonicity extends the boundary to the entire half-line. At powers of two the two gaps differ, so use actual neighbours. Around zero the rounding cell is [-2^-1075,+2^-1075], both endpoints included. Strict comparison q>c is equivalent to q>=next(c).

## Reverse a fixed addition

Define ceil64(d,closed) as the least binary64 numeric y with y>=d for a closed cut, or y>d for an open cut. Then

RN64(y+c)>=t iff y>=ceil64(m(t)-c,even(t)).

Midpoint, subtraction and projection must use exact integers/rationals. An ordinary float subtraction can round away the open/closed boundary.

## Reverse the variable term

For coordinate j<48, compute the fixed prefix a=xj and fixed later products. Starting from q>=t, reverse the bias addition, then p47 through p(j+1), then the prefix addition a. This yields a threshold tp with q(w)>=t iff RN64(w*hj)>=tp. Put d=m(tp). For hj>0 divide the exact cut by hj; for hj<0 reverse its direction; for hj=0 compare numeric zero with tp. The quotient must remain rational: a tiny hj may make it exceed binary64 range while an exact comparison against the weight domain is still easy. For a variable bias reverse just the final addition, without inventing a bias multiplication.

Each step is an equivalence. Their composition gives the complete inverse image of the score inequality within the declared finite weight domain, without derivatives or fitting.

## First-legal actions and exact rank projection

If the variable action a is illegal, or is the only legal action, the policy is constant. Otherwise let b be the first maximum among the other legal fixed scores, with value c. The target wins iff q>=c when a<b, or q>c when a>b. If it loses, the chosen action is exactly b. For a fixed allowed set S, membership of both a and b gives the whole domain; neither gives the empty set; only a gives its winning half-interval; only b gives that half-interval's complement. Intersect across states.

This is necessary and sufficient for the fixed allowed action sets. If those sets are only sufficient Bellman conditions, exact inversion does not turn them into necessary value conditions. Applied to necessary outer action sets, it supplies a necessary parameter interval; nonempty does not prove value feasibility. The real feasible set may still be disconnected.

Compute the other two Q scores from the current parent words using the same literal sequence. Previously stored NumPy Q1/Q2/Q3 are not a substitute unless independently word-equal. STOP/Call/Put and H are copied from bound originals; no body recomputation is implied.

The current family ranks [1134692051,1134696389] contain 4339 values, words bbddf92c through bbdde83a. They share a negative binary32 binade with step delta=2^-31. For the least value w0 at rank r0, w(r)=w0+(r-r0)*delta. For w>=z, the minimum offset is ceil((z-w0)/delta); for w>z it is floor((z-w0)/delta)+1. Upper closed/open cuts use floor and ceil-1. Evaluate with integer quotient/remainder, intersect with [0,4338], and declare empty if lower exceeds upper. No parameter search or model query is needed for this projection. General multi-binade projection is outside this first implementation contract.

## Range, operation budget and qualification

Bind |H|<=1 and |weight|,|bias|<=2^500 as in the original kernel. For a simple internal-range proof, this new implementation also checks |fixed STOP/Call/Put|<=2^500. The latter is an additional prerequisite, not an already measured result. A conservative score bound is 2^507. Reverse at most 49 additions; all thresholds, midpoints and differences remain within (-2^510,2^510), well inside finite binary64. Each operation must still enforce the declared range and integer-bit cap. Final finite scores alone are insufficient.

Computing fixed competitors, the prefix and suffix is new numerical work. A conservative per-state bound is 144 software exactly rounded products, 147 software exactly rounded additions, up to 49 inverse-addition projections, one inverse-product cut and one binary32 grid projection. Report actual counts, including any cache savings. Big-integer work, input binding, complete gzip probes and native validation all count toward total cost. No speed advantage is claimed before measuring it; Python rationals may cost more than one vectorized native query.

Qualification has three independent parts: (1) proof and implementation review covering parity, signs, powers of two, subnormals, zero, strict ties and negative H; (2) comparison with the independent at-most-28-query algorithm's complete interval, without feeding that result to this compiler; (3) full-checkpoint native probes at the compiled endpoints and adjacent in-domain boundary points, at most four distinct ranks. Repeated ranks are called only once. For an empty inner interval retain the conflicting state bounds; do not call it value infeasibility.

Boundary probes alone cannot prove the full interval; that relies on the equivalence proof and checked numerical premises. Any native disagreement fails qualification, with no threshold adjustment to chase results. Retain failed/unknown intents and outputs without changed-key replay.

## Agent-facing use

An Agent can translate an identified state/action error into a score inequality, invert the exact machine circuit, intersect with Bellman action bounds and the original trust domain, and propose a weight word. Candidate selection, such as minimum word distance or minimum norm, requires its own frozen objective; this derivation only outputs constraints. State representation, First-Passage/Reset, coupled Belief channels and end-to-end global NDU still require separate proofs and experiments.
