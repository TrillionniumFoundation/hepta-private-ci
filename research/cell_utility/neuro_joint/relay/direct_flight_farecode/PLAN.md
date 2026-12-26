# Can public counters exploit a shorter exact offer?

The [prior study](../direct_flight_prior/PLAN.md) uses up to four
bytes per 16-bit offer on each link and charges an upper bound for
each group of simultaneous offers before knowing how many are useful.
Use the same fixed history and reproduce every prior policy, including
the 336 debit, 511 background hold, one authorization per buyer per
deployment, .1 tool, .8 reward and 0/8/32 added cost per extra write.
Do not add forecasts or use any more observations. Apply all variants
to all seven previously evaluated forecasts under both reductions.
These are replications on the same 34 public paid simulator histories.

## Frame design

The preceding support grammar leaves first bytes 233 through 254
inclusive for price prefixes, preserving 255 for terminal signals.
Prove the largest alphabet allowing any nonempty sorted subset of at
most eight of the 384 eligible slots to have a self-delimiting prefix
of exactly three bytes per entry, plus an unchanged support suffix.
Use the profile party size to reconstruct the exact total from an
integer per-traveler cost. Do not truncate, round down or saturate.
Check compact and escaped cases including a party total not divisible
by its profile size. Measure the actual incremental lengths after
parsing the entire stream with the original support decoder.

1. Reproduce the old 16-bit format, all decisions and fees.
2. Use a compact prefix with a four-byte-per-entry escape for any
   frame containing an out-of-alphabet value. Preserve all previously
   admissible 16-bit totals. Keep the debit unchanged, hence isolate
   serialization savings from changed permissions.
3. Use the maximum exact three-byte alphabet, omitting values not
   representable. Reserve three per entry before a step. Report
   out-of-alphabet losses separately from any quota displacement.
4. Bound the two-byte alphabet likewise. Test conservative upper
   bins of 50 and 100 per traveler, starting at the first positive
   multiple even for zero. Omit values above the largest bin.
   First apply the old publication relevance tests to exact local
   offers, then round for transport. Compare rounded values strictly,
   retain original provider provenance and require the exact paid
   improvement check for every sale. New offers are price ceilings,
   never records of the exact price. Suppress rounded repetitions.
   Use a two-byte debit.

Fit no bins to outcomes. Separate results for the two roles and keep
the exposed old placement separate. Include pre-quota and post-quota
eligibility, changes to actual sales and seller selection, wire savings,
extra disclosed records, net and debit slack. Compare gate-only and
every learned policy with its original 16-bit arm on the same episodes.
Retain the original exact arithmetic equivalence of the two mean
updates. This uses deterministic framing and service cost replay.
No actual transfer of money, new label, remote traffic or training
speed claim.
