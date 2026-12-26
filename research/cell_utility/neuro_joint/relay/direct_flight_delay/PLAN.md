# Delayed exchange and local interactions at equal request counts

Use the same twelve days, 64 held endpoint groups and read-only
public search simulator as the [causal replay](../direct_flight_credit/PLAN.md).
The earlier single-order results are known. Fix the following policies
before simulation. No user histories, real agents, payout or external
network. This is a conditional robustness test on a historical public
inventory, not a new generalization benchmark.

## Users and rounds

Keep the original chronological 576 batches. In each batch, assign its
eight requests to eight logical cells using the original order plus 16
seeded permutations. For seed s from 0 through 15, sort the eight request
indices j by SHA256 of compact JSON
`["user-order-v1",s,day,round,j]` with round 0 through 47. The sorted
list assigns indices to cells 0 through 7. These are synthetic role
assignments. They are not observations of distinct human users. Every
cell receives exactly one request per round. Use the same eight
requests and assignment within every paired policy comparison.

Every path has the same 252 initial transfer queries plus 4,608
single selections. No response reuse discount. Run a separate offline
paired evaluator once per repetition, then look up only each path's
own selected return. Every member immediately updates its own table
after each round. Share observations every K rounds, with K fixed to
1, 2, 4, 8, 12, 16, 24 and 48, and separately run purely private
updates with no refresh and a frozen initial table. Each day has exactly
48 rounds and every K divides 48. No overnight omission. Charge the final
publication even after the last request and report the exact saving
if the terminal result is unnecessary. Test original and reverse
reduction orders. Verify the original K=1 and private endpoints against
the earlier published path and cost, and K=1 invariance of the global
predictions under within-round permutations.

## Topology

Run all intervals on the following four logical patterns. Keep the same
physical seven-link star and root, uplink eligibility, customer load,
initialization and public directory. Each non-root sends cumulative
changes to its own day evidence since the preceding exchange.
The central scheduler combines this block's newly reported evidence from
the recipient's permitted group and applies it to that recipient's last
published table. Unreported repetitions have no effect. All groups
remain fixed within a day. Receivers overwrite their provisional table
from the last published base plus the new downlink. Distinct groups do
not retroactively share their old tables after a group change.

1. All eight fully shared.
2. Fixed split 0–3 and 4–7.
3. Daily balanced random split. Sort peers i by the digest of
   `["group-v1",s,day,i]` and assign four to each group. Use s = −1
   on the original assignment.
4. Adaptive balanced split. Start with the fixed split. At day end
   use only reports already communicated, that day's initial per-cell
   prediction tables, and public request assignments. For each ordered
   pair of distinct cells i,j compute how many profile bits requested
   by j that day would have changed had i's complete accumulated
   observations been applied to j's morning table. Maximize the sum
   of such directed counts within groups over the 35 unordered balanced
   bipartitions. Use the lexicographically first group containing zero
   on ties. Apply that split on the next evaluated date only. Never use
   outcomes, future assignments, unselected evidence or verifier labels.
   Record scoring work and group changes separately.

## Accounting and tests

Use [short-delta](../direct_flight_socket/PROOF.md) accounting with
the common 3,080 bytes. For each exchange the seven nonroots send
one short acknowledged upload and receive one short acknowledged
downlink each. Count 5 bytes per message plus two per changed evidence
record. Send two bytes per changed endpoint relative to that receiver's
old published table, capped at the full 48-byte table. The centrally
maintained logical groups require no group broadcast to clients. Charge
all setup and terminal traffic. Report actual selected internal scans,
updates, wall time and CPU separately from the logical wire. Prior
socket measurements are calibration on the one-round global baseline
only. All variants match logical query count. They need not have equal
scan volume or equal CPU work.

Relative to private-only updates, report raw minimum-fare successes,
any-feasible answers, net differences after .0001 per extra byte,
the number of unordered endpoint groups harmed, the worst loss
and counts for serviceable groups only. Use uniform allocation over 64
groups. Count raw losses separately from fee-induced losses. Report
original, mean and worst of 16 assignments. Evaluate K=8 as the primary
comparison. Require positive average net gain for the adaptive split
against private and all three other patterns, no worse mean number of
harmed groups than each other sharing pattern and no negative assignment
against private. Separately test whether K=8 global retains all K=1
minimum-fare successes at lower byte cost on every assignment. All
other intervals are sensitivity only. No policy selection on test scores.
