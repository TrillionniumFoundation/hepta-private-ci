# Sparse bitmap estimates improve aggregate loss but miss a subgroup

Across all 16 maps the 128- and 512-bit expected-occupancy
estimates improve the combined unseen score after communication
charges for both eight and 32 Cells. Every estimated variant
loses on direction 1, including the smallest maps. That direction
also loses under exact pooling. The 512-bit raw occupancy control
can improve its loss despite a less accurate count table.

## Shared maps

Each row averages the 16 fixed maps. Error is total absolute
count error across fields and separately installed panels relative
to the centrally deduplicated training table. Gross is total
Brier improvement over unadjusted local deduplication summed
across Cells. Net deducts the extra application bytes at 0.00001
per byte. Worst is the least net gain over maps. Wins count
strictly positive net gains out of 16. Byte counts include
requests, replies, acknowledgments, discarded partial sketches
and final distribution. They are the same across estimators
and map choices at a fixed width.

| Cells | Scope | Bits per field | Bytes | Error | Gross | Net | Worst | Wins |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 8 | Full | 32 | 724 | 647.00 | 0.00000 | -0.00080 | -0.00080 | 0 |
| 8 | Full | 128 | 1044 | 633.63 | 0.10675 | 0.10275 | -0.10900 | 14 |
| 8 | Full | 512 | 2756 | 630.75 | 0.11070 | 0.08958 | 0.01201 | 16 |
| 8 | Unseen | 32 | 1452 | 644.88 | 0.38067 | 0.37903 | -0.87163 | 10 |
| 8 | Unseen | 128 | 2168 | 634.81 | 0.71957 | 0.71076 | 0.49027 | 16 |
| 8 | Unseen | 512 | 5640 | 518.00 | 0.71403 | 0.67051 | 0.49130 | 16 |
| 8 | Side 0 | 32 | 724 | 265.88 | 0.54847 | 0.54767 | -0.62009 | 10 |
| 8 | Side 0 | 128 | 1076 | 262.38 | 0.87327 | 0.86895 | 0.64770 | 16 |
| 8 | Side 0 | 512 | 2820 | 213.94 | 0.79570 | 0.77394 | 0.62922 | 16 |
| 8 | Side 1 | 32 | 728 | 379.00 | -0.16779 | -0.16863 | -0.31100 | 0 |
| 8 | Side 1 | 128 | 1092 | 372.44 | -0.15371 | -0.15819 | -0.33857 | 0 |
| 8 | Side 1 | 512 | 2820 | 304.06 | -0.08167 | -0.10343 | -0.15406 | 0 |
| 32 | Full | 32 | 3256 | 741.00 | 0.00000 | -0.00404 | -0.00404 | 0 |
| 32 | Full | 128 | 4932 | 727.63 | 0.10860 | 0.08780 | -0.12270 | 14 |
| 32 | Full | 512 | 12260 | 724.75 | 0.11242 | 0.01834 | -0.05909 | 10 |
| 32 | Unseen | 32 | 6488 | 738.88 | 0.38127 | 0.37343 | -0.87806 | 10 |
| 32 | Unseen | 128 | 9672 | 728.81 | 0.72051 | 0.68083 | 0.45995 | 16 |
| 32 | Unseen | 512 | 22728 | 587.00 | 0.73955 | 0.56931 | 0.39010 | 16 |
| 32 | Side 0 | 32 | 3224 | 311.88 | 0.54908 | 0.54536 | -0.62309 | 10 |
| 32 | Side 0 | 128 | 4724 | 308.38 | 0.87389 | 0.85517 | 0.63398 | 16 |
| 32 | Side 0 | 512 | 10916 | 248.94 | 0.80817 | 0.72753 | 0.58281 | 16 |
| 32 | Side 1 | 32 | 3264 | 427.00 | -0.16782 | -0.17194 | -0.31431 | 0 |
| 32 | Side 1 | 128 | 4948 | 420.44 | -0.15339 | -0.17435 | -0.35415 | 0 |
| 32 | Side 1 | 512 | 11812 | 338.06 | -0.06862 | -0.15822 | -0.20885 | 0 |

Before adjustment, full counts exceed the 2,553 distinct keys
by 647 at eight Cells and 741 at 32. The baseline sends 644 and
2,852 bytes per panel respectively. At 32 bits per active field,
the full-panel root correction has zero effect for every map,
while partial maps still consume 80 and 404 bytes. The unseen
subset combines separately trained direction 0 and 1 tables,
with 206 and 119 tasks. A field discarded in full can remain
active after separating training keys by direction. The 363
other tasks contribute only to the full panel.

## Same-wire controls

For 512 bits, mean **net** gains of the estimated count, raw
occupied count and party-scoped negative control are shown
below. The latter removes shared key identity. Raw occupancy
retains the lower bound from the summed counts.

| Cells | Scope | Estimated | Raw | Scoped |
|---:|---|---:|---:|---:|
| 8 | Full | 0.089579 | 0.006901 | -0.048680 |
| 8 | Unseen | 0.670505 | 0.975214 | -0.143487 |
| 8 | Side 0 | 0.773936 | 0.901291 | -0.125106 |
| 8 | Side 1 | -0.103431 | 0.073923 | -0.018380 |
| 32 | Full | 0.018337 | -0.063692 | -0.157241 |
| 32 | Unseen | 0.569309 | 0.874019 | -0.202675 |
| 32 | Side 0 | 0.727530 | 0.854883 | -0.119175 |
| 32 | Side 1 | -0.158220 | 0.019136 | -0.083501 |

At eight Cells the raw 512-bit control increases direction 1
count error from 379 to 422.81 on average. It still improves
net Brier for all 16 maps, with minimum 0.036144. At 32 Cells
this holds for 13 maps and fails for three. Raw occupancy
systematically confounds collisions with repeated observations.
Neither the higher score nor lower count error alone identifies
the better strategy for another archive. No map or estimator
was chosen for deployment after seeing labels.

## Prior exact union and costs

The earlier direct_cancel_union eight-Cell star sends a median
8,753 bytes for full, and 4,395 and 5,345.5 separately for
directions 0 and 1 with compressed exact key lists. The current
512-bit tree sends 2,756 and 2,820 and 2,820 respectively,
recovering approximate category totals only. The corresponding
exact pooling gross gains are 0.296957, 0.676990 and −0.064491.
Those earlier rotations used a different message schedule.
These dimensions cannot be compared as equal privacy or latency
contracts. Public masks can disclose key membership.

Pilot reconstruction reads 1,312 details and 3,320 statuses
once per traversal. Prediction reads 688 details, no held
statuses, and commits every forecast, caching 15,342 distinct
inputs. Independent scoring reads 688 details and 1,683
statuses. Five tests pass. Reverse traversal reproduces the
same pilot, forecast and evaluation bytes. Three local timing
runs including all modes and maps took 9.10–10.54 s for
training and 3.23–3.73 s for forecasting. Accounting excludes
compute charges and external transport. Retained maps are
paired on the same archived accounts and outcomes.

The score vectors contain total loss, gain over dense, gain over
the centralized reference, bytes, net gain over dense and count
error. Brier terms are integer trillionths. Centralized access
is unpriced. To reproduce with the direct_cancel_read TAU
from research/cell_utility run

```sh
p=neuro_joint.relay.direct_cancel_bitmap
r=neuro_joint/relay/direct_cancel_bitmap
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" fit "$TAU" "$i" | cmp - "$r/fit.json"
    python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
    python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_bitmap" "$p.test_results"
python3 -B -m "$p.report"
```
