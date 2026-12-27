# Correcting duplicate counts without sending keys

With eight Cells the full correction lowers the average count
error on the 15 alternative assignments from 645.93 to 128.47.
Mean aggregate task gain is positive but small. With 32 Cells,
every correction has a negative mean net task gain on full
and combined unseen, even where most individual assignments win.
Counting accuracy and task utility can diverge.

## Information and accounting

The same 1,312 pilot details and 3,320 status reads provide
2,553 distinct flight-date keys. After dropping within-account
duplicates there are 3,316 account-key observations. Per key,
the numbers observed by one through six accounts are 1,960,
448, 124, 18, 2 and 1. The only upward content is the signed
aggregate by period and class plus fixed control fields.
The verifier uses pooled observations offline to check errors.
No record lists leave the simulator. The aggregates have no
privacy guarantee.

Every sampled configuration fits the 24-bit per-field format.
The cost is 644 bytes for eight Cells or 2,852 for 32 per panel,
including the schedule's request, response and confirmation.
Combined unseen needs two panels. All compared sums share
these fees, so gross and net gains coincide at the stipulated
0.00001 per extra byte. This does not imply a universal fixed
width. See direct_cancel_repeat_cov24 for the rare placement
that forces an extra 45 bytes on the deepest path. The earlier
eight-Cell exact compressed union sends a median 8,753 bytes on
full and 4,395 plus 5,345.5 separately in the unseen directions,
using a different protocol that conveys exact key lists.

## Paired results

Each gain is total three-class Brier reduction versus the
uncorrected dense rule on the same assignment. Count error
is the sum of absolute errors after clipping to the pilot
budget. For unseen it adds the two direction errors separately.
Columns labeled 0 use the original partition. Mean, minimum
and wins use only the 15 alternatives. The method called full
uses r=N, half uses r=N/2, second and third truncate the signed
binomial expansion at those orders, and cap limits the local
observer count to two before applying the full formula.

| Cells | Scope | Method | Error 0 | Gain 0 | Mean error | Mean gain | Minimum gain | Wins |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 8 | all | full | 399 | 0.43355 | 128.47 | 0.04407 | -1.07319 | 10 |
| 8 | all | half | 299 | 0.22584 | 342.33 | 0.13246 | -0.34738 | 13 |
| 8 | all | second | 207 | 0.55421 | 218.20 | 0.11929 | -0.97682 | 11 |
| 8 | all | third | 145 | 0.43856 | 128.47 | 0.04407 | -1.07319 | 10 |
| 8 | all | cap | 154 | 0.52606 | 170.73 | 0.10041 | -1.00057 | 11 |
| 8 | unseen | full | 421 | 1.35611 | 179.00 | 0.50223 | -1.69470 | 11 |
| 8 | unseen | half | 299 | 0.57795 | 345.53 | 0.28578 | -0.50723 | 11 |
| 8 | unseen | second | 211 | 1.43544 | 238.73 | 0.55997 | -1.60798 | 11 |
| 8 | unseen | third | 219 | 1.36082 | 179.00 | 0.50223 | -1.69470 | 11 |
| 8 | unseen | cap | 158 | 1.41714 | 187.13 | 0.54511 | -1.63062 | 11 |
| 32 | all | full | 1141 | -2.13866 | 520.73 | -0.90990 | -6.98858 | 8 |
| 32 | all | half | 677 | -0.05067 | 407.27 | -0.06548 | -1.54880 | 10 |
| 32 | all | second | 117 | -1.45726 | 254.87 | -0.83642 | -6.98858 | 9 |
| 32 | all | third | 1141 | -2.13866 | 520.73 | -0.90990 | -6.98858 | 8 |
| 32 | all | cap | 180 | -1.53922 | 233.93 | -0.84395 | -6.98858 | 9 |
| 32 | unseen | full | 1178 | 3.56345 | 603.13 | -0.26392 | -10.33358 | 10 |
| 32 | unseen | half | 685 | 2.52577 | 423.40 | -0.80650 | -10.44731 | 10 |
| 32 | unseen | second | 280 | 3.86081 | 327.40 | -0.22065 | -10.33358 | 11 |
| 32 | unseen | third | 1178 | 3.56345 | 603.13 | -0.26392 | -10.33358 | 10 |
| 32 | unseen | cap | 217 | 3.80669 | 303.93 | -0.22706 | -10.33358 | 11 |

On the original eight-Cell partition every correction improves
the full and combined unseen totals. On direction 1 alone the
full correction loses 0.008533. Moving to 32 Cells, the original
full correction loses 2.138658 on the full panel, improves the
combined unseen result by 3.563454, and loses 0.628337 on
direction 1. The fixed assignment never substitutes for the
other fifteen in these averages.

| Cells | Method | Mean gain, direction 0 | Mean gain, direction 1 | Worst 0 | Worst 1 |
|---:|---|---:|---:|---:|---:|
| 8 | full | 0.71111 | -0.20887 | -1.55616 | -0.70379 |
| 8 | half | 0.34540 | -0.05962 | -0.47345 | -0.22933 |
| 8 | second | 0.75959 | -0.19961 | -1.47032 | -0.70450 |
| 8 | third | 0.71111 | -0.20887 | -1.55616 | -0.70379 |
| 8 | cap | 0.74699 | -0.20188 | -1.49159 | -0.70431 |
| 32 | full | -0.10485 | -0.15907 | -10.33152 | -3.25831 |
| 32 | half | -0.83681 | 0.03031 | -10.44660 | -0.07995 |
| 32 | second | -0.06087 | -0.15978 | -10.33152 | -3.25831 |
| 32 | third | -0.10485 | -0.15907 | -10.33152 | -3.25831 |
| 32 | cap | -0.06739 | -0.15967 | -10.33152 | -3.25831 |

At 32 Cells, the capped variant improves 13 of 15 alternatives
in direction 0, yet its average there is −0.06739. Its worst
loss exceeds 10.33. These are overlapping reassignments of the
same archive, not independent new user cohorts. No assignment
or correction has been chosen for deployment from these losses.

## Clipping, checks and reproduction

The only clipping occurred on the 32-Cell direction 0 panel.
Across the 16 assignments and five corrections, 26 fits had
a negative field, 30 fields in total. No field exceeded the
upper limit. On the original assignment the full correction's
direction 0 absolute error fell from 180 to 173 after clipping.
Raw per-key unbiasedness under the mathematical assumptions
does not carry through clipping or probability normalization.
The full and third-order results coincide whenever no group
of more than three observers of a key shares a Cell.

Five tests pass. Both archive traversals agree byte for byte.
The original dense and central endpoints match the previous
study. Forecasting reads 688 details and caches 11,548 inputs,
followed by an independent audit with 1,683 status reads.
Three local replays took 1.86–2.29 s for all pilot conditions
and 1.86–1.99 s for forecasting. Network timing, retries and
processor prices are excluded.

Training report vectors contain wire bytes, absolute errors
before and after clipping, signed errors before and after,
numbers clipped low and high, and maximum signed field width
in bytes. Score vectors contain total loss, gross gain, bytes,
net gain and final count error. Brier quantities use integer
trillionths. Use the same TAU path as direct_cancel_read and
run from research/cell_utility.

```sh
p=neuro_joint.relay.direct_cancel_occurrence24
r=neuro_joint/relay/direct_cancel_occurrence24
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" fit "$TAU" "$i" | cmp - "$r/fit.json"
    python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
    python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_occurrence24" "$p.test_results"
python3 -B -m "$p.report"
```
