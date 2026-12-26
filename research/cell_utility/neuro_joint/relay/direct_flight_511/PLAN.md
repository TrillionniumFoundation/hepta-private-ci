# Enforce the 511-byte background cap using local quotas

Replace [the externally assumed cap](../direct_flight_admit/PLAN.md)
with a local rule for the same eight endpoints, reliable delivery,
combined audit and prospective incremental checks. Across the
entire twelve-date deployment, each publisher may register at most
one decrease. Use the first eligible local decrease in chronological
publication order, lowest slot ordinal for simultaneous decreases.
It uses the quota even if it is not better than the public price.
Keep excluded records out of the incremental protocol. Do not
change ordinary buyer-local consumption, prior checks or support
messages. Quotas do not reset at date end, public prices do.

Each endpoint registers its first eligible buyer notice including
local options, and only a registered nonlocal opportunity may
request credit. A cap on audit notices does not cancel later local
business. Compare a separate limited-purpose protocol which registers
only the first nonlocal opportunity and cannot report all local
outcomes. This must not be mistaken for a complete raw disclosure.

Keep an untruncated baseline, a sender-only and buyer-only
truncation control, and the two capped variants. Only the latter
two have the full worst-case guarantee. Recompute bids, equal-price
replacements, recipient updates, buyer notices and grant eligibility.
A discarded bid cannot make a cheaper price available. Verify
each surviving nonlocal opportunity is a previously paid outcome.
Report truncation by stage, user-facing requests preserved and
lost, local notices outside the protocol, publisher participation,
ties and direction-specific bytes. Retain both complete absolute
and shared-history frames covering exactly the registered records.
Enumerate all publisher subsets on the registered tape for
delivery-cost and monotonic-eligibility checks.

For the capped service require W+F+13 times the remote incremental
request count ≤511, including empty audits, control, suppressed
registered bids and buyer notice fields. Demonstrate tightness
on synthetic frames and failure with one extra local allowance.
The ceiling covers neither the base service, seller invitations,
outcome reporting nor purchase expenses. Charge those incremental
costs separately. Use prior causal grant policy and tool charge,
.80 reward, earliest eligible publisher and actual all-accepting
path. Test a 511-unit hold, immediate and same-day closing, at
initial balances 0, 510, 511, 1534, 1547, 1607, 9534, 9547, 9607
and 20000. Compare the original unheld all-admit net and the
causal capped trajectories, charging denied remote checks their
actual control traffic. Keep earlier assignments separate. Do not
infer physical latency, production authorization or new sales.
