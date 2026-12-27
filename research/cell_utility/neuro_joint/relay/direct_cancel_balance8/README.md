# A positive aggregate can leave three Cells worse off

A signed, integer replay of 5,552 public catalogue requests
with the eight-Cell ring pilot and eight-round synchronization
in direct_cancel_shift8. Prices, the hard calendar, forecasts
and paid observations are fixed. All quantities below use
simulated service units. There are no live commitments.

## Comparison with the equally trained local learner

No redistribution leaves 3 of 8 Cells below their own local
alternative on the full stream in either order. Separate
side runs also leave 3 of 16 accounts below their local
alternative in each order. With a single 336-byte closing
settlement per panel all accounts finish ahead. Collecting
at closing still requires temporary balances.

|Stream|Net before sharing|Losses at affected Cells|Reserve without sharing|Reserve at close|Reserve every 32|Reserve every 8|
|---|---:|---:|---:|---:|---:|---:|
|Fixed full|5.06458|0.68400|3.67610|3.67686|1.79233|1.55545|
|Fixed side 0|6.00379|0.96729|2.93419|2.93419|2.55106|1.18632|
|Fixed side 1|2.15730|0.96449|2.80114|2.80190|2.26485|2.13265|
|Fixed combined|8.16109|1.93177|5.73532|5.73608|4.81591|3.31897|
|Reverse full|3.55858|1.46622|4.94780|4.94780|2.72385|1.87441|
|Reverse side 0|5.58539|2.49396|3.93176|3.93252|2.79211|1.50274|
|Reverse side 1|2.16939|0.30425|1.47908|1.47908|1.22992|0.90284|
|Reverse combined|7.75478|2.79821|5.41084|5.41160|4.02203|2.40558|

The reserve columns sum the per-Cell realized prefix deficits
for each fixed method. These computations use hindsight.
The full fixed stream's 0.02225 pooled lower bound with no
redistribution fees assumes unrestricted costless internal
balance movement. The corresponding safe initial provision
without knowing future outcomes is 11,104.69552 using the
loose schedule-only floor in PROOF.md. Even the lowest realized
figure in the table is strictly positive.

Full-stream early redistribution consumes 9,408 extra bytes
every 32 rounds or 36,624 every eight, counting the final
partial block. Eight-round net gains fall to 4.69834 and
3.19234. Combined streams debit each side independently,
with 10,080 and 40,320 bytes respectively. Costs include
all request, echo and confirmation fields. The model assumes
preinstalled endpoints, an agreed schedule and a trusted
simultaneous posting operation. A simulated missing final
confirmation spends all 336 bytes and cannot post.

## Comparison with a free fixed rule

On the full stream every Cell loses against the externally
supplied hard calendar even before any equalization charge.
No internal transfer covers the aggregate deficits of
876.22868 and 877.86699. Running the two pilots separately
raises the deficits to 1,411.11710 and 1,411.48316.
Charging only the service tariff instead gives 9,429.77132
and 9,428.13301 net on the full stream, with 532.80368
needed before the first outcomes arrive. These are mutually
exclusive contracts. The absolute service credits do not
establish buyer willingness to pay the incremental price.

## Reproduction

Use the public archive and Python environment in
direct_cancel_read. Run from research/cell_utility.

```sh
p=neuro_joint.relay.direct_cancel_balance8
r=neuro_joint/relay/direct_cancel_balance8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
  python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_balance8" "$p.test_results"
python3 -B -m "$p.report"
```

Both traversals reproduced the same 73,631-byte output.
Eight tests passed. The medians of three local wall-clock
runs were 22.694 s for fixture, pilot and forecast replay
and 1.603 s for all ledgers and checks. No transport latency,
real payments or cost of capital were measured. Monetary
analogues in results.json are signed integers scaled by
3125 × 2^36. Use an integer parser to retain exact values.
