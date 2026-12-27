# A single decision table fails where separate tables look successful

On this fixed read-only cancellation replay, every eight-slot
deterministic table in five prescribed feature families loses to
the strongest pure endpoint in at least one required scenario.
This holds even when communication is free. Aggregate gains
can conceal a large loss on the smaller direction.

## Decisions and comparison

Endpoints 0 and 1 use the ring and dense pilots with local
updates. Endpoints 2 and 3 add the same synchronized increments
every eight rounds. At each receiver three bits choose one of
eight slots. Two bits record whether the first exchange has
completed and whether the current squared norm of 2 exceeds
that of 3. The last compares local norms of 0 and 1 (initial),
earlier paid losses of 2 and 3 (earlier), their last four
losses (recent), or cumulative losses on cyclically relabeled
outcomes (rotated). The no-information control fixes the last
bit to zero. Loss comparisons use a strict advantage for 2.
The initial rule uses no label history for its third bit.
It still uses current forecasts updated from previous labels.

The benchmark is the best separately priced pure endpoint
in each scenario. All candidates install both priors and one
increment stream. At 0.00001 per application byte the installed
bill covers 9,200 bytes on full and 5,520 on combined unseen,
split into 3,404 and 2,116 on directions 0 and 1. Carry adds
14 bytes per pilot via a two-byte word on seven downlinks.
The feature family itself is preinstalled. On the matched bill
each pure comparator pays the entire candidate fee. This gives
exactly the free margins. Prices omit computing and discovering
the table. All methods reuse the same paid observations.

## Best attainable minimum total Brier gains

Each row and price maximizes the smallest gain over the eight
scenarios. Use 688 tasks on full and 325 across the two pilots
that exclude the corresponding flight numbers, with 206 on
direction 0 and 119 on direction 1. Evaluate both orders on
these same tasks. Individual is the smallest of eight gains
when a new carry table may be fitted separately per scenario.
Those gains can conflict.

| Third bit | Free or matched | Installed | Carry | Individual |
|---|---:|---:|---:|---:|
| Initial | −0.174601 | −0.179201 | −0.179341 | 0.016278 |
| Earlier | −0.169394 | −0.176350 | −0.176490 | 0.017379 |
| Recent | −0.153461 | −0.158061 | −0.158201 | 0.018364 |
| Rotated | −0.153711 | −0.160668 | −0.160808 | 0.001126 |
| None | −0.224214 | −0.228814 | −0.228954 | −0.004740 |

The best carry minimum comes from the recent word 11028.
These are its signed margins, alongside the separately optimized
ceiling for the same feature.

| Order | Tasks | Word 11028 | Separate ceiling |
|---|---|---:|---:|
| Fixed | Full | 0.34918 | 0.54206 |
| Fixed | Side 0 | 0.06842 | 0.08717 |
| Fixed | Side 1 | −0.15020 | 0.40092 |
| Fixed | Combined | 0.18669 | 0.66148 |
| Reverse | Full | −0.09174 | 0.19075 |
| Reverse | Side 0 | −0.15820 | 0.01836 |
| Reverse | Side 1 | −0.14970 | 0.18610 |
| Reverse | Combined | −0.08228 | 0.03815 |

## Omitting the individual requirements

For each feature choose the word maximizing the carry minimum
over only full and combined unseen in each order. Evaluate
that same word again across all eight scenarios. Positive
counts are numbers of 16-bit words, including redundant choices
at empty slots and coincident predictions before exchange.

| Third bit | Aggregate minimum | Strict words | First optimum | All-scenario minimum |
|---|---:|---:|---:|---:|
| Initial | 0.004410 | 128 | 42496 | −0.274970 |
| Earlier | −0.004447 | 0 | 43524 | −0.270380 |
| Recent | −0.004447 | 0 | 43524 | −0.270502 |
| Rotated | 0.006081 | 32 | 43521 | −0.271837 |
| None | −0.009480 | 0 | 8704 | −0.273215 |

The rotation control can beat the aggregate comparator. This
blocks a claim that correct feedback was necessary for that
particular apparent improvement. The table search uses earlier
scored outcomes and gives a hindsight bound only. Slots can be
computed causally under a reliable common schedule. Selecting
these words from future outcomes would violate causality.

## Verification

The audit matches the previous four endpoint commitments,
fees, visits and integer loss totals. Six tests pass.
Both archive traversals agree byte for byte. Python array
enumeration takes 0.609–0.698 s across three trials after the
audit. An independent V8 recursion with integer arithmetic
checks all 40 optima, first words, margins, separate ceilings
and counts, then computes the aggregate crossovers. Divide
stored gains by 3125 × 2^36. No task records are exported.

From research/cell_utility use TAU as in direct_cancel_read.

```sh
p=neuro_joint.relay.direct_cancel_context8
r=neuro_joint/relay/direct_cancel_context8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" audit "$TAU" "$i" | cmp - "$r/audit.json"
    python3 -B -m "$p.run" solve "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_context8" "$p.test_results"
python3 -B -m "$p.report"
node "$r/enumerate.cjs" | cmp - "$r/crossover.json"
```
