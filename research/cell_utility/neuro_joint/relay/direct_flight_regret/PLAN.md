# Robust routing when the failure law is unknown

Take only the [published](../direct_flight_availability/README.md)
finite rows used by the [belief experiment](../direct_flight_belief/README.md).
Keep all roles, quote rules, visible histories, old placements and
leave-one placement checks. The main comparison remains matched.
A response costs its length plus nine, including the status on
the regular link. No gross feedback. The objective for each law is
incremental gain relative to the common broadcast service over a
uniform deployment. Keep sums over sixteen for reporting.

## Law ambiguity and certificate

All statuses have marginal one half. Consider the four deployment
laws of independent status, persistent status, a uniformly sampled
fixed rate from the five-point grid, and shared load. Use both
the earlier threshold twelve and a separate threshold fifteen
because the first produced few mixed deployments. Treat each
choice as a four-law family. No oracle law, deployment ID or
future length is an input to an online decision.

For each law compare to its own exact optimum using the same
observable history. Find the smallest possible worst expected
regret across laws on the training distribution. Permit an
independent randomized choice among deterministic policies before
the first opportunity and shared choice between the two endpoints.
Use exact rational arithmetic. Certify by a mixture of laws giving
the same lower bound against every causal policy via the weighted
dynamic program. Cross-check a small example with all deterministic
policy tables. Compare to static two-quote filtering, the independent
law optimum, persistent law optimum and a uniform mixture of laws.
Report the value across laws, the expected regret, support size,
attempts and misses. Test placement transfer by fitting on fifteen,
keeping the fitted mixture unchanged on the sixteenth, and using
one full fit on the old placement. A new history declines. Optimal
regret is claimed only on the fitting distribution before fees.

## Synchronization and order cost

Both parties start with the grammar, calendar convention and
session identity. Assess three fee models separately.

* Both routes and a lawful independent public lottery already
  present, a conditional bound only. No free agreement presumed
  for rollout. The placement seed may be correlated with the
  trace and cannot serve as an independent lottery.
* Both hold the same policy bank. The root samples privately and
  announces one byte on the existing session setup and receives
  one byte back in confirmation on an existing reply. A single
  deterministic policy requires no lottery exchange. Keep separate
  the expense of using two new writes at eight each and loss of
  synchronization. Without a conclusive echo do not use the policy.
* A fresh receiver is sent only the selected policy. Encode the
  actual positive histories with an explicit byte length and
  confirmation. Test exact reconstruction, stale order, truncation
  and receipt rejection. Count transfer per deployment and for a
  bank cached over many deployments. Use no future calendar keys
  beyond the stated visible tuple and count every opt-in table
  that needs transmitting.

Be explicit that a leave-one refit is an offline diagnostic. Do
not choose a policy by the held ID without paying distribution.
Show cost to switch on a new placement and how many repetitions
would be needed to recover preparation relative to fixed routing.
Report incremental value including all selection and refresh bytes,
the dominance or failure of the cheaper policies, and whether the
theoretical bound is feasible with supplied common information.
