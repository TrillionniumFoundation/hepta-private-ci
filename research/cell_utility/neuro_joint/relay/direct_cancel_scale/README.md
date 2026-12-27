# More observations, more partitions and more copies

On this public simulator, adding training accounts often improves
forecasts. Splitting an unchanged roster into more Cells reduces
the largest local table and can make sharing look increasingly
valuable against a progressively weaker local control. It adds
no new keys. The shared predictor itself gets worse at every
doubling on the full held panel.

## Fixed roster

All 333 training accounts include 299 with reservations, 1,312
detail reads, 3,320 individual status reads and 2,553 unique
flight-date pairs. Each Cell retains at most one copy of each
pair. The dense count combines these locally distinct counts.
The central control retains one copy globally. The replica control
repeats every globally distinct key N times offline. No replica
or extra partition buys another status.

| Cells | Largest local table | Shared keys | Dense count | Ring bytes | Dense bytes |
|---:|---:|---:|---:|---:|---:|
| 1 | 2,553 | 0 | 2,553 | 0 | 0 |
| 2 | 1,578 | 345 | 2,898 | 92 | 92 |
| 4 | 855 | 472 | 3,089 | 184 | 276 |
| 8 | 491 | 537 | 3,200 | 368 | 644 |
| 16 | 284 | 572 | 3,271 | 736 | 1,380 |
| 32 | 183 | 583 | 3,294 | 1,472 | 2,852 |

The largest multiplicity rises to six. Each scheduled message
is serialized, decoded and charged with request and confirmation.
These are logical application bytes per panel including empty
transfers. No elapsed network or parallel processing speedup is
inferred.

Mean three-class Brier loss on 688 held reservations from 153
active accounts is below. Net is the **total** improvement of
dense over local on that partition, after charging 0.00001 per
byte.

| Cells | Local | Ring | Dense | Central | Replica | Dense net |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | .040026 | .040026 | .040026 | .040026 | .040026 | 0 |
| 2 | .040130 | .040093 | .040093 | .040026 | .040027 | .02449 |
| 4 | .040707 | .040408 | .040288 | .040026 | .040030 | .28591 |
| 8 | .042295 | .040215 | .040458 | .040026 | .040032 | 1.25778 |
| 16 | .043366 | .042381 | .040503 | .040026 | .040033 | 1.95539 |
| 32 | .050943 | .043237 | .040509 | .040026 | .040034 | 7.14973 |

The 32-Cell gain mostly reflects fragmentation of the local
control. Relative to one centrally deduplicated table, the
32-Cell dense mean loss rises by about 0.000483 before charging
communication. Every dense row has 671 correct top decisions
and zero incorrect confirmation suggestions. Equal-weighting
accounts reverses some comparisons. The dense account mean is
0.035253 at one Cell, 0.035044 at eight and 0.035068 at 32.
Going from 16 to 32 improves 132 accounts and worsens 21, yet
raises total Brier by 0.004187. At eight, ring improves only
38 accounts over dense and worsens 115 while improving their
total. These counts concern advisory probabilities.

The unseen subset of 325 reservations from 137 accounts combines
two separately installed tables. Its 206 and 119 tasks use no
flight number from the respective training side. The other 363
tasks appear only in the full panel.

| Cells | Local | Ring | Dense | Central | Replica | Dense net |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | .067593 | .067593 | .067593 | .067593 | .067593 | 0 |
| 2 | .066558 | .066826 | .066826 | .067593 | .067740 | −.08919 |
| 4 | .068833 | .068951 | .068407 | .067593 | .067829 | .13284 |
| 8 | .075011 | .072420 | .069477 | .067593 | .067878 | 1.78556 |
| 16 | .074446 | .071850 | .069547 | .067593 | .067904 | 1.56451 |
| 32 | .086987 | .072468 | .069556 | .067593 | .067917 | 5.60829 |

The first doubling improves the dense unseen loss relative to
one Cell, but local is better at that same count. At four Cells
direction 0 loses 0.20596 net and direction 1 gains 0.33880.
At eight, dense beats local up to approximately 0.001963 per
byte on full and 0.001396 on unseen. Ring has corresponding
cutoffs of 0.003889 and 0.001144. Processor and administrative
costs can only decrease these ceilings if they are additional.
The baseline here spends nothing on transmission. The central
and replica references have privileged pooled access.

## More accounts at eight Cells

Three nested digest orders include inactive accounts. Full and
unseen columns give the range of dense task means over orders.
The last roster is the same endpoint each time.

| Accounts | Active | Status reads | Unique keys | Full | Unseen |
|---:|---:|---:|---:|---:|---:|
| 21 | 19–21 | 167–218 | 161–212 | .039926–.042677 | .072384–.081562 |
| 42 | 40–41 | 392–488 | 378–459 | .039579–.040056 | .064969–.068759 |
| 84 | 77–80 | 803–883 | 751–815 | .039656–.041082 | .066742–.069623 |
| 167 | 149–153 | 1,658–1,711 | 1,448–1,494 | .039517–.041769 | .065347–.073903 |
| 333 | 299 | 3,320 | 2,553 | .040458 | .069477 |

All orders improve in both scopes going from 21 to 42 accounts.
Going from 42 to 84 worsens full in two orders and unseen in all
three. The final roster scores worse than the 42-account prefix
in all three orders on both scopes. There is no random sample
of new real users here. Overlapping orders, panels and prefixes
provide no independent replication. Prefix costs count the
observations supplied to that model. The research harness
reads the complete pilot once and filters it for all conditions.

## Checks

The two archive traversals match. Eight-Cell endpoint losses,
account means, top hits and mistaken confirmations reproduce
direct_cancel_graph. Five tests pass. The forecasting phase
reads 688 details with no held status lookup, commits 455,850
forecasts from 42,510 memoized inputs and precedes independent
scoring with 688 detail and 1,683 status reads. Three local
timings across all conditions took 1.99–2.44 s for fitting
and 8.29–8.86 s for forecasts, excluding independent scoring.

In results.json each metric vector contains task mean, account
mean, hits, incorrect confirmation suggestions, wire bytes,
total gross and net improvements over local, then account
wins/ties/harms against dense. The last two records compare
against the preceding account prefix and partition count,
using total improvement followed by wins/ties/harms. Null
denotes a missing comparison or unpriced control. Brier units
are rounded to trillionths after rational calculations.
Run from research/cell_utility with direct_cancel_read's TAU.

```sh
p=neuro_joint.relay.direct_cancel_scale
r=neuro_joint/relay/direct_cancel_scale
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" fit "$TAU" "$i" | cmp - "$r/fit.json"
    python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
    python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_scale" "$p.test_results"
python3 -B -m "$p.report"
```
