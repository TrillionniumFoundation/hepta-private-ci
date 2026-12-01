# A complete roundoff cover of two fixed Q147 interpolation families

## Family and scope

The only varying parameters are the three continuation readouts, 147 stored binary64 coordinates. The initial network, its captured hidden vectors h in [-1,1]^49 (last coordinate one), and its unchanged terminal score words are fixed. For every alpha in [0,1], define qhat_j(alpha)=RN(q0_j+alpha(q1_j-q0_j)), where the expression inside RN is exact. We cover both existing endpoint directions, EDIT and GD128_FULL, without selecting a new direction. A successful cover therefore includes every nonnegative binary64 alpha word from +0 through 1. It does not cover arbitrary affine evaluation orders or changed hidden features.

The original actual KEEP action map is the baseline. The gain gate is the already frozen equal-world root mean of 2^-20, together with nonnegative value difference at every enumerated state. This is an old-development-cohort statement, not a fresh generalization result.

## Uniform output error

Let u=2^-53, eta=2^-1074 and M_j=max(|q0_j|,|q1_j|). Correct nearest rounding with gradual underflow gives |qhat_j-q_j| <= u*M_j+eta. Every stored endpoint coefficient has magnitude at most 10^6. Hidden magnitudes are at most one. Thus all partial products/sums are far from overflow.

The pinned head uses 49 separately materialized products and 49 or fewer additions, including the reduction identity; use a conservative 100-operation bound. Define gamma_100=100u/(1-100u). An absolute error bound between the executed F64 head score and the exact affine score is

E_exact = sum_j(u*M_j+eta) + gamma_100 * sum_j(M_j+u*M_j+eta) + 100*eta/(1-100u).

The first term accounts for parameter rounding. The second is the standard accumulation of relative operation errors on the already rounded parameters; it is bounded by expansion of at most 100 factors (1+delta), |delta|<=u. Each additive underflow error is amplified by at most 1/(1-100u), giving the last term. Round this entire exact rational upward to the next power of two, E. No measured error is used to choose E. The exact numerator/denominator and the outward dyadic bound are retained for every head/direction.

The error for the unchanged archived terminal score is zero in this captured-forward contract. The previous pinned line study independently re-executed all three archived Q heads and matched 533,304 F64 output words before any policy scan; that execution is not repeated here.

## All possible winner actions

For exact affine score f_a(alpha) and its analytic bound E_a, an actually selected action a must satisfy f_a(alpha)+E_a >= f_b(alpha)-E_b for every other legal action b. Each inequality is a closed affine half-interval. Their intersection is one closed interval or the empty set. This necessary condition deliberately permits actions that the actual rounded program cannot select.

The best fixed terminal/STOP constant can replace the other constant lines because their values and the lowest-index tie order never change. Cross-head ties remain included in the possible-action set. Form an exact global partition at every interval endpoint, retaining singleton points and open intervals separately. These cells cover the entire closed real interval [0,1], so they also cover all binary64 alpha values without enumerating them.

## Optimistic dynamic programming

For each cell, let A_s be the set of possible actions at state s. The actual rounded policy is contained in A_s at every state. Allowing independent choices at different states is a relaxation of the one-common-alpha network family. On the finite one-tick DAG, compute U(s) as the largest action value over A_s.

For the raw represented law, each continuation is sum p*(U(next)-stored_fee). All edge probabilities are nonnegative; stochastic normalization is not required for this finite monotonicity argument. Terminal payoffs are exact stored graph words. Therefore every actual rounded candidate value is at most U(s).

For the separately certified row-normalized law, take each edge probability band [p_lo,p_hi] and endpoint posterior band from the pinned native normalized kernel. A continuation upper term is p_hi*r when r=U(next)-fee >= 0, and p_lo*r when r<0. Because p>=0 and the true next value is at most U(next), this is an upper bound even if different bands cannot attain their extrema jointly. Terminal upper rewards are 1-2*posterior_lo for SUBMIT0 and 2*posterior_hi-1 for SUBMIT1. Stored fee words remain unchanged and stay inside each probability-weighted term.

Compare U to the exact raw KEEP value or the certified normalized KEEP lower bound. If U(s)<V_KEEP_lower(s) at even one state, every candidate in this cell violates all-state noninferiority. If the mean of root upper differences is strictly below 2^-20, every candidate in the cell misses the fixed gain gate. Otherwise mark UNRESOLVED. Neither a narrow interval nor an inconclusive bound is called a proof of exclusion.

Every action-set event is recomputed in reverse tick order over all graph ancestors and independently verified by a complete memoized recursive optimistic DP in each affected world, for both laws, with exact rational equality. Complete input T/C, baseline score words, history summaries, graph edge roles/probabilities/targets/fees and baseline output fields are independently bound over all 128 worlds. Other candidate output arms are framed and skipped because this proof does not use them.

## Limits

The normalized law normalizes stored physical rows while keeping the original executed policy-feature program fixed, as in the parent normalized-kernel contract. It is not a test of recomputing hidden features from normalized tables. The result covers only the two existing one-dimensional interpolation families and the declared positive-gain gate. It is not an impossibility result for other directions, multi-parameter repairs, body changes, training, unseen worlds, continuous physical models, global NDU utilities, or actual market returns. No checkpoint is promoted by this proof.
