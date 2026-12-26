# Stop the buyer before consuming further observations

The earlier [eight-process run](../direct_flight_mesh/README.md)
settled after all four batches. Every external sale in that replay
arose in the first batch of its window. This design is a reaction to
that finding, not an independent validation of the arrival pattern.

On each of the original ordered socket pairs, a participant's first
upload is either its one early request or its usual data packet.
At a request the buyer suspends immediately, before the rest of the
current input or later batches can enter its state. It services
earlier grants as a supplier while suspended. The broker reads
first items, serves requests in event order and reads each resumed
buyer's normal data packet before reusing its stream for another
seller negotiation. All grants use the old public state. The root is
also a possible buyer and retains the prior supplier privileges.
No timeout or silence may be interpreted as a negative request.
Exercise simultaneous buyers who supply each other and a root buyer.

Compare the suspended buyer and the existing deferred policy in all
34 deployments with identical traffic and all three forwarding
profiles. Run both on the same prepared history and reverse the
execution order. Check exact grants, suppliers, complete price paths,
state, bytes, writes and rewards against the committed deployment.
Measure elapsed time from a buyer's request decision until its positive
acknowledgment and the number of subsequent local observations taken
before then. Separate local progress from global elapsed time. Report
both complete wall and process CPU, with setup, online processing, confirmation
and reporting costs. No interactive user performance inference.

No added seller information, new labels or link multiplexers. Only
one buyer right per date. The assumption that future observations
are independent of this auxiliary purchase remains in force. In
particular other workers may reach a later batch while the buyer is
paused. Test explicit omission of an early buyer result as an error,
without claiming distributed rollback.
