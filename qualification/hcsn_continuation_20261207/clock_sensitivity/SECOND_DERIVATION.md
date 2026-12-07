# Positive second-degree propagation: development candidate

`second64` retains the bounded feedback, symmetric physical refractory
release, T2 half-time predictor, and paired-rate calculation. It uses the
second-degree positive factor for full active propagation as well:

    T2(P) = (I + P^2)/2 = I + delta A + delta^2 A^2/2,
    P = I + delta A, delta Lambda <= 1.

This convex combination preserves positivity, total mass with the absorbing
event state, and ideal-arithmetic L1 nonexpansion. Its fixed-generator local
truncation error is at most `exp(z) z^3/6` times input mass, where
`z=delta ||A||_1`. The nonlinear/delay composition remains conditionally
second order, with the same aligned-interval assumptions as the midpoint
derivation. Its larger local error coefficient may damage task accuracy;
formal order or positivity alone is not a pass criterion.

Each full clock step costs `2 n_half + 2 n_full` sparse applications with
the existing globally admitted ceiling counts. HCSN uses 4 applications at
h=.025; the quadratic-force arms use 12. Both half/full transitions retain
their actual-rate and nonnegative-diagonal checks. The tanh control remains
unchanged from the preceding midpoint profiles.

This is a distinct development candidate, after the measured T3 and paired
T3 cost results. The same cached train/validation data, all nine arms and
32-head budget are used. Every view must satisfy the original retention
gate; an average gain cannot compensate for amplitude or ID regression.
The ordinary double-step control also receives the paired-rate optimization
in a separate attribution diagnostic, with its original solver and head.
No confirmation population is accessed before method and head seals.
