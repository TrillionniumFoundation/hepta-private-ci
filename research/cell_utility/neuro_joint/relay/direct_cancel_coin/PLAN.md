# A single hidden random leg versus pathwise guarantees

Use direct_cancel_guard's frozen public simulator, dates, panels,
prior Brier forecasts and four status prices. One mandatory detail
read per policy. At most one status call. The status assignment is
fixed before a hypothetical hidden uniform choice of one of m distinct
leg keys. No correlated, after-the-choice or adversarial response
to the realized index is covered by this guarantee. A repeated public
seed is solely an illustrative realization and cannot provide secrecy.

For m=1 buy only on a strictly positive pathwise certified gain. For
m>1, a departure resolves the answer. On a normal response move delta
probability mass away from referral, distributing it equally to the
other initially legal labels. On a cancelled response optionally
project that forecast onto the now feasible face. Derive the exact
worst expected gain over fixed assignments in this policy class,
including zero prior probabilities. Check whether the two-label
solution is optimal over arbitrary one-read strategies committed to
purchase. Keep the three-label construction a lower bound unless a
matching upper bound is proved. Use delta=P_referral*j/2^20 with
integer j, choose the best certified lower bound with the smaller
j on ties, and prove a discretization error bound. If the certified
lower bound is no larger than the price skip and retain the prior.

Compare the pathwise one-read guard, the uniform-index construction,
the uniform-index construction with the conditional projection,
and the latter run deterministically on the earliest travel date
without any expected guarantee. Keep the deterministic control's
purchase criteria identical to the randomized one. Use one
illustrative index from Python Random(24512837 + position).randrange(m)
on zero-based positions in the sorted held reservation roster,
repeated across prices, models and directions. No random stream
supplies a second answer to an active policy.

Lock purchases, selected observations and forecasts before auditing
all statuses. Afterwards compute the exact conditional expectation
across every possible query index per held case, comparing to the
same no-lookup baseline and the single illustrative index. Record
costs, correct labels, false confirmations, positively and negatively
affected tasks and accounts, worst-case guarantee and observed mean
changes. Retain explicit counterexamples to pathwise claims and to
assuming a fixed visible index is uniform. No actual payments or
writes. Only local simulated records and published aggregates.
