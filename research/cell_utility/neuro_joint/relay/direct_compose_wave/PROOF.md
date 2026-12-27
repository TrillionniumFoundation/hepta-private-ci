# Causality and accounting for a fixed batch of available requests

Each group has a private generator. It starts with the same fixed
sender as direct_compose_needed. Given identical returned bytes, its
metadata tuples, lengths, known states and partition alternatives
are identical to those of the synchronous dispatcher. If all alternatives
force one action, the generator terminates or proceeds to the next
unopened slot by the same ordering rule. Otherwise it requests the
same distinguishing pair or the remaining unresolved states in order.
Suspension is precisely before one such question. Induction on answers
gives the same full per-group request transcript and selection, including
which exact third-slot and state requests were needed. The coordinator
checks this claim outside the timed window against an independent
synchronous dispatch for every group and repetition.

A sender computes a new overlay on demand for each activated group and
stores the corresponding candidate only until its decision arrives.
Each generator has its own equality observations. No learned parameter,
dictionary or simulation field is updated across groups. A memo of a
pure finite completion calculation is shared and may affect timing.
It cannot change its answer. Common hardware, shared interpreter
resources, slot scheduling, visible activation patterns and timing still
prevent any claim about confidentiality. The fixture uses three
interpreters with the host permissions of the coordinator.

A reliable ordered TCP stream per slot carries application frames.
One fixed group number identifies an independent context in this
batch. A sender rejects unactivated contexts, repeated activation,
duplicate state requests, a state request on zero changed rows,
a selection before an outstanding receipt and incomplete state at a
barrier. There is no recovery across failed streams. Reusing numbers
in the next batch assumes reliable exactly ordered delivery across
the preceding completion handshake. External duplicate packets that
look like new commands in another session are outside this profile.

Let D be the total number of activated slots and F the number of
requested states. Serial coordinator bytes are D original group
numbers, D selection bytes, F queries and F receipts. In a windowed
stream each command uses two bytes for group and opcode. H nonempty
blocks cost one additional command count each. The difference is
exactly 2(D+F)+H bytes. Replies are unchanged independent frames,
ordered by the command list. Raw sizes are known from the preceding
metadata. Zlib packets also carry their encoded length. A sender emits
at most one joined reply per block, with no application send for
receipt-only and decision-only blocks.

There can be at most three activations and three queries per group.
Each wave sends deferred receipts first and then at most one next
question for each group. If a group terminates it sends all selections
with the next wave, following any corresponding receipt. At most two
commands per group target one peer in a wave. Thus 32 groups fit in
a block of at most 64 commands and 129 bytes. At most seven waves
per window are needed, including final selection delivery. A worker
may receive messages in different group order over successive waves.
Only the index and its open state determine the context. The measured
steps field counts serial wait-for-answer interactions or nonempty
window dispatch waves including the last one-way selection. Application
send counts do not estimate kernel packet counts.

All requests are already queued. Let a be first dispatch time of a
window, and c_i the coordinator time after sending all command blocks
of the wave carrying group i's final decision. It does not wait for
a receipt of the decision itself. For serial dispatch c_i is the end
of the per-group final sends. End-of-batch barriers confirm consumption.
Ordered delivery time is r_i=max(c_j, j<=i). It is earliest possible
under that completion convention and the order constraint. We report
both c_i-a and r_i-a, the times since admission of the current window,
both from initial backlog availability, and the ordering delay r_i-c_i.
No waiting time for new arrivals or downstream business execution
has been assumed. A fresh window opens only after the preceding
window has finished. This head-of-line cost is included in backlog
latency. The method cannot claim a universal speedup.
