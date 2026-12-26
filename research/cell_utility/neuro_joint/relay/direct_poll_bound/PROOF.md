# Exact polling dynamic program for a fixed realized route

For each worker order subscribed reports by the first dispatch
where the original full-clock stream could consume them, then by
the original assignment index. Use a terminal sentinel for responses
due after the final dispatch and omit permanently lost responses.
The prior replay fixes assignments, timestamps and whether each
request is subscribed. Polling releases every due report from that
worker, so the disclosed set is always a prefix in this order.

Immediately before a dispatch the state contains the latest physical
clock index and the disclosed prefix count for each worker. The
current dispatch index fixes each worker's issued subscriptions.
Subtract the prefix count to recover its pending count. Its entire
known report subset follows from the prefix, so current task-specific
weights and the pending list are recoverable. The separate previous
physical clock identifies whether an ordinal escape will be needed.
The spent budget is determined by the frozen action prefix alone.

Enumerate every subset of nonempty workers to poll. Neither multiple
queries to the same worker at this tick nor polling an empty queue
are allowed by the protocol. A worker queried at this tick supplies
the known reports through the tick, leaving any remaining requests
temporarily absent from the current decision. For other workers,
all unseen pending reports may be unknown returns. Use the exact
endpoint condition to decide whether the frozen choice is forced.
At exhausted capacity only fallback is allowed. A path-dependent
sequence of queries within a tick determines a final set. Its
order does not affect the forced decision or state for this path.
Conversely any such set can be queried as a batch.

Each poll costs one command byte plus any ordinal escape, one
response count byte and the exact combinatorial payload for the
pending size and number of newly released outcomes. Each assignment
uses one command byte and any escape computed after polling. The
terminal cost adds an explicit drain and count per nonempty queue,
the corresponding payload and 33 startup and shutdown bytes. An
empty queue is never drained. These accounting rules match the
[prior protocol](../direct_tick_skip/PROOF.md).

For every next state keep the lexicographically smallest record
for (polls,bytes) and separately for (bytes,polls), with the sequence
of worker masks as the final tie breaker. Future feasibility and costs
depend only on that state and remaining dispatch sequence. Induction
over dispatches proves optimality for both recorded objectives.
They describe two endpoints in the cost tradeoff, not the full
Pareto frontier. Before reporting an optimum, replay its witness
with literal command and response encoders and decoders and the
independent interval verifier. The test suite also compares all
admissible worker masks on short tied and delayed examples.

The dynamic program may use future labels for search. Poll choices
cannot encode a free label for the verifier. It only accepts an
action provable from the already-disclosed bits and the current
poll statuses. The optimum is a hindsight lower bound for this
protocol and path, neither a policy recommendation nor a lower
bound for a different protocol. Shared ticket order, timekeeper
metadata and task identifiers have separate costs.
