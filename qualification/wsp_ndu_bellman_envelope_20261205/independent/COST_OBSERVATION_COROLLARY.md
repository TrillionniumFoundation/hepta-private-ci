# A certified cost-observation limitation, independent of weight capacity

## Exact source and scope

This consequence uses the first lexicographic cost conflict in the independently verified TRAIN64 Bellman certificate. The parent audit is SHA256 `a16b1c1531d39c02b76d9f149b49ffa9a16374b9634eaa9733f32bf3de7a701e`: 64 worlds, 29,215 native States, all 199,931 finite cost contexts, with 6,391,045 checks using an independent IEEE bit decoder and greedy simplex algorithm. No additional model forward, policy dynamic program, gradient, sample or parameter edit is used here.

The witness is world ordinal 3, native State 6, state SHA256 `0d24fe274b9d64987b8befe3f3c2e55c2c39b504e013489f1daf2601047c0918`. Its two costs are 0 and 569083167 / 2^32, approximately 0.13250000006519258. The native State and the policy's existing features are identical at both contexts. The additional NDU cost is not the native State.charges feature. This is the fixed research contract, not an assertion that an arbitrary trading policy has the same observations.

Partition the six action indices by their actual semantics. The continuation set is A={WAIT1, READ2, REPAIR3}; the complementary terminal set is {STOP0, SUBMIT0=4, SUBMIT1=5}. Only legal actions participate; action 3 is illegal at this witness. Neither endpoint label is identified with an authenticated financial Call or Put contract.

## A quantitative obstruction

Let Q_i*(a) be the best attainable value after taking first action a at cost context i, allowing the enriched world/State/cost policy for all later actions. The verified Bellman action bounds enclose this value for every consistent physical law covered by the fixed probability intervals.

At cost 0, a continuation action has lower value L_0, and every terminal action has upper value at most M_0. The exact positive difference d_0=L_0-M_0 is approximately 0.007319800291424245. At the second cost, a terminal action has lower value L_1 and every continuation has upper value at most M_1. The exact positive difference d_1=L_1-M_1 is approximately 0.0006284819731234104. Both numbers are computed from full exact fractions; the displayed decimals are not used to prove signs.

Any policy whose first-action distribution is identical at these two costs has the same continuation probability p. Even if it is granted optimal cost-aware continuation after this first action, its two regrets relative to the enriched optimum satisfy

R_0 >= (1-p) d_0, and R_1 >= p d_1.

For example, at context 0 each action outside A loses at least d_0: the true optimal value is at least L_0, whereas even an optimal later policy after a terminal action has value at most M_0. The context-1 argument uses A instead. This holds for any single covered law, so it does not require independent old/new or cross-context probability choices.

The two affine lower bounds cross at p*=d_0/(d_0+d_1). For p<=p*, the first is at least d_0 d_1/(d_0+d_1); for p>=p*, the second is at least that amount. Consequently

max(R_0,R_1) >= d_0 d_1/(d_0+d_1) > 0.0005787870104390957.

This applies even to randomized, cost-independent first actions. For a deterministic policy, p is either 0 or 1, giving the stronger bound

max(R_0,R_1) >= min(d_0,d_1) > 0.0006284819731234103.

The crossing probability minimizes these two proven lower bounds. It is not claimed to be an optimal policy for the actual environment. Both lower bounds concern simultaneous performance at the two contexts; they are not an average root loss or a market-return estimate.

## Consequence for Weight-Space Programming

Changing weights cannot make a memoryless function of identical inputs choose different cost-conditioned actions. This obstruction therefore applies to any deterministic neural network with the same cost-blind observations, not merely the 147-coordinate Q edit budget. A stochastic network has the randomized limitation if its action distribution cannot depend on the missing cost either. A recurrent policy with additional informative history, or an input contract that exposes the accumulated cost, is outside this restricted class.

This does not prevent useful safe edits, and it does not prove that current C=0 roots cannot be improved. It explains why an Agent seeking optimal NDU decisions across cost contexts must inspect the observation contract before trying more gradient steps or larger weight changes. Exposing a cost coordinate or using an external cost-aware value controller requires its own implementation and qualification; this certificate does not deploy such a change or certify its future performance.
