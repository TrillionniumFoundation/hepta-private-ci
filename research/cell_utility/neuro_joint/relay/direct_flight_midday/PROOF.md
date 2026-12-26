# Midpoint state and immediate utility

The first 24 rounds end at a synchronization for every permitted K.
At that point all public tables agree, pending sets are empty, and
the provisional table equals the published one. The cumulative maps
of what each peer has already seen remain potentially different. A
round's upload is triggered by a change to a peer's own cumulative
map, so the public bitmap need not suffice for predicting the bill.
For example a fact previously sent by cell 1 can be repeated for free
by cell 1, while the same fact previously sent only by cell 2 would
cost cell 1 a record. Neither case need modify the published table.
The frozen (opening, published, per-peer facts) tuple suffices to
compute the next segment. At a change of date only the table survives.

For each h observed changed slots suppose a similar event occurs
in the next 24 rounds, with observation and need rounds independent
and uniform, and independently assigned to distinct peers with
probability 7/8. There are (24/K) × K(K−1)/2 missed ordered round
pairs of 24² relative to per-round exchange. Multiplying by h and
7/8 yields the stated loss proxy. Add 70/10000 for each publication
and scale by 3840000 to obtain integer comparisons. This is a local
decision heuristic. Full accounting still uses all actual records.
No suffix task or alternative outcome is an input to the choice.

Resetting only the sender's suppression history can affect uploads.
For consistent facts, merging any repeated partial observations is
idempotent. A complete direct observation overrides the prior date
and must agree with every partial observation of this date. Under
those checked conditions, resetting at an already published midpoint
does not alter subsequent table values. Verify each reset path both
relative to that midpoint and against cumulative facts from the
original morning. With immutable responses, equal suffix actions then
follow by induction over rounds. Different uploads still cost money.

If all 36 pairs end at the same table from each reference morning,
induction from the common initialization shows that any sequence of
pairs visits exactly these mornings. Hence the best value over all
36^12 sequences is the sum of the day maxima less common costs.
A different terminal at any date blocks this inference. The offline
diagnostic has paired labels. The three changing online rules never
see any such labels and are always scored on their actual histories.
