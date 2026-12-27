# Verification changes the sign of the result

The preset quota-eight synchronized learner fails the
acceptance test. All 48 quota by scenario cells lose to a
free default calendar when only purchased outcomes earn
incremental credit. With an external supply of every missing
label at no charge, the same comparison is positive in
42 of 48 cases. These counts reuse the same public archive,
overlapping scopes and two orderings. They are descriptive.

The main learner starts with the default calendar. Each
Cell buys up to eight statuses per eligible period, after
its own forecast. No booked pilot labels are used. Each
eight-round synchronization costs 644 bytes even after the
last purchase. The full panel has 128 purchases, 69,552
bytes and 5,424 unverified forecasts. The independent sides
together have 252 purchases and 75,992 bytes.

## Preset quota, in simulated service units

The first two margins in each scoring set compare against
the free default and a local learner buying identical labels.
The final column uses the stronger, retrospectively informed
calendar on the complete audit. All margins debit extra
acquisitions and communication.

|Deployment|Paid vs default|Paid vs local|Complete vs default|Complete vs local|Complete vs informed|
|---|---:|---:|---:|---:|---:|
|Fixed full|−12.200|0.270|43.251|20.441|−10.967|
|Fixed side 0|−12.747|−1.666|14.800|10.116|−13.637|
|Fixed side 1|−9.320|1.976|15.028|9.809|−10.753|
|Fixed combined|−22.068|0.310|29.829|19.925|−24.390|
|Reverse full|−8.782|1.562|42.126|12.142|−12.092|
|Reverse side 0|−9.093|0.496|15.906|9.683|−12.531|
|Reverse side 1|−9.757|2.600|13.306|11.381|−12.475|
|Reverse combined|−18.850|3.096|29.212|21.064|−25.007|

The two full paid gross improvements over the default are
1.29530 and 4.71337 before 12.8 for reads and 0.69552 for
communication. Even hindsight optimization of a single fixed
distribution per period allows only 3.31250 and 9.03125 on
these respective purchase subsets. That ceiling only covers
fixed rows. The earlier hard calendar is substantially weaker.
Against it, the primary gains 37.800 and 53.218 on the full
paid subsets. Results against all four free and equal-charge
fixed controls remain in results.json.

The fixed full synchronization benefit over local is 20.44050
with complete scoring. Of this, 20.17041 comes after local
purchase caps have been reached. The improvement is uneven.
Across 3,138 post-cap cases synchronization helps 682,
ties 17 and hurts 2,439. Reverse order has 1,033 wins and
2,105 losses, giving 10.58039 net additional points in
that same subset. Loss magnitudes matter. Later-date
predictions remain unchanged.

Paying for every missing label changes the two full complete
margins against the default to −499.149 and −500.274.
Reconstructing the research census alone also erases every
positive margin against the default, at 200 units per panel.
These are separate charges. The external service opportunity
and its eventual verification have to exist for the favorable
complete comparison to be realizable. No private outcomes,
payments or user requests were used.

## Reproduction

Use the environment and public archive in direct_cancel_read
and run from research/cell_utility. A selection pass can
access only the prescribed subset of status outcomes through
the decision procedure. After its receipt matches exactly,
a separate evaluation pass calls the read-only simulator for
22,208 cases across the orders and panels. Those labels are
shared only in the evaluation harness. The fixture itself is
trusted and in process.

```sh
p=neuro_joint.relay.direct_cancel_quota8
r=neuro_joint/relay/direct_cancel_quota8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
  python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
  python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_quota8" "$p.test_results"
python3 -B -m "$p.report"
```

The two catalogue traversals reproduced the prediction and
purchase commitments and all scores. Seven tests passed.
Three local runs had median wall times of 0.654 s for
fixture and census, 12.275 s for all purchases and forecasts,
and 6.514 s for the independent audit. Times include Python
verification. Monetary analogues use exact integer units
scaled by 3125 × 2^36. Read large integers without rounding.
The paired columns count synchronization wins, ties and
losses relative to the same-quota local learner.
