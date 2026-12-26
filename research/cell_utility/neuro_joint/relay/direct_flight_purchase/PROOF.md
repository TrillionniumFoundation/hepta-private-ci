# A purchase is distinct from a reward

Only a feasible primary transfer whose support mask is nonzero is
eligible. The primary transfer implies that its own bit is zero, so
a different profile must have been positive. On this subset the
base policy issues no fallback call. A purchased direct fare adds one
minimum-price hit exactly when it is valid and strictly lower. If the
two fares tie, the original already scores one and there is no gain.
This gives a local observed improvement bit on every purchase.
No gain is inferred for a nonpurchase.

The extra direct action is isolated from the support table. Base
responses, future eligible events and synchronization charges are
therefore the same under every purchasing policy. A trace can be
replayed chronologically without altering the base state. For each
policy the only mutable inputs are the cell's own purchased histories
and today's spent flag. Events are ordered by round, with one query
per cell at most. A cell's update cannot affect a different cell
acting that round. Each direct purchase is requested only after the
policy decides using these inputs. Reuse inside the physical public
harness does not affect the charged ledger.

With doubled prior counts a,b, earlier local wins w and purchases n,
buy if 100(a+2w) > p(a+b+2n), where p is an integer price in cents
of one unit success. Equality skips the call. Recompute each decision
from the transcript of own previously purchased responses using
rational arithmetic. The prior is an explicit heuristic. If a path
has bought c of N eligible actions and recorded h improvements, an
assumption-free bound on total eligible improvements from this
information is [h, h+N−c]. An interval with no purchases must include
the full range. Crossing assignments does not create a calibrated
posterior or independent replications.

At fixed purchases and no additional inter-cell bytes, the exact
increment is h − (p/100)c. The break-even price is h/c when c>0.
With r extra delayed batches, a constant per-batch penalty t requires
(p/100)c + rt < h for strictly positive net. Count a batch as newly
delayed only when no ordinary empty-result retry already occurred.
All cells may overlap their second calls within the batch in this
model, without claiming a measured network latency.

With complete paired evaluation only, mark all eligible improvements.
Since purchases do not change the event stream and all rights expire
daily, a hindsight selector can collect exactly one gain in each
cell-day containing any improvement. It needs that many calls. This
is an upper bound with the same cap, not an available online reward.
