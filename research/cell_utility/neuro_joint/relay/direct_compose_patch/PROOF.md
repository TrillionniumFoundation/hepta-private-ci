# Public-reference state differences

The old exact state is a sorted sequence of (table, key, canonical
record string). The two local endpoints independently index sorted
tables and row keys in the same byte-pinned τ² release and default
domain profile. A positive row number refers to a public row,
and zero introduces a new literal key. Each sequence starts with
its record count. Unsigned base-128 groups, low group first, encode
counts, indices and UTF-8 byte lengths. The high bit signals another
group. Only the shortest representation up to 32 bits is admitted.

A replacement stores a length and complete compact JSON. The equality
marker reuses a subtree. Object edits refer to sorted original field
positions with deletion or recursive child changes followed by new
keys. List edits set the length, then replace indexed children in
strictly increasing order. Newly appended items have no inherited
value and must be specified. Old records are never mutated. By
structural induction each reconstructed node is identical under JSON
serialization. In particular bool and int have distinct tags at the
Python type level, and same-type floats compare by representation so
that negative zero survives. The final record reuses the simulator's
sorted, default-space serialization. The outer compact encoding then
recovers the exact prior payload. The proof assumes finite JSON
values, canonical original records, valid UTF-8 strings, no duplicate
object keys, identical baseline interpretation and a trusted local
source. The decoder is a research fixture for these inputs only.

The controller's earlier activated prefixes and one-shot state
requests depend only on original metadata, canonical lengths and
state equality. Compressed sizes and mode choices are never inputs
to dispatch. Capture those exact requests in order and reconstruct
each packet independently. Byte equality after every reconstruction
implies all subsequent equality outcomes and route choices agree by
induction. The raw baseline uses its known original length. Nonraw
fixed modes include a four-byte length. Mixed picks the shortest
complete frame then adds one mode byte even for raw. No batching
discount or duplicate payload cache is allowed.

Model synchronized sender slots. Per sender a four-byte announcement
(two-byte local profile number, one-byte domain, one-byte receiver
readiness) plus one status byte binds the prevalidated local fixtures.
These numbers are conventions for the pinned release, not independent
verification of remote database contents. The three handshakes cost
15 bytes per session. A matching simulator but missing receiver index
selects raw. Any profile mismatch rejects this session before
activation. Reserve one acknowledgment byte per state reply. A
negative acknowledgment requests exactly one raw retry. Another
failure terminates the decision. Counts of retries describe isolated
faults on each packet, not a simultaneously deliverable successful
run after rejection. The harness compares local trusted original
bytes for functional verification. An externally flagged mismatch
is simulated separately. The recipient does not possess the original
as a general comparison oracle. Undetected same-length substitutions
are outside the guarantees. This is not a transport integrity protocol.

Let raw minus coded recurring bytes equal S, and measured per-batch
additional median codec CPU time equal T. Under additive CPU and
transfer time, warm coding helps when S/B exceeds T at byte rate B.
For N batches starting with a preinstalled public database, charge
four copies of the measured index creation time, modeling three
independent senders and one receiver. For a cold receiver add one raw
database transfer and one adapter load (parsing, validation, pinned
source setup and default database construction). Existing sender
simulators and common code are assumed. A missing receiver choosing
raw avoids this charge entirely. Report no transmission advantage
when total bytes fail to shrink. With positive byte savings and
positive extra CPU, report the floor of the transfer rate at equality.
Rates are conditional on this host and exclude wait, memory pressure,
unpriced cache residency and agent generation.

Each measured repetition runs the complete state-ranker request list.
A warm-up precedes seven rotations, with each mode once per repetition.
Force a fresh memory copy for every outgoing packet even in raw mode.
Decoding includes a local byte check. Record wall and process CPU
nanoseconds separately for encode, decode, their paired sum, adapter
load and index setup. Timing results are not reproducibility hashes.
