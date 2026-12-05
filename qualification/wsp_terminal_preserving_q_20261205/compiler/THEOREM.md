# Terminal-preserving edits that preserve every additional cost

## Fixed semantics

The baseline is the true trained fit53 model `608e4f54…cb937`, on the original 64 TRAIN schedules and 29,215 native States. The environment is the fixed, separately normalized physical transition reference with the TRAIN-fitted decoder `776d8403…cb6b7`. It is not an authenticated market law. The encoder, Belief row, physics and all other non-Q fields remain unchanged.

The cost-only NDU profile has unit discount and realized payoff `clip(r-c-F,-1,1)`, where `r` is one of `-1,0,1`, `c>=0` is the extra cost coordinate, and `F>=0` is the sum of future edge fees. Its fee codec rounds each actual F64 fee to Q32 using nearest/ties-to-even; write `Q=2^32` for the cost encoding scale. Neither the extra cost coordinate nor its saturation enters native State, features, legality, transition probabilities or either policy's action selection. The native State.charges field is a different, fixed input feature.

The following argument first fixes one common admissible transition/endpoint law. The interval certificate must hold for every law enclosed by the qualified probability boxes. It never treats old and new outcomes as independent samples.

## A sufficient all-cost action certificate

Let the old policy be pi. At State s, consider an immediate legal SUBMIT action a in {4,5}. It incurs no further edge fee. If p is its probability of a correct endpoint decision, then for 0<=c<=2 its value is

`V_submit(s,c) = -1 + p(2-c)`.

This is affine in c. Every complete old-policy path has payoff

`clip(r-c-F,-1,1) = max(r-F-c,-1)`

because r<=1 and F,c>=0. Each path payoff is convex in c; expectation under the same fixed path law is convex. Therefore

`D(s,c,a) = V_submit(s,c) - V_pi(s,c)`

is concave on [0,2]. Both policies have value -1 at c=2 and for every c>=2. If a certified old-policy one-step advantage at c=0 has lower bound ell>=0, then every common law satisfies

`D(s,c,a) >= (1-c/2) ell >= 0`, for 0<=c<=2,

and D=0 beyond saturation. This proves every encoded Q32 cost as well as the real affine interpolation of the stated additive-fee model. It does not identify an arbitrary deployment's cost codec with that mathematical interpolation.

The old action pi(s) has one-step advantage exactly zero by identity at every c. Consequently define

`T(s) = {pi(s)} union {a in {4,5}: a is legal, lower A_NDU(s,0,a)>=0, and lower A_linear(s,a)>=0}`.

The separate linear condition is retained deliberately. The existing linear profile charges actual F64 fees, whereas NDU charges rounded Q32 fees. A clipping comparison that assumes identical future fees is insufficient to remove this condition, especially when the NDU lower bound is zero.

Any new deterministic policy choosing only actions in T(s) preserves both objectives at every native State, with NDU preservation for all extra costs. At a changed State the new action terminates immediately and the preceding theorem applies against the entire old-policy continuation. At an unchanged action, the one-step difference is zero and the remaining difference is an expectation of successor policy differences. Reverse induction over strictly increasing tick establishes the result. No finite sampled set of cost contexts replaces this proof.

If one fixed root target in T(s) has strictly positive lower advantages for both the linear objective and NDU at c=0, making it the root action yields a strictly positive lower mean gain across the 64 roots, at least the respective target lower bound divided by 64. Costs at saturation still have zero gain; this is not strict improvement at every cost.

## Why the action restriction is substantive

Suppose the old action immediately submits, with correct probability p>0, and a proposed continuation incurs at least f>0 on every first-step branch. For `c in [max(0,2-f),2)`, its realized payoff is already saturated at -1 regardless of later information. The old immediate decision has value `-1+p(2-c)>-1`. Such a change cannot preserve all costs. The terminal-preserving family excludes these changes, but does not claim to enumerate every possible all-cost-safe continuation.

## Parameter sufficient conditions

Keep only the original three Q rows and biases editable: 147 F64 coordinates. Let theta0 denote their original words and d the increment, with `||d||infinity<=16` and `||d||1<=128`, including biases. All other 4,177 network words and non-network fields stay byte-identical.

For each legal action b outside T(s), require its new score below that of the old native action pi(s). If at least one side is a Q score, use

`score_exact(pi(s)) - score_exact(b) >= delta + n_Q epsilon`,

where `delta=2^-20`, `epsilon=2^-35`, and n_Q counts editable Q scores on the two sides. With hidden vector h, augment it by a bias coordinate and put opponent-minus-winner coefficients in A. The exact displacement inequality is

`A_s,b d <= old_exact(pi(s)) - old_exact(b) - delta - n_Q epsilon`.

The numerical proposal uses 2 delta internally and RHS values rounded downward; the serialized candidate is reloaded and checked against the original delta contract. The fixed absolute bound below 17 applies to each editable Q parameter word, not to its 49-term affine output. The inherited epsilon uses the previously qualified multiplication-and-accumulation error bound for the unchanged source scorer and actual hidden words. Immutable terminal/STOP score pairs use actual `(score,-action_index)` order, not an invented positive margin.

At a prescribed root require the target to beat every legal opponent under the same rules. If every uncertified action lies below a safe old action, the final argmax must belong to T(s). The contract prevents new WAIT, READ, REPAIR or STOP actions while allowing the old such action to remain selected.

The 25-root menu is the already frozen prior target list, in its original exact order. Six READ targets are excluded by this declared family; nineteen SUBMIT targets receive one fixed proposal each. No target, budget, margin or rule is chosen using a new blind result. Only after the complete menu finishes may the first exact-qualified target be selected for one full native qualification. Native feedback does not authorize selecting a later proposal.

Infeasibility applies only to this sufficient score class, specified target and parameter budgets. A negative result does not rule out all weight edits, different encoders or Belief changes, wider all-cost action certificates, or different target policies.
