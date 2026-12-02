# Independent convex-hull certificate and a conditional terminal corollary

All H coordinates and posterior labels refer to the immutable original 128-world capsule. Every finite F64 word is interpreted as its exact real dyadic value. This audit neither runs a numerical solver nor imports the scientific LP implementation.

For each of the 50 original supported rows s, authenticate its world, state, global label ordinal, posterior and 49 hidden words. Let y_s be +1 for stored posterior above one half, -1 below one half. Recover the original exact rational lambda_s from the existing certificate without changing any coefficient or support term.

Verify lambda_s > 0, sum lambda_s = 1 and all 49 identities sum lambda_s y_s H_s = 0. If any vector w had y_s H_s dot w > 0 at every supported state, the lambda-weighted sum would be strictly positive, contradicting its exact value zero. This excludes every unrestricted real affine strict separator on the archived cohort, independently of the LP status.

The last H coordinate is exactly 1. Thus the positive and negative label masses both equal one half. Separately summing twice the positive and negative weighted feature coordinates produces the same point in the two label convex hulls. This is an independent geometric form of the certificate, reconstructed from the original arrays.

## Fixed-support terminal relocation, decided before this audit

The Belief obstruction alone does not establish a full-policy obstruction: continuation can compensate for a terminal direction at a state with legal continuation actions.

Read every original archived state exactly once. Index terminal-only states by all 49 exact F64 words and y. Signed zero is preserved. For each of the 50 fixed supported states, choose the lexicographically first terminal-only state with identical words and the same label, if one exists. Do not drop unmatched terms, change multipliers, choose near matches, solve another LP, or optimize the witness. If any term has no match, the terminal corollary is NOT established.

If all 50 match, the same exact certificate applies on those terminal-only states. Check their actual stored terminal payoff contract: legal set exactly {STOP=0, negative-posterior channel=4, positive-posterior channel=5}; STOP payoff zero, action4 payoff the exact negative of action5, and action5 payoff m_s has sign y and nonzero magnitude. Thus the ordered payoffs are (0, -m_s, +m_s). No posterior-to-payoff identity is assumed instead of this check.

For the real ideal terminal readout family with scores (0, -f(H dot w), +f(H dot w)), where f is odd, strictly increasing and f(0)=0, and least-action-index tie breaking, all-state optimality requires y_s H_s dot w > 0 on every selected terminal-only state. At a nonpositive signed margin, a zero logit chooses STOP and loses |m_s|; an opposite sign chooses the wrong terminal direction and loses 2|m_s|. Therefore the exact certificate would imply worst-state terminal optimality loss at least min_s |m_s| > 0 for this family.

This corollary is conditional on the full relocation and payoff checks and this particular real ideal readout/tie contract. It does not certify a root expected loss, all arbitrary decoders, finite-width nonlinear readouts, a native F64 sigmoid/composition implementation, arbitrary confidence-gauge zero handling, future data, or profitability. A failed relocation is an inconclusive transfer, not evidence of terminal separability.

No Bellman DP is needed: at terminal-only states the maximum of the three stored terminal payoffs is exact. No checkpoint is emitted. Exact certificate arithmetic is measured and reported separately from zero neural backend invocations.
