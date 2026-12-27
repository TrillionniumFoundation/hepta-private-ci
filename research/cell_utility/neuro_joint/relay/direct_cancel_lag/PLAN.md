# Which causal gains survive late or unavailable observations?

Use the same three periods, two graphs, two orders, panels and
every-request label acquisition as direct_cancel_sync. Compare
status deltas against cumulative snapshots with exactly the same
field widths and frame tags. Prices and paid status counts are
unchanged. Each new packet becomes eligible only after the
originating round's predictions and purchases. A cumulative
receiver replaces its prior snapshot only on a higher completed
epoch. A delta receiver applies each delivered increment once,
even out of order, without pretending a newer tag fills a gap.
Check exact reconstruction on all delivered prefixes, a lost
delta counterexample, and zero-error parity in the reliable case.

Use the following timing and loss stresses in independent runs.
At perfect receipt, apply immediately. For application delay, the
complete barrier delivers to the model two synchronization periods
later. For reordering, every odd barrier has this delay and even
barriers deliver immediately. Transport acknowledgements precede
model visibility in both cases. Suppress the first supplier reply
of receiver 7 for one barrier and, separately, at every barrier.
For these two uplink failures the fixed ring loses only the update
from 7 to 0. The binary tree rooted at 0 requires all suppliers.
Request all child subtrees, count requests even without a response,
withhold incomplete ancestors' replies, and do not distribute a
partial sum. The failed supplier still predicts and observes its
own local data. This is a fixed egress outage, not a device leaving
or an authorization change. Do not retransmit. Include a common
application outage of the first barrier after complete receipt
for all nodes, to separate a single-supplier failure from a
correlated one.

Report delivery and acknowledgement bytes, late or missing
epochs, updates arriving beyond the request horizon, per-receiver
and paired total losses versus local and timely delivery.
Use the charged static training path separately. Acknowledging a
frame does not show it was consumed by any model. No real network
or synchronized physical arrival times are claimed. Keep exact
model histories and paid reads isolated. Lock all forecasts
before scoring the already used public simulator.
