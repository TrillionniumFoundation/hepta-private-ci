# Receiver-local weighting improves a mixture but trails the best pure alternative

The four-way learner improves on the uniform mixture on full
and combined unseen in both orders, yet loses to the strongest
separately priced pure deployment in every required scenario.
It also loses to projected gradient on both aggregate panels.
The proved regret cap does not certify positive net value.

## Paired scores

The fixed public simulator contains 688 held tasks. Unseen
combines two separate pilots and 206 plus 119 tasks, with
the respective flight numbers excluded from their pilot.
Cases recur in the reverse within-receiver digest order.
Weights are chosen locally before each label and reset per
receiver, order and panel. Only the learner's own paid label
affects its mixing update.

Arms 0 and 1 use the ring and dense pilots with local updates.
Arms 2 and 3 respectively add external increments every eight
rounds. Scores are total net Brier reductions against the
best separately priced pure arm of the four, at 0.00001 per
byte. Each comparison uses the same quantized probabilities.
Wrong uses cyclically moved labels for the mixing update only.
Lag delays mixing feedback one decision. Gradient projects an
ordinary Euclidean step of 1/8 on the weight simplex. These
controls still pay for every local status.

| Order | Scope | η=1/4 | η=1/8 | Uniform | Wrong | Lag | Gradient |
|---|---|---:|---:|---:|---:|---:|---:|
| fixed | all | -0.348956 | -0.351267 | -0.353653 | -0.341677 | -0.353337 | -0.344354 |
| fixed | side0 | -0.422046 | -0.427484 | -0.432947 | -0.437121 | -0.426826 | -0.411117 |
| fixed | side1 | -0.119824 | -0.119022 | -0.118203 | -0.119374 | -0.119728 | -0.121465 |
| fixed | unseen | -0.273395 | -0.278031 | -0.282674 | -0.288020 | -0.278079 | -0.264107 |
| reverse | all | -0.239622 | -0.241595 | -0.243541 | -0.234822 | -0.242744 | -0.236132 |
| reverse | side0 | -0.777832 | -0.782764 | -0.787724 | -0.795691 | -0.779964 | -0.767845 |
| reverse | side1 | -0.099381 | -0.098559 | -0.097714 | -0.100540 | -0.099351 | -0.101039 |
| reverse | unseen | -0.651599 | -0.655710 | -0.659825 | -0.670618 | -0.653702 | -0.643271 |

The four-way quarter step beats **both** local-only endpoints on
the two aggregate panels. Its smaller net gain is 0.122780 and
0.081659 on full, 0.165318 and 0.450580 on combined unseen.
The stronger synchronized endpoint 2 changes the conclusion.
Against it, the quarter step worsens six of eight receivers on
full in both orders and eight of sixteen receiver-groups on
combined unseen in both orders. Direction 0 reverse worsens
seven of eight. No global charge is apportioned to individual
receivers in these win counts.

Even at zero byte price the quarter-step gains against the
best singleton are −0.344356 and −0.235022 on full, −0.264195
and −0.642399 on combined unseen. Cyclically wrong mixing labels
beat the true mixing labels in both full orders but do worse
on combined unseen. These negative controls on correlated
replays do not establish that wrong labels are preferable.

## Support and communication

The bill includes the required pilot tables and at most one
shared update stream. Worst is the least paid gain against
the best pure endpoint among all four, over full, combined
unseen and each direction in both orders.

| Quarter-step support | Full bytes | Unseen bytes | Worst |
|---|---:|---:|---:|
| 0123 | 9200 | 5520 | -0.777832 |
| 01 | 828 | 1656 | -1.275434 |
| 23 | 9200 | 5520 | -0.311671 |
| 02 | 8740 | 4600 | -0.668125 |
| 13 | 9016 | 5152 | -1.050494 |

The synchronized pair 23 gains 0.051168 net on fixed combined
unseen but loses 0.172108 in reverse. None of these quarter-step
rules dominates all scenarios. There is no adaptive selection
of support or learning rate in this study.

## Numerical audit

On the four-way support the quarter update changes 2,018 of
2,026 weight vectors, including terminal updates. Every observed
post-update mass is between 3,561,143 and 4,567,523 of 16,777,216.
A movement can arise from conservative rounding alone.
EQUIVALENCE.md gives a counterexample and the exact gradient
identity. At uniform weights the real-arithmetic quarter update
takes a tangent step of 1/(4K) for support size K. For K=2
this matches the initial projected-gradient step of 1/8 in
the interior. For K=4 it is half that size. One cannot attribute
a loss gap to the use of a direct formula alone.

The largest absolute cumulative endpoint loss change from
quantization is about 0.000031. The paid comparisons against
unquantized endpoints retain the four-way quarter-step signs.
Receiver-specific hindsight gaps are 0.856691 and 0.990789 on
full, well within the loose analytical cap of about 44.44 for
eight independent four-way learners. The certificate covers the
settled stream and receiver-specific comparators within the
support. It does not imply improvement to every receiver.

## Replay and cost boundary

Each deployment uses 1,312 pilot detail and 3,320 pilot status
reads. Per order the full local feedback uses 1,215 fresh
statuses, with 326 and 179 on the two directions. A replay
first verifies the prior commitment, then reproduces the
orders for the new policies. Thus the research harness pays
twice for 688 held details and 3,440 statuses across its two
forecast passes. Independent scoring adds another 688 details
and 1,683 statuses. Prices exclude acquisition costs common to
all compared deployments, compute and external networking.
Three complete local verification and selection passes take
27.77–29.98 s each. They include pilot, old replay, exact
cross-checks and all control paths. Seven tests and byte-identical
traversal checks passed.

In results.json the endpoints are ordered 0 to 3. Gross and
net gains and rounding errors use integer trillionths. Points
and receiver-oracle differences use 2^−36 units. Receiver arrays
store wins, ties, harms and worst signed gain in those units.
The maximum individual probability error is a rational pair.
Use direct_cancel_read's TAU from research/cell_utility.

```sh
p=neuro_joint.relay.direct_cancel_wealth18
r=neuro_joint/relay/direct_cancel_wealth18
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
    python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_wealth18" "$p.test_results"
python3 -B -m "$p.report"
```
