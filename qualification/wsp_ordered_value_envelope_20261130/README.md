# Ordered binary64 value enclosure

This is a mathematical bridge for a supplied, authenticated stored DAG. The source is the original evaluator at [def9674](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py), SHA-256 a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118. Its nonterminal value uses a sequence of subtraction, multiplication and addition over the stored outgoing edges. Zero-probability branches are skipped. The reference mathematics uses the exact real values represented by those same stored binary64 constants, without probability renormalization.

## One operation

Let u = 2^-53 and h = 2^-1075. Under round-to-nearest binary64 with gradual underflow, if |r| <= U and finite rounding is certified, the rounded result obeys

    |RN(r) - r| <= rho(U) = u U + h
    |RN(r)| <= U + rho(U).

For a normal binade the half-spacing bound is at most u times the binade's lower magnitude. For subnormal results the half-spacing is h. Using both terms gives a single conservative bound across the boundary. The implementation rejects U + rho(U) above the largest finite binary64 value. It does not claim to model overflow, flush-to-zero, changed rounding modes, or a different evaluator.

## Backward recurrence

At a terminal action, its stored constant is already the exact comparison value, so M = |terminal| and E = 0. Suppose a successor has |V_float| <= M and |V_float - V_exact| <= E.

For the subtraction by the stored nonnegative fee c:

    U_s = M + c
    M_s = U_s + rho(U_s)
    E_s = E + rho(U_s).

For multiplication by the stored nonnegative probability p:

    U_p = p M_s
    M_p = U_p + rho(U_p)
    E_p = p E_s + rho(U_p).

For an ordered addition into a running accumulator bounded by M_a, E_a:

    U_a = M_a + M_p
    M_next = U_a + rho(U_a)
    E_next = E_a + E_p + rho(U_a).

The initial accumulator is the exactly represented zero. These steps are applied in the original edge order. They use the stored p itself even when a probability row's sum is not exactly one.

At each state take the maximum M and E over every legal action. Backward induction then bounds every legal deterministic policy. The same E also bounds the optimal-value dynamic program: the maximum operator is 1-Lipschitz in the sup norm, so choosing a different maximizing action does not invalidate the error bound.

All enclosure arithmetic uses exact rational numbers. It is bounded to 20,000 states, 200,000 edge records and 32,768-bit fractions, and calls the supplied outer budget before every state and edge. A failure returns no completed enclosure certificate.

## A previously certified mean gap

Suppose an independently authenticated certificate proves that every allowed edited policy has exact stored-DAG mean at most U - delta, while the unconstrained exact mean is U. Let e be the exact arithmetic mean of the initial-state enclosure errors over the same fixed graphs.

Then the exact arithmetic mean of the candidate's binary64 utility words is at most U - delta + e, while the corresponding unconstrained binary64 optimum is at least U - e. Their difference is therefore at least

    delta - 2 e.

A positive result would transfer a quantitative separation to these binary64 utility words. A nonpositive bound is inconclusive. This is a conditional theorem; the module does not authenticate the original gap, graph identity or execution profile.

## Remaining boundaries

The current helper does not certify the extra reduction and division rounding of NumPy mean, the subtraction of two such means, the head's argmax decisions, or cross-platform score parity. It does not change any existing quality gate. These are separately tracked obligations.

The local scalar controls check binary64 dimensions, a subnormal operation and a tie. They are necessary checks, not a replacement for the original authenticated numeric profile, including rounding mode and subnormal handling.

Four manufactured controls exhaustively enumerate all policies in a small non-unit-mass DAG, exercise the subnormal boundary and zero-probability skip, check the gap bridge's scope, and reject malformed graphs, possible overflow and an expired outer budget. No original checkpoint, original graph, model forward, gradient update or fresh random world has been executed by this package.
