# Who benefits when both priors are installed?

A ring training prior with all-cell updates every eight rounds
has lower total Brier loss than both individually installed
local-update controls on each aggregate replay. The smaller
unseen direction loses against dense in both orders. A receiver
cap can bound the damage against its designated control, without
guaranteeing improvement to every cell.

## Price and coverage

The same fixed airline fixture provides 688 held reservations.
The 325 cases whose flight numbers are excluded from the corresponding
pilot consist of two separately initialized groups of 206 and 119.
The other 363 are only in the full panel. Orders are the fixed
digest order and its reverse within each cell. These groups and
orders overlap the forecasts used in earlier research. They are
paired sensitivity checks. Only advisory predictions are scored.

All policies have local updates after predicting. In the table,
protect the dense prior and offer the ring prior with dense
external updates every eight rounds (`dense/8`). Take either
the whole proposal, the midpoint, or the simplex projection with
initial allowance 0.01 per receiver. The latter protects against
dense with local updates at **each** settled prefix. Gains below
are summed Brier reductions after charging the difference in bytes
at 0.00001 per byte. Each entry uses the worse of the two net
gains versus standalone ring and standalone dense.

| Panel | Order | Offer bytes | Whole | Midpoint | Project 0.01 |
|---|---|---:|---:|---:|---:|
| Full | Fixed | 9,200 | 0.467118 | 0.193486 | 0.218563 |
| Full | Reverse | 9,200 | 0.316664 | 0.118843 | 0.036991 |
| Unseen | Fixed | 5,520 | 0.429472 | 0.306855 | −0.047836 |
| Unseen | Reverse | 5,520 | 1.092974 | 0.671272 | −0.084211 |
| Direction 0 | Fixed | 3,404 | 0.699287 | 0.417839 | 0.031951 |
| Direction 0 | Reverse | 3,404 | 1.323161 | 0.759910 | 0.004471 |
| Direction 1 | Fixed | 2,116 | −0.269815 | −0.110983 | −0.079787 |
| Direction 1 | Reverse | 2,116 | −0.230187 | −0.088638 | −0.088682 |

The full-panel standalone ring is stronger. The unseen standalone
dense is stronger. For the whole proposal the gross improvements
against these stronger controls are 0.555438 and 0.404984 on
full, 0.471792 and 1.135294 on unseen. The per-byte break-even
prices to beat both deployments are about 0.00006289 and
0.00004585 on full, 0.0001115 and 0.0002683 on unseen. Direction
1 has negative gross gains against dense, even at zero price.
Installing only the ring prior for an unconditional proposal
would save 460 bytes per group. The displayed offer protocol
retains both priors for a like-for-like comparison with protection.

The whole proposal worsens 2 and 4 of 8 receivers against dense
on full and 8 and 9 of 16 receiver-group pairs on unseen.
Its worst prefix loss deficits against dense reach 0.162609 and
0.332397 on full, 0.235177 and 0.233404 on unseen. The 0.01
cap limits magnitude, even as the number of worsened receivers
rises to 6 and 7 on full, 12 and 14 on unseen. The whole proposal
still trails a hindsight receiver-specific choice among the six
standalone controls by 0.399096 and 0.488202 on full, 1.205620
and 0.518999 on unseen before byte costs.

## What changes without synchronization?

The joint install costs 828 bytes per panel, compared with 368
for ring or 644 for dense. The fixed midpoint alone, with no
further exchange, gains 0.047625 and 0.010910 net against
the stronger full-panel deployment. It loses 0.178043 and
0.058626 against the stronger unseen deployment. The direction
of protection also matters. With no exchange and the 0.01
projection, protecting ring gives −0.029937 and −0.031421 on
full, −0.292367 and −0.141327 on unseen. Protecting dense yields
0.227980 and 0.046775 on full, 0.012595 and −0.031499 on unseen.
Picking the best configuration separately after scoring gives
a hindsight comparison only.

## Accounting and reproduction

Selection uses 1,312 pilot detail and 3,320 pilot status reads,
then 688 held detail reads shared across simulated variants.
A single order consumes 1,215 new local statuses in full and
326 + 179 in the separately initialized unseen groups. Replaying
both orders and both scopes costs 3,440 new statuses. Independent
scoring reads 688 details and 1,683 statuses after checking
the prediction commitment. Neither the pilot nor purchases are
free. They cancel in the paired price differences. Incremental
communication assumes a shared healthy clock and charges all
644-byte exchanges, including idle traffic. It excludes compute,
transport overhead and retries. Three local timing runs use
55–74 ms for pilot reconstruction, 48–58 ms for schedule setup
and 14.67–17.19 s for the entire multi-arm forecast replay with
cross-checks. These are diagnostic times.

In `results.json`, each rule names its protected prior and
exchange period (zero disables it). Metrics store loss, largest
prefix deficit against that prior and gain against the best
per-receiver hindsight control. Two blocks follow, first ring
and then dense. Each stores gross gain, net gain, receiver wins,
ties, harms and largest signed end deficit. Brier quantities
are rounded in units of 10⁻¹² after exact arithmetic. Allowance
indices 0 through 4 mean 0, 0.0001, 0.001, 0.01 and 0.1. All
six controls reproduce the earlier allowance study. Both archive
traversals agree. Three tests pass. Run from research/cell_utility
with the same pinned TAU path as direct_cancel_read.

```sh
p=neuro_joint.relay.direct_cancel_ring_guard
r=neuro_joint/relay/direct_cancel_ring_guard
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" select "$TAU" "$i" | cmp - "$r/selection.json"
    python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_guard" "$p.test_results"
python3 -B -m "$p.report"
```
