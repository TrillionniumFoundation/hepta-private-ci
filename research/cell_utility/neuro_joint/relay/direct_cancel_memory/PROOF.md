# What an acquired label adds

The simulator status is a function of the public flight/date key in one
immutable epoch. Each read observes a departure, a cancellation or an
ordinary response. Given an observed departure, referral is compulsory.
Otherwise, a known cancellation sets the same bit as the ordinary base
exception. Apply the previous period product formula to only the
remaining unknown keys. Empty products are one. This reduction is exact
for the observed keys. Independence and the period probabilities for
the unknown keys remain model assumptions.

## Acquisition and updates

For a fixed case and the unchanged clock, the date order is fixed and
every stored reply equals the tool answer. Induct on the visited prefix.
The next requested key is the same on a replay with or without the
lookup. A hit gives the same value, as does a miss followed by a read.
Either both stop or both continue. Consistency is audited by a genuinely
separate read stream, and both acquisition costs are reported separately.
There is no verification-free guarantee for unannounced drift. A stored
ordinary reply for a flight which later departs can reverse the verdict
with zero calls. A host unable to assert the same immutable clock must
discard all state tied to it, including the count tables.

The set of newly observed keys grows once per miss, irrespective of how
often that key previously occurred at other receivers. Sum of its period
counts plus the initial table gives the update arm exactly. This is a
local training increment, not a communication protocol for global
deduplication. The underlying model is fitted to observations whose
availability may depend on earlier statuses within the same task. No
unbiasedness is assumed.

## Crossed comparison

For a fixed topology let L(u,r) be total loss, with u the count update
bit and r either train (0) or live (1). Decompose improvement over
no purchases into

    A = L(0,0) − L(1,0)
    B = L(0,0) − L(0,1)
    I = L(1,0) + L(0,1) − L(0,0) − L(1,1).

A + B + I is exactly L(0,0) − L(1,1). When no prior paid
observation adds a matching key beyond the training set, both B
and I are individually zero. Improvements on this stratum are due to
changed counts. They need not persist on new tasks.

If improvement over any reference is G, extra wire length is w and
reads are n, strict profit requires G > b w + p n at per-byte and
per-read rates b,p with all other costs set to zero. If n>0 the
reported positive rate threshold at b=0 is G/n when G>0. Otherwise
the report leaves this threshold empty. The static benchmark with
minimum observed total loss across both topologies is a retrospective
comparison. It cannot select a topology on a fresh stream.
