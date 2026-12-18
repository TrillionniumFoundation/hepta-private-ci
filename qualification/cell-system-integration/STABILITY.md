# State continuity, boundedness, and conditional error bounds

This note concerns the exact radial L1 normalization used by
`../cell_biomimetic_kernel/vector_state_q24.hepta`. It does not prove task
improvement, production activation, or recursive self-improvement.

## 1. Fixed semantics

Let Q = 2^24. In real units the admitted eligibility state satisfies
||e||_1 <= E = 4. With a frozen common input g = drive * activation and
decay lambda in [0, 1], the ideal continuous transition is

    F(e) = R_E(lambda e + g),
    R_E(x) = x min(1, E / ||x||_1), with R_E(0) = 0.

This is radial normalization onto the L1 ball. It is not the Euclidean
projection onto that ball. The native implementation separately rounds the two
products to nearest-even integer units and truncates projected coordinates
toward zero. Every result remains in the admitted L1 ball.

The bound is a state-range invariant. It does not imply that two nearby states
become closer after each transition.

## 2. A sharp Lipschitz bound for the ideal radial map

For any x and y,

    ||R_E(x) - R_E(y)||_1 <= 2 ||x - y||_1.

Proof: assume a = ||x||_1 >= b = ||y||_1. Let alpha = min(1, E/a)
and beta = min(1, E/b), interpreting the zero case directly. Then

    ||alpha x - beta y||_1
    <= alpha ||x-y||_1 + (beta-alpha)b.

If both points are inside, the result is immediate. If both are outside, the
second term is E(a-b)/a <= alpha ||x-y||_1. If only x is outside, that term
is (1-E/a)b <= a-E <= a-b <= ||x-y||_1. This proves the bound.

The constant 2 cannot be reduced globally in dimension at least two:
x=(E,0), y=(E,epsilon) have input distance epsilon and output distance
2E epsilon/(E+epsilon), whose ratio tends to 2 as epsilon decreases.

Consequently, for fixed common g, F has the sufficient Lipschitz bound 2 lambda.
The condition lambda < 1 is insufficient for a contraction claim. The stronger
condition lambda < 1/2 is sufficient for this particular common L1 bound;
it is conservative and is not proposed as a mandatory learning hyperparameter.

## 3. Counterexample within the native production width domain

Use width 5, lambda=3/4, and the same drive/activation for both states:

    e_A = (2, 0, 0, 0, 0),
    e_B = (2, 1/64, 0, 0, 0),
    drive = (5/2, 0, 0, 0, 0),
    activation = (1, 0, 0, 0, 0).

Both prior states have L1 norm below 4. All values are exactly representable
in Q24 and lie in the admitted drive/activation ranges. The ideal raw states are
(4,0,...) and (4,3/256,...). Their normalized output distance is
24/1027, compared with input distance 1/64. The exact ideal gain is

    1536/1027 = approximately 1.4956 > 1.

The native diagnostic records both complete input/output frames and the integer
gain. This is a finite counterexample to unconditional contraction, not evidence
of unbounded divergence: both trajectories remain within the norm cap.

## 4. A conditional finite-precision error bound

Compare the native transition in real units with F on the same representable
state, lambda, drive, and activation. Each of the two nearest-even products has
coordinate error at most 1/(2Q), so the raw vector error is at most n/Q in L1.
The radial map multiplies that bound by at most two. Coordinatewise truncation
after projection contributes less than n/Q and is absent without projection.
Thus a conservative one-step bound is

    ||F_Q(e) - F(e)||_1 <= eta = 3n/Q.

For a common frozen input history, with q=2 lambda<1 and initial discrepancy
delta_0, the recursion implies

    delta_t <= q^t delta_0 + eta (1-q^t)/(1-q).

For varying decays, a common bound q >= 2 max_t lambda_t < 1 suffices. For
q>=1 the same recursion is only a finite-horizon upper bound; the state cap
separately implies delta_t <= 8 for two admitted states. Neither bound proves
that the eligibility trace is an unbiased gradient or that a policy improves.

If the drive or activation depends on the compared state, the common-input
assumption fails. A bound for that additional dependence, and for inter-Cell
feedback, must be included. Native arithmetic qualification alone supplies
neither of those bounds.

## 5. Version changes and decisions

For old/new transitions in a compatible state space, a valid model-change bound
epsilon and migration discrepancy delta_0 would instead give

    delta_(t+1) <= q delta_t + epsilon + eta.

The words "compatible state space" require evidence. Changing hidden dimension,
feature basis, cursor semantics, or state meaning does not permit an implicit
byte-for-byte state carry. A joint parameter bundle must either retain an
explicit compatible state contract or admit a documented reset/migration.

If each action score is K-Lipschitz in the compared state, a top-two score gap
greater than 2K delta_t preserves the selected action. Unknown K, missing input,
or insufficient gap cannot be resolved by an artifact digest alone.

## 6. Consequences for the implementation

Persist the exact bundle identity, state semantics, observation cursor, and
native source/machine identities together. Replay a committed transition under
its original identities. Bind a state change and its consumer result in the
owner transaction; do not let a state helper publish a competing acceptance fact.
An adopted parameter bundle must not silently reinterpret an old state.

The native adapter tests exact replay and bounded state continuity.
Those engineering properties are separate from contraction, policy efficacy,
and the statistical evidence required for multi-generation improvement.
