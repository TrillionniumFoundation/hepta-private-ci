# Coverage of continuous extra delays

The replay uses nominal release times from the previous calendar,
integer microseconds and an additional common lag. At a dispatch
a prior response is available if the release time minus the recorded
completion time is at least the lag. Consequently rounding a real
lag up to the next integer microsecond preserves every such test,
including equality at integral lags.

Use the same exact interval certificate as in direct_tick_skip.
Lower and upper scores include all unpolled outstanding replies
with the current key's weights. A teacher just polled has a fixed
score for this dispatch. The route is forced when the largest
lower score beats every competing upper score, with the smaller
index first on ties. A teacher's already returned labels, weights
and the outstanding subscription list suffice. After the fifth
override no further subscription can influence the assignment.
All three variants issue the same tasks with the same subscriptions.
Indeed, if their earlier assignments agree, all newly or previously
known responses belong to the full-clock state. That state is among
the allowed completions. A forced choice must coincide with the
full-clock choice. An override reaching the cap is charged but has
no new subscription. Pending replies are eventually drained.

Starting at the least uncovered integer lag, run each priority rule.
Take the smallest slack (release time minus completion time) over
every actual pre-decision receipt, capped at the endpoint of the
study. Throughout the interval from this lag to the slack, every
receipt still arrives at that same poll. An absent report cannot
become ready on increasing lag. By induction over commands and
replies, the entire trace and fees remain identical. This includes
the order of sequential polls and early stopping. The batch rule
always polls every pending teacher on initial ambiguity and is charged
one dependency round. It is simulated by serializing those queries
without letting a reply remove a peer from that batch. The terminal
drain waits for all subscribed replies and adds no pre-decision
critical edge. Merge the three rules at their earliest slack. Advance
one microsecond beyond the inclusive right endpoint and repeat.

A finite independent bound on the number of pieces is one plus
the number of distinct slack values within the half-open horizon,
including every teacher choice whether selected or not. At both
integer ends of each piece a separate all-available rescore checks
the full assignment vector. On shorter synthetic streams also check
every possible edge and a fractional step after each edge. A global
comparison of two domains under the same added lag takes the union
of their right endpoints. Every noninitial interval is open at its
left edge and closed at its right. A singleton at zero has zero length
but can still determine either extreme.

The comparisons hold for these preloaded simulated episodes. The
clocks lack time zones, and the common lag model does not generate
new tasks or service-time distributions. The byte totals include
session controls, assignment, polls, escape bytes, count markers,
subset and outcome bits, and final drains using the prior stream
codec. Serial rounds count dependencies among decision polls only.
Neither wall time nor an independent estimate of task success follows
from their difference.
