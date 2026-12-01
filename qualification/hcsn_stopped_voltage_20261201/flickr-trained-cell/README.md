# Directly learned hidden input projections for three-view Flickr8k retrieval

The first CCA learns 13,184 input coefficients from all 30,000 matched training
triples, decomposed into eight frame contributions whose sum recovers the
16-coordinate canonical skip. A second direct CCA learns the output after eight
steps of the recurrent cell. Native, dormant and smooth arms receive the same
144-dimensional skip-plus-state features. Three fixed changes of basis examine
sensitivity of the nonlinear cell. All fits were sealed before scoring. Results
on this historical research test set are conditional on the three specified bases.

| Two-step model | R@1 | R@10 | MRR | NLL |
|---|---:|---:|---:|---:|
| Learned directions, native securities | 0.2422% | 2.0500% | 0.01164 | 7.80758 |
| Same learned directions, dormant securities | 0.2411% | 2.1589% | 0.01182 | 7.79750 |
| Same learned directions, generic smooth channels | 0.2422% | 2.0433% | 0.01163 | 7.80797 |
| Canonical skip alone, second CCA | 0.1533% | 1.9856% | 0.01113 | 7.77044 |
| Frozen random input directions, native securities | 0.1867% | 1.6167% | 0.00975 | 7.87228 |
| Single CCA on raw ordered descriptors | 0.1767% | 1.9400% | 0.01124 | 7.81713 |
| Historical million-parameter HCSN, BP endpoint | 0.4822% | 4.2556% | 0.02065 | 7.01058 |

The learned native pipeline improved R@10 over frozen random input directions
by 0.4333 percentage points [0.1467, 0.7256] and NLL by 0.06470 in the favorable
direction [0.04031, 0.08961]. This comparison also changes the readout inputs
by adding the canonical skip. In the common-skip controlled comparison, the
dormant model had better retrieval and NLL than native. Native minus dormant
was -0.1089 R@10 points [-0.2200,-0.0022] and +0.01007 NLL [0.00657,0.01362].
The native and smooth differences were +0.0067 R@10 points [-0.0589,0.0722]
and -0.00039 NLL [-0.00186,0.00106]. Native minus the historical BP endpoint was
-2.2056 R@10 points [-2.6044,-1.8022] and +0.7970 NLL [0.7669,0.8267].
Intervals are marginal paired photo-bootstrap intervals; several metrics and
contrasts were examined.

For native, direction-specific R@10 was 5.000% image→text, 4.040% text→image,
0.933% image→speech, 1.173% speech→image, 0.633% speech→text and 0.520%
text→speech. The warm process took 2.815 s for the common stage-one fit and
save. Charging that same cost to each native fit gives 3.481 s on average.
The full 12-model program, including complete data decode, pricing checks,
scoring, persisting arrays, and bootstrap inference, took 21.352 s on one ROG
CPU core. The prior BP comparison reports its own hardware and training budget.

The first-stage directions and second-stage weights were learned using paired
cross-view information without backpropagation. The state law and its two native
security functions were fixed. The favorable change over random directions does
not isolate native pricing. The matched no-price and generic smooth arms test
that attribution directly.

The outputs directory holds the original sealed weights, per-photo direction
tables, timings, comparisons and score replay. The held-embeddings directory
holds the full f and z arrays for all twelve fits. Cold reconstruction on a
different CPU reproduced the SHA-256 of every original f and z archive bit for
bit, all 72 ranking tables exactly, and individual-photo NLL within 4.77e-6
using a separate gallery-order scorer. For execution, keep the sibling
flickr-direct-cell directory beside this folder. Run `trained_cell.py` with
the verified carrier and destination, and `replay.py` with the carrier, sealed
result directory, and destination for the held embeddings.
