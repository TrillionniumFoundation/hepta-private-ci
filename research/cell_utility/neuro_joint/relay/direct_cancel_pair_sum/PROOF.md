# Exactly eighteen handoffs in the full-symbol model

There are eight nodes numbered modulo eight. Each privately holds
one symbol X_i of a nontrivial finite abelian group G. All input
assignments are possible. Every receiver must recover both its
predecessor X_{i−1} and the sum S of all eight inputs. One
unicast can carry one symbol. Its sender and receiver are fixed
before any input. No data may be encoded in control messages,
timing, omission, allocation or delivery order. Local computation
may be nonlinear. Take any serial order respecting dependencies.

## Lower bound

Fix a receiver and its own input. All |G|² pairs of target values
are possible. Thus it needs at least two incoming symbols. If
there are at most seventeen messages, at least seven receivers
receive exactly two. Call these ordinary. At an ordinary receiver,
the two received symbols have exactly |G|² possible transcripts.
Two different target pairs cannot share a transcript. Hence each
target pair has exactly one transcript for a fixed own input.
In particular each incoming message is a function of only that
receiver's own input, its predecessor and S.

Consider the first message to any ordinary receiver whose value
depends on S with its two local inputs fixed. Such a message must
exist to recover S. It has at least six essential input coordinates.
Indeed any one of the six remaining inputs can change S from
one distinguishing value to another with all other inputs fixed.
Until this message arrives, every ordinary sender can produce
functions only of its own and predecessor inputs. It therefore
cannot be that message's sender.

At most one exceptional receiver remains. Before this message it
can have heard from ordinary senders only. After up to two receipts
it can depend on at most five inputs including its own, still too
few. If it already received three, it has exhausted its allowed
receipts while depending on at most seven inputs. It can never
recover S, a contradiction. Thus at least eighteen are necessary.
No linearity or separate raw-transfer assumption was used.

## Matching schedule and load

First deliver the four even inputs to their odd successors. The
four odd nodes know disjoint pair sums. Two merges and then one
merge deliver S to node 5. Seven relays distribute S to the others.
Interleave the remaining four predecessor deliveries. The seven
rows in schedule.py are chronological matchings. A node can send
its original input after computing a sum because it retains that
input. A matching needs at most one handoff per incident node.
The schedule gives a seven-phase construction. No optimality of
the phase count is claimed.

With eighteen transfers there are 36 incidences, so some party
must see at least five. This schedule attains five. Under fixed
46-byte handoffs the corresponding aggregate and peak are 828
and 230 bytes. Requests and acknowledgements have fixed contents.
These are logical byte counts and phases rather than a throughput
measurement.

## Scope

A nine-word group can use componentwise addition modulo 65,536.
The archived public period tables have smaller nonnegative counts.
Check exact arithmetic, range and all messages on those tables.
Their possible domain might be much smaller than the full product,
and fixed headers might have room for a different protocol.
The eighteen-message necessity applies only to the model stated
above. If each input is a bit and one payload can hold a byte, a
single byte can carry all eight disjoint source bits together.
Seven upward unions and seven downward copies then suffice even
to recover all eight inputs. Missing replies, hidden active sets
or traffic whose sequence depends on data fall outside the proof.