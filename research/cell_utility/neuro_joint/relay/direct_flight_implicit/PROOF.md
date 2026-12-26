# Information set, approximation and schedule permutations

Fix a day of 48 rounds with simultaneous decisions per round. Consider
a sender's observation round and a query's need round independently
uniform in 1 through 48. A later need in the same K-round interval
would know the result under immediate publication and miss it under
period K if the participants differ. There are (48/K) × K(K−1)/2
such ordered pairs out of 48². Multiply by 7/8 for two independently
chosen endpoints to differ. With h potential one-unit opportunities,
the forecast loss is h × 7(K−1)/768. The remaining forecast charge
is (48/K) × 70/10000. Integer comparison is exact after multiplying
by 768 × 10000. Each chosen K divides 48 and the per-message floor is exact
as an accounting convention. Persistence of the previous Hamming
distance, useful changes, and uniformity are assumptions, not facts
about this trace. Neither competing prices nor future requests are
observed. Full publication contents and actual successes are charged
at evaluation regardless of the proxy.

The daily controller needs the latest change count (9 bits) and,
during a day, the previous day's terminal state (48 bytes) beyond
ordinary storage of the current bitmap. A lagged rule stores two
counts and the sham retains a history of counts. A global publication
provides the same table to every endpoint. A deterministic decision
from prior common inputs therefore uses zero extra telemetry or
commands. This assumes a common clock, complete publication receipts
and the same rule. Equality of the eight decisions is checked at each
day. Loss or partial publication would invalidate this premise.

For the noncausal diagnostic, first confirm one reachable boundary
state on every date and common subsequent state for every K. Then
the net of any order is the sum of its date-specific values minus
the common charges. Day one remains fixed. For subsequent dates the
remaining histogram n is the dynamic-program state. For every period
k with n[k] positive, take today's value plus the child extremum at
n minus one k. Sum the child counts to count distinct schedules,
and sum the child totals plus today's value times each child count.
The ratio of total to count is the exact mean. Independently verify
it with each day's marginal n[k]/11 under a uniform ordering. This
compares timing with fixed frequencies without treating a chosen
post-hoc multiset as a permissible online input.

A changed action can change the immediate outcome or charge despite
unchanged next state. If two branches have the same next table, every
common suffix schedule yields the same future net for both. The same
holds for a deterministic controller that retains only those equal
tables and the same earlier public history, including the rules tested
here. A controller with other feedback could react to different
observations even when the public tables agree.
