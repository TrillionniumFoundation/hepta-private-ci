# A price barrier even with the class totals supplied

With only purchased requests scored, the free default calendar
beats even the best causal conditional-mean forecasts after
costs in all 144 combinations of law, order, scope and quota.
This covers both local and synchronized information. The
largest expected gross improvement per purchased status
across the two receivers is 0.095303 rounded, below the 0.1
read charge before paying for any bytes. That maximum occurs
on side 0 at quota eight with separate owner histograms.

The comparison changes if missing outcomes eventually become
observable to an external evaluator at zero cost. Both ideal
receivers then beat the free default in 132 of 144 settings.
Neither beats its own informed fixed prior after costs in
any setting. Charging for missing labels or constructing
the census also eliminates every win over the default.
These counts are exact comparisons under specified laws.
The 144 settings overlap and do not provide independent
observations. Knowing the histogram is itself an optimistic
assumption.

## Extra information supplied by synchronization

Owner-specific permutations and independent draws leave
the ideal receiver's conditional mean unchanged by remote
counts. The incremental return is always minus the wire
charge under these laws. Pooling the random permutation
within a period allows a positive gross return.

|Quota|Paid wins over local out of 8|Complete wins over local out of 8|Paid margin range|Complete margin range|
|---|---:|---:|---:|---:|
|1|0|0|−0.75675 to −0.35245|−0.68789 to −0.31606|
|2|0|0|−0.74623 to −0.34662|−0.65901 to −0.27276|
|4|0|0|−0.69160 to −0.31633|−0.61719 to −0.16500|
|8|0|5|−0.66087 to −0.08236|−0.51529 to 0.24279|
|16|6|6|−0.46322 to 1.66013|−0.19564 to 2.09422|
|32|8|8|1.08295 to 2.54264|1.10827 to 2.59129|

The margins count the full synchronized wire load at
0.00001 units per byte. Under pooling at quota eight the
fixed full stream needs a byte price strictly below about
0.000000501 on paid requests and 0.000002591 on complete
evaluation. The reverse side-0 complete case misses by only
0.000486 total units. Its continuous break-even byte price
is about 0.000009988. All strict verdicts survive the Q18
rounding bound. Exact fractions are stored in results.json.
The report emits exact price thresholds without relying on
the rounded numbers above.

## What must reach a receiver?

In the two supported categories, suppose a receiver already
knows the total counts h0 and h1, its local exposure L and
the remote exposure m. Put N=h0+h1. One fresh aggregate
of the remote category count modulo

    1 + min(m, N−L−m, h0, h1)

is sufficient and achieves the smallest worst-case fixed
width for that single summary. The local count determines
the decoding interval. The sender need not know the local
class count. This bound assumes no useful cached summary
and a sender that has already aggregated the remote counts.
It does not cover the cost of obtaining the totals or
the exposure clock.

On fixed full at quota eight, 2,326 of 5,552 requests need
zero bits for this statistic under pooling. Of the other
requests 3,187 use six bits and 39 use fewer. Of the
128 paid requests, 40 require zero bits. The width counts
in results.json describe individual possible queries.
Summing them would ignore message reuse. All economic tests
charge the original 644 bytes per full tree exchange.

## Reproduction

Use the Python setup and archive from direct_cancel_read.
Start in research/cell_utility.

```sh
p=neuro_joint.relay.direct_cancel_ceiling8
r=neuro_joint/relay/direct_cancel_ceiling8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
  python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_ceiling8" "$p.test_results"
python3 -B -m "$p.report"
```

Both archive traversals reproduced the 154,494-byte result.
Eight tests passed, including exact small permutation means
and every integer interval and code through N=13. Median
wall times over three local runs were 0.601 s for the census
and 2.516 s for the clocks and rational analysis. No status
queries were needed beyond the previously released histograms.
The diagnostic laws do not assert that the archive order
was random, or that future prices and outcomes follow them.
