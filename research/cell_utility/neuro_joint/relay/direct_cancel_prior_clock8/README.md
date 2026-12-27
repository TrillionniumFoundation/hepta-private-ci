# Five exchanges can beat local learning and still lose to a free calendar

The primary policy used a fixed eight-count prior and chose
its exchange schedule before outcomes. The schedule optimizes
expected gains on the original quota-eight purchase subset
under an equal mixture of common and independent owner rates.
No new labels, pilots or independent holdouts were introduced.

On the full panel both orders select five exchanges instead
of 108. The fixed order uses boundaries 1, 5, 8, 13 and 19.
Reverse order uses 1, 4, 7, 11 and 17. Each boundary is
eight rounds apart on the underlying grid. A synchronized
run sends 3,220 bytes plus 1,272 for period uploads and
182 for bitmap dispatch in the cold implementation. The
original schedule sends 69,552 bytes. Skipping unchanged
prefixes alone uses 20,608 bytes plus the same setup and
retains every displayed forecast. These are application
bytes under the original healthy transport simulation.

## Actual public replay

Values are simulated improvements after cold setup, purchases
and wire costs. Paid evaluation credits the 128 full-panel
acquisitions or each side's own purchased subset. Complete
evaluation assumes a separate source verifies the rest for
free. Both deployments of the two sides pay independently.

|Scope|Paid vs local|Paid vs default|Complete vs local|Complete vs default|Complete vs informed|
|---|---:|---:|---:|---:|---:|
|Fixed full|1.355|−10.850|13.260|48.328|−5.890|
|Fixed side 0|−0.849|−11.658|4.771|16.197|−12.241|
|Fixed side 1|1.952|−8.806|3.786|15.365|−10.416|
|Fixed combined|1.103|−20.463|8.558|31.562|−22.657|
|Reverse full|2.312|−6.911|12.173|38.473|−15.745|
|Reverse side 0|1.551|−7.743|3.363|18.100|−10.337|
|Reverse side 1|1.957|−9.301|10.889|11.389|−14.392|
|Reverse combined|3.508|−17.044|14.252|29.489|−24.730|

The primary fails the predeclared acceptance rule. Against
its own free starting forecast the full complete margins are
4.985 and −4.870. Only 5 of 8 and 7 of 8 full-panel owners
respectively improve their raw paid scores over local, even
before assigning communication fees. A neutral prior leads
to larger gains over its own local learner, yet loses to
the free default on every paid subset. A weak starting point
can inflate the apparent value of pooling.

## Analytical sensitivity

For each appointment the common model gives expected pooling
gain G. The independent model gives expected pooling loss H.
The proof gives both formulas and exact dynamic programming
over exogenous exchange clocks. After cold setup, the primary
full schedules need common-model probability above 0.47241
and 0.47372 on paid cases. On complete cases these thresholds
rise to 0.54626 and 0.54637. No probability was fitted.

Optimizing the equal mixture for complete evaluation chooses
zero exchanges for the primary prior in all six independently
replayed panels. Carrying an explicit empty schedule still
costs 1,454 bytes on the full panel. A preinstalled local
learner avoids the setup. The actual complete scores in the
table show a benefit from the paid-optimized schedule versus
local on this archive. This observation cannot validate the
assumed mixture or predict benefit on new distributions.

## Reproduction

Run from research/cell_utility in the direct_cancel_read
environment with its TAU archive.

```sh
p=neuro_joint.relay.direct_cancel_prior_clock8
r=neuro_joint/relay/direct_cancel_prior_clock8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
  python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
  python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m unittest "$p.test_clock8" "$p.test_results"
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m "$p.report"
```

Both traversals reproduced the 265,668-byte score. An initial
unpublished report test mistakenly required identical
break-even thresholds before and after dropping idle messages.
The corrected test checks identical gross effects and weakly
lower cost and thresholds. The locked implementation and
selection did not change. Both traversals reproduced the
first score byte for byte, and all seven tests passed.
Three runs had median wall times of 0.562 s for preparation,
7.806 s for schedules and forecasts, and 3.432 s for audit.

Result margins and loss amounts are integer multiples of
1/(3125 × 2^36). Within each view, net entries compare
against default, informed and own starting calendar in that
order. Local and net margins use the warm schedule. Deduct
the indicated setup bytes at 0.00001 units each to recover
the bitmap-only or cold margin. Shared benefits, independent
harms and probability thresholds are exact fraction pairs.
