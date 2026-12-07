# TRAIN64: finite decision optimum, fixed-B restriction and affine realization

All claims below concern the frozen, normalized benchmark reference model and actual finite native state graphs, not an authenticated market. The 64 inputs are the original training schedules. No observed fresh64 response is an input to construction.

## 1. Three distinct feasible sets

At a complete native state s, the unrestricted finite decision problem can choose any legal action: abstain, wait, read, repair, submit label 0 or submit label 1. The terminal expected rewards are 0, 1-2p_ref(s), and 2p_ref(s)-1. The next-state distribution and exact represented fees are supplied by the separately qualified reference-law graph.

The real trained network has one Belief output and three continuation outputs. Let t_B(s) be the highest native terminal score among the legal actions {0,4,5}, breaking ties by lowest index. With this Belief and encoder frozen, no continuation-head edit can make a different terminal action win. Consequently restrict the oracle action set to t_B(s) and legal actions in {1,2,3}. Every policy realizable by a Q-only edit lies in this restricted finite policy class. The optimal restricted value is at most the unrestricted optimal value; their difference isolates a limitation which continuation-head weights alone cannot remove. It is a conditional comparison of classes, not a claim that the unrestricted oracle is available to the deployed policy.

Within the restricted class, assign one desired action to every original state by backward interval dynamic programming. The native graph is acyclic in strictly increasing tick. For an action with probability bounds l<=p<=u and sum p=1, minimize or maximize its affine expectation over that simplex-box. A greedy fill of the remaining probability mass in sorted value order computes the exact extrema. Independent interval endpoints for child values give valid lower and upper value bounds. The maximum over legal action bounds encloses the actual optimal value. Choose the action with greatest lower bound, then lowest action index; separately evaluate its complete policy and retain any ambiguity. Do not call a numerical interval midpoint an exact Bellman optimum.

The resulting finite action map need not be realizable by a three-row affine continuation head over a fixed 48-vector. An optimal value oracle, an action map, and a realizable weight edit are separate objects.

The greatest-lower-bound map is called the selected interval policy, not the exact optimal policy when action intervals overlap. The free-minus-restricted optimal-value gap is itself an interval: free lower minus restricted upper through free upper minus restricted lower.

## 2. Exact affine target system

Let h_s be the 48 serialized native hidden F64 words followed by an exact 1. Each word is interpreted as a binary rational. Let theta_a be the original 49 coefficients for a in {1,2,3}; z_a is its displacement. All other 4,177 network words and all physical/non-network fields remain fixed.

For a desired continuation d, require each other legal continuation j to satisfy

    (theta_j+z_j)·h_s - (theta_d+z_d)·h_s <= -delta,

and require its score to exceed the fixed native terminal-winner score by delta. For desired terminal t_B(s), require every legal continuation score to lie below that fixed native terminal score by delta. The frozen order among terminal scores is handled by the native tie rule; the system does not pretend that Q edits can change it.

Use delta=2^-20. With z in R^147 and epigraph u in R^147, the fixed class includes -16<=z<=16, 0<=u<=16, z<=u, -z<=u and sum(u)<=128. Write all action and epigraph/budget rows as Mx<=b for x=(z,u). F64 solver arithmetic only proposes candidates or multipliers. The certificate checks actual serialized words and exact rational right-hand sides.

## 3. A residual-corrected infeasibility certificate

For any serialized nonnegative multiplier vector y, define s=M^T y and

    K = -b^T y - 16 sum_j |s_z,j| + 16 sum_j min(0,s_u,j).

The last two terms are exactly the minimum of s^T x over the coordinate box. If Mx<=b held, then s^T x<=b^T y, contradicting K>0. Therefore a positive exact K proves this fixed bounded affine/margin class cannot realize the complete target map. Approximate stationarity is charged for, not discarded. It does not prove that an unrestricted network, a different encoder, a smaller margin, a different action map, or an unbounded head is impossible.

The minimax proposal introduces t>=0 only into action rows: M_action x-t<=b_action; auxiliary rows remain unchanged. Minimize t once. Its returned dual proposes y. If S is the sum of action-row multipliers and S>0, the same exact reasoning gives t>=K/S. This can certify a positive unavoidable worst action-margin violation. A solver status alone is never accepted as that proof.

The certified class interprets native hidden F64 words as exact real coefficients and uses exact affine dot products with fixed native terminal thresholds. Native floating-point dot-product rounding is a separate behavior. A positive certificate for the stated margin class does not by itself prove that every possible native F64 parameter program has the same impossibility; an additional uniform rounding bound would be required for that stronger statement.

If the first minimax proposal finds no positive certificate and has t<=1e-9, one predeclared minimum-L1 candidate LP may use the doubled internal margin 2delta. Its serialized candidate must pass every final delta inequality exactly. Any internal-margin violations remain visible. No larger budget, reduced margin or selected subset is substituted after observing failure.

## 4. Sunk-cost invariance has a floating-point qualification

In the ideal-real linear future-utility problem, two otherwise identical causal states differing only in already paid charges have the same future optimum. The existing 85-input encoder nevertheless includes charges as public feature 3, so the neural action can depend on this sunk cost.

The actual native fee is computed as the represented F64 successor charge minus the represented F64 current charge. Small rounding differences can therefore depend on the starting charge. We group states by every field except charges, require the same legal actions, branch probabilities, endpoint bounds and child equivalence classes, and bound each class's fee spread exactly. A reverse-tick maximum of per-edge fee spread plus the child bound encloses future return variation caused solely by these rounding differences. Neural action changes and teacher gaps are reported with that bound; literal machine-word invariance is not asserted.

This linear-objective diagnostic does not authorize removing accumulated costs from clipped NDU. In that objective the total-cost state may change rankings even in exact arithmetic.
