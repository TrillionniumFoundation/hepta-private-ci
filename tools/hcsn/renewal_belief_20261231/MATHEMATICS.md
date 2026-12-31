# Fixed B/R renewal construction and limits

Let B be the exact original 24-state bank. Let renewal state u=(j,m,s), with j,m in {0,...,7} and s in {+1,-1}. Set p_j=(17+2j)/32, r_m=2^(-m), and pi_u=1/128. The archived column-stochastic renewal matrix is

    T_R[u,v] = (1-r_v) 1[u=v] + pi_u r_v.

An episode renewal redraws reliability, clock, and sign. It can redraw the same sign. Every transition entry is positive and exactly representable in F32: its smallest value is 2^-14, while diagonal terms are finite dyadic sums. Emission E[x,u] is p_j when x=s and 1-p_j otherwise; hence every emission is at least 1/32. The exact full matrix is block diagonal diag(T_B,T_R), with original B initial mass and uniform R initial mass weighted by (1/2,1/2).

## Clock and common normalization

At the first observation, update initial state directly by its emission. For every later observation, predict within each branch and then multiply by its emission. If normalized branch posterior is b_c, branch evidence is z_c, and outer mass is w_c, use

    Z = w_B z_B + w_R z_R,
    w'_c = w_c z_c / Z.

The joint posterior is (w_B b_B, w_R b_R). It has total mass one; separately normalized branches are not added as two unit-mass blocks. The runtime keeps all entries in log form. Branch model identity, runtime identity, and observation cursor are bound in every checkpoint. A terminal sign readout uses the current posterior, with no transition and no additional observation.

For R, the archived full matrix implies the O(128) prediction

    predicted[u] = (1-r_u) b_R[u] + pi_u sum_v r_v b_R[v].

The independent short-string oracle constructs all 152 by 152 exact Fraction coefficients from the stored F32 words and performs the full matrix multiplication, avoiding reuse of this factorization.

## Predictive preservation has a precise scope

In exact arithmetic, let P_B(x_1:T) and P_R(x_1:T) be the sequence probabilities of the two branches. The fixed outer mixture gives

    P_BR(x_1:T) = (P_B(x_1:T) + P_R(x_1:T))/2 >= P_B(x_1:T)/2.

Thus cumulative prequential NLL obeys L_BR <= L_B + ln(2), for every finite observation string. This is a sequence-likelihood guarantee for the full mixture, not a claim that its NLL always improves, not a terminal classification guarantee, and not a bound on F64 roundoff. Its per-observation excess upper bound is ln(2)/T. The preserved B port also reproduces the actual original B recurrence; the qualifier checks bitwise agreement for its declared fixture.

## What remains unproved

The compiler defines a task-independent prior over renewal mechanisms, not an identified true process. A terminal sign decision can be wrong even when sequence likelihood improves. Sparse noisy observations may not distinguish a forced late change from a misleading suffix. The new shared-state mechanism addresses a specific modeling limitation but has no empirical quality result before confirmation. No theorem here guarantees every task-family gate, autonomous weight editing, or unbounded RSI progress. The full-state architecture has 152 states and requires fresh native admission before any HIA execution claim.

The next confirmation uses the same disclosed task families and preservation thresholds, disjoint seeds, and three predetermined looks. Its error allocation concerns this fixed trial only; it is not an unlimited adaptive-search confidence guarantee across every earlier or future candidate.

## State admission boundary

The zero-observation state is the exact canonical implementation genesis, including original B logs, renewal logs, and branch logs. A valid identity with a different zero-time mass is rejected. For later cursors, normalization and identity checks establish only a well-formed state; proving its causal ancestry requires the independent owner/journal protocol. The finite F64 qualifier does not turn arbitrary externally supplied positive-cursor state into authenticated history.
