# The synchronized update helps its own local baseline but fails the stronger test

On 5,552 flight-date keys absent from every reservation, the
prespecified ring pilot with eight-round updates and prior
strength capped at eight beats its own local-only counterpart
in all eight billed comparisons. It beats all six original
count baselines in only **three of eight** scenarios. The
specified acceptance rule fails. The direct formula and two
gradient updates coincide exactly on every nonempty batch.
A different logit update loses to the primary in all eight
matched comparisons. These observations concern a small
categorical learner on a public simulator.

## New keys, familiar source

The catalogue contains 9,000 keys across 300 flight numbers
and 30 dates. Its 2,000 reservations use 3,448 keys. Removing
them leaves 5,552 keys with 3,093 before the advisory date,
173 on that date and 2,286 later. All 300 numbers occur in
the pilot. The two disjoint-number experiments reuse the
same 5,552 targets but fit on the opposite numbers only.
Direction 0 contains 2,882 requests across 160 flight numbers,
direction 1 contains 2,670 across 140. Initial training has
zero flight-number overlap with the respective test side.
Later paid updates from that side can include the same number
on another date. The full and combined tests are dependent.

The task predicts departed, neither, or airline cancellation
for one public status at a time. It excludes eligibility
and reservation reasoning from the target. The earlier
reservation experiment motivated testing a smaller influence
for the pilot. Selection excluded all reservation keys and
used only the public catalogue shape for the new schedule.
The same simulator's inventory and availability were used
in earlier flight-pricing work. Its full database is parsed
by the local simulator. These results provide an additional
key-disjoint check, with no independent external validation.

## Fixed comparison

The candidate first uses each Cell's own pilot counts and
the preceding owner's counts in a ring. For each period,
Laplace smoothing sets the initial mean. Only the effective
pilot weight is capped. The receiver updates with each new
local status and incorporates all other Cells' new counts at
an eight-round barrier. Old controls keep their original
strength. They use either isolated, ring or dense pilots and
either immediate local increments alone or local increments
with synchronization. Every displayed probability uses Q18.

Net is the minimum total unhalved Brier gain against the six
controls including byte and read charges. Equal uses identical
bills or zero byte price. The strongest billed comparator is
shown in each row. Local means no subsequent inter-Cell traffic.
Sync uses all external increments every eight rounds.

| Order | Scenario | Candidate loss | Hits | Strongest control | Net | Equal |
|---|---|---:|---:|---|---:|---:|
| Fixed | Full | 586.329477 | 5218 | Isolated sync | .461947 | .465627 |
| Fixed | Side 0 | 307.845974 | 2708 | Isolated sync | −.024512 | −.020832 |
| Fixed | Side 1 | 281.303843 | 2510 | Dense local | −2.063070 | −1.711630 |
| Fixed | Combined | 589.149817 | 5218 | Isolated sync | −.158005 | −.150645 |
| Reverse | Full | 587.967788 | 5217 | Dense sync | −.618656 | −.621416 |
| Reverse | Side 0 | 307.848107 | 2706 | Ring sync | .440947 | .440947 |
| Reverse | Side 1 | 281.667775 | 2510 | Dense local | −2.422784 | −2.071344 |
| Reverse | Combined | 589.515882 | 5216 | Ring sync | .491214 | .491214 |

## Paired changes

Each column changes just one factor from the primary ring
candidate. Gains are candidate advantages in total billed
units. Original and 32 change the cap. Local removes the
external stream. Logit uses the same batches and the ordinary
categorical cross-entropy step in logit coordinates.

| Order | Scenario | Original | 32 | Local | Logit |
|---|---|---:|---:|---:|---:|
| Fixed | Full | .615053 | .528975 | 5.064582 | 2.272500 |
| Fixed | Side 0 | .072644 | .277986 | 6.003786 | 3.456536 |
| Fixed | Side 1 | −.222637 | −.288058 | 2.157300 | .921135 |
| Fixed | Combined | −.149993 | −.010072 | 8.161085 | 4.377671 |
| Reverse | Full | −.338505 | −.021129 | 3.558575 | .934604 |
| Reverse | Side 0 | .440947 | .458376 | 5.585394 | 3.325596 |
| Reverse | Side 1 | .050268 | −.101687 | 2.169388 | .402822 |
| Reverse | Combined | .491214 | .356689 | 7.754783 | 3.728418 |

The local comparison is conditional on the same base design.
For example, on reversed full, adding the stream helps in
total despite three of eight receiver streams becoming worse
before any byte charge. Receiver 2 loses 0.89967. On reversed
side 0 that receiver loses 2.40702. A shared bill cannot make
these individual losses disappear. In fixed side 1 the primary
beats the strongest original control on 1,837 individual
forecasts and loses 833, yet the total gets worse. Its
before, same-date and later loss reductions are −.877888,
−.836180 and .002438. The first 64 requests contribute
−.066468 and the remaining ones −1.645162.

There were 22,208 paid queries across two orders and three
panels. Across the eighteen count deployments, 487,305
nonempty period updates matched both exact gradient identities.
This includes 9,729 incoming batches per synchronized deployment
over the complete archive. PROOF.md explains why one direct
count edit is exactly a simplex half-Brier gradient step and
a categorical natural gradient step. The logit control changes
the parameterization. Its losses cannot establish an advantage
over backpropagation in general.

## Cost and timing

The primary pays 69,920 application bytes in full, 40,940
on side 0 and 35,788 on side 1. The corresponding increments
over same-pilot local are 69,552, 40,572 and 35,420. Each
price is 0.00001 per byte. On reversed full the incremental
same-pilot comparison breaks even near 0.00006116 per byte.
The stronger control still wins that scenario.

At 0.1 per simulated read each independent panel pays for
2,000 reservation details, 3,320 pilot status calls and one
new status per forecast. Full therefore pays 1,087.2 and the
two panels jointly pay 1,619.2 in acquisition. On fixed full
the primary beats calendar by 210.971323 when both must pay
for all observations. With externally supplied requests and
no obligation to settle, a calendar control spending nothing
wins instead by 876.228677. The tariff is hypothetical.
No one actually purchased or received a service.

The evaluation harness shares the initial census and pilot
across alternatives. Per complete scored traversal it also
performs 22,208 fresh status queries for the independent audit.
The two input traversals agree byte for byte. Nine tests pass.
Three runs took 17.81–20.09 s for all prequential alternatives
and 2.89–3.52 s for the additional score pass. The median run
spends 9.06 s forecasting, 6.65 s on local updates, 1.49 s on
remote updates, 0.25 s on simulated transfers and 0.15 s on
new status lookups. Times exclude real network and user wait.

## Reproduction

The precommitted choice tags index every array in results.json.
Unscaled losses use 2^−36 units. Cost and gain integers use
1/(3125 × 2^36). Paired counts give per-request wins, ties
and losses for the primary. Per-period, receiver and cold/warm
rows exclude global charges. From research/cell_utility use
TAU as in direct_cancel_read.

```sh
p=neuro_joint.relay.direct_cancel_shift8
r=neuro_joint/relay/direct_cancel_shift8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" fit "$TAU" "$i" | cmp - "$r/fit.json"
    python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
    python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_shift8" "$p.test_results"
python3 -B -m "$p.report"
```
