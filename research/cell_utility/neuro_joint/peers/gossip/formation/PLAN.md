# Can past local graph losses choose a ring without source labels?

This is a new chronological split of an already exposed panel. No new users or
holdout. Use the original blinded order. During tasks 0..56 each of eight
clients fits only its own 12-graph losses. No peer traffic or source fields.
At the barrier before t=57, quantize cumulative squared losses divided by 57
to 12 nearest-even uint16 values (a missing task contributes zero). A trusted
single coordinator sees these eight vectors, no individual examples in its
selection interface. It reconstructs exponential weights p_i at learning rate
1/2 from the quantized mean losses L_i scaled by 57. Minimize the sum over
undirected ring edges of (L_i−L_j) dot (p_j−p_i), the symmetric transfer cost
for a randomized graph under this summary. Enumerate 2520 cycles, rank slots
by packet content to break ties independently of the original slot order.
Require distinct summaries for an identifiable choice, otherwise fall back
to local and report failure. No use of evaluation accuracy, teacher tags,
source counts or the number of cross-source edges in selection.

Send each client only two neighbor indices. Freeze this ring for t=57..113.
Keep live local weights, initialize the tracker at current self and the
two-way trust prior uniformly. Directly exchange before t=57+floor(56r/R)
for r=0..R−1. Each ring has R=24, periodic all-to-all R=7. Use the same
dynamic average, simplex readout and post-task trust updates as the preceding
gossip study. The communication cap is 392 × 115 = 45,080 bytes. Ring frames
cost 384 × 115 = 44,160, plus 8 × (19+24) and 8 × (19+2) bytes for selection.
Include the separate fixture costs and the coordinator's search work.
Physical descriptors and the fixture remain trusted infrastructure.

Run learned ring, original sorted ring, periodic full exchange and independent
self in actual processes. Also recompute all 2520 fixed rings offline, keeping
stream identity for scores, and compare against the mean loss and accuracy
of a uniformly random fixed ring. Require agreement with the two live ring
forecasts and scores within 1e−12. Audit equivariance to slot renaming and
suffix-label changes. Report realized source mixing only after selection.
Require strict reductions in mean task Brier on both sources versus each of
the four controls, paired 95% whole-task intervals below zero over 4,000
resamples and no lower accuracy. Report the finite census percentile and
all failures. This is a one-time centralized topology decision followed by
direct exchange. No evidence of autonomous open membership or privacy.
