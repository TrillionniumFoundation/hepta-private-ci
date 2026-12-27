# Upward totals and downward complements

Let C_i(e) be the table of cumulative local increments at i after
synchronized epoch e, with C_i(0)=0. Only direct purchases enter
these tables. Candidate memberships and the observation clock are
fixed. All cumulative counts must fit the chosen frame width.
An unsuccessful uplink sends no reply. Requests, successful replies
and receipts are counted. No downlink is lost in this test.

## Upward pass

For each non-root j, its parent caches the last successfully received
subtree summary R_j. Form

    A_i = C_i(e) + sum over children j of R_j.

Process children first. A success replaces the corresponding R_i.
A failure leaves that parent's copy unchanged. This lets ancestors
update even with only a stale view of a descendant. It never adds a
previous cumulative total twice. In the strict comparator, failure
propagates upward instead and the entire model distribution is
withheld until all subtrees are current.

## Downward pass

Initialize O_root=0. A parent i sends child j

    O_j = O_i + C_i(e) + sum over children k other than j of R_k.

The external estimate at i is O_i plus all its R_j. The partition
into ancestors, siblings' subtrees and child subtrees is disjoint.
By induction, each contributing source outside i appears at most
once. Its epoch is current unless an upward edge on the source-to-i
path retained a stale copy. No estimate contains i's own increment,
which is applied separately. In particular a child with failed
uplink receives a complement independent of its parent's stale
copy. Sending one common total and subtracting the child's current
subtree would not be valid in this case. One missed update of a
previously empty branch already makes that subtraction negative.

The experiment loses at most one uplink at an epoch. For a failed
branch containing d nodes, exactly d(8−d) ordered sender-receiver
pairs miss the latest stamp. Every receiver inside the branch can
still get external contributions. A stale stamp need not change a
numeric table when no new observations were made. We verify this
separately by tracking independently predicted origins and versions
outside the update algorithm. This shadow ledger is used only after
the transmissions to assert state equivalence. The test does not
model a node going offline in both directions.

## Costs

A healthy tree takes fourteen complete 46-byte messages. A failed
uplink in partial mode uses a 4-byte request but no reply or receipt,
so thirteen complete transfers plus that request cost 602 bytes.
Strict mode withholds all seven broadcasts. If the failed node has
depth d from the root then d upward replies are absent and the cost
is 28+42(7−d). The one-time training tables are unchanged.
The star loses exactly seven source slots per failed uplink, at the
price of routing all transfers through the root. A binary tree can
lose as many as sixteen. Sparse failure patterns and the actual
accuracy changes determine whether concentration is worthwhile.
All equations assume a common current version, nonnegative
append-only increments, a prearranged tree and honest status data.
