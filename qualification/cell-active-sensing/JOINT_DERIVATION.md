# Correlated Cell beliefs and the value of one observation

The product-belief formula in DERIVATION.md has an explicit independence
assumption. Sharing an observation history does not establish that assumption.
This extension allows an arbitrary joint distribution of binary goal G and mode M.
The sensor and reward model remain the same: a nonintervening binary symmetric
mode sensor, known error e in [0,1/2], cost c in [0,1], and unit success utility.
It is a bounded decision calculation, not evidence of learning or task efficacy.

## Joint-belief derivation

Write w[g,m] for the four nonnegative masses summing to one. Let
q=P(G=1), s=P(G=M), D0=w00-w10 and D1=w11-w01. Then

    D = D0+D1 = 2s-1,       Z = D0-D1 = 1-2q.

Before probing, optimal success probability is (1+|D|)/2. For the two sensor
outcomes, the signed unnormalized advantages of the positive action are

    A0 = (1-e)D0+eD1 = [D+(1-2e)Z]/2,
    A1 = eD0+(1-e)D1 = [D-(1-2e)Z]/2.

Their masses sum to one, so success after probing and choosing the best action
is (1+|A0|+|A1|)/2. The identity |a+b|+|a-b|=2 max(|a|,|b|) gives

    Delta_joint = 1/2 max(0, (1-2e)|1-2q|-|2s-1|)-c.

For independent G,M, 2s-1=(2q-1)(2p-1), which reduces exactly to the first
formula. For arbitrary association it does not. When q=1/2, a mode-only sensor
still has zero gross value: this negative control does not require independence.

For example, q=3/4, p=1/2, e=0, c=1/8. Under independence the four masses are
(1/8,1/8,3/8,3/8), with net probe value +1/8. The same marginals can instead
come from (0,1/4,1/2,1/4), where the net value is -1/8. The latter case has
optimal success 3/4 both before and after probing; probing only pays the cost.
Thus multiplying separate MEM and PRED marginals can reverse the probe choice.
This is an exact counterexample, not a sampled performance result.

## What is identifiable from marginals alone

For known q,p, let t=w11. Feasibility is exactly

    l=max(0,q+p-1) <= t <= u=min(q,p),
    w=(1-q-p+t, p-t, q-t, t).

Consequently D ranges over [L,U], where L=1-2q-2p+4l and U=1-2q-2p+4u.
Let d_max=max(|L|,|U|). Let d_min=0 if the interval includes zero, otherwise
d_min=min(|L|,|U|), and K=(1-2e)|1-2q|. The sharp bounds are

    Delta_min = 1/2 max(0,K-d_max)-c,
    Delta_max = 1/2 max(0,K-d_min)-c.

Both endpoints are attainable by feasible joint distributions. A strictly
positive lower bound certifies that probing has positive expected net value
for every allowed association; a nonpositive upper bound certifies that it
cannot strictly improve value. An interval crossing zero does not identify the
optimal probe decision from marginals alone. This is a sign certificate, not
a claim to have solved a minimax POMDP or arbitrary model uncertainty.

## Native arithmetic and error bounds

The new scalar C ABI accepts w00,w01,w10,w11,e,c as six i64 Q24 values. Each
weight is in [0,Q], their sum must be Q, e is in [0,Q/2], and c is in [0,Q].
It calculates max(0,(Q-2e)|2(w10+w11)-Q|-Q|2(w00+w11)-Q|), divides by 2Q,
rounds this nonnegative gross value to nearest/even, then subtracts c.
Rounding the final signed net instead would differ for some half ties and odd
integer costs; the order is part of the contract. Invalid inputs return INT64_MIN.
All admitted products have magnitude at most Q^2 and the table sum is at most
4Q before normalization is checked; no admitted arithmetic overflows i64.

Exact rational enumeration of both sensor outcomes and terminal actions is an
independent reference. At represented inputs, arithmetic error is at most 1/(2Q).
For original joint weights, largest-remainder quantization preserves sum Q and
changes each mass by less than 1/Q. Hence q and s each change by at most 2/Q.
Delta_joint is separately 1-Lipschitz in q,s,e,c. Rounding e and c contributes
at most 1/Q together, and final arithmetic adds 1/(2Q): total error is bounded
by 11/(2Q). A different query decision is confined to that margin band; regret
of this binary query choice, assuming optimal terminal actions, is bounded by
the same amount. This does not bound belief calibration or sensor model errors.

The native function does not discover correlations, authorize a probe, update
owner state or replace evaluation. Those require actual data, provenance,
cohort binding, cost receipts and a separately frozen task comparison.
