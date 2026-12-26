# Native retry decisions with identical observations

Compile a HIA program v9 and a matching optimized C kernel for the
[paid retry rules](../direct_flight_retry/PLAN.md). Use the same two
route rosters and original within-round assignment, K=4 only. Test
all seven policy paths, including no retry, isolated secondary evidence
and joint updates. The source must be locked before timing. Require
the previous observation lock, without the paired score, as a replay
reference. No native artifacts, raw inputs or manual binary changes.

## Input and output

The actual eight primary results and frozen states supply the only
decision inputs. For each of the eight callers supply its three-bit
support mask, profile, selected action and whether that primary returned
a valid itinerary. Supply the single shared trigger code. Return eight
binary retry flags, no prices, alternate answers or endpoint details.
Both kernels must reject invalid lengths, invalid fields and actions
inconsistent with the frozen state before any output write. Check all
valid combinations plus mixed malformed frames, including invalid
last fields. The executable native entry must itself control subsequent
search and training observations in the actual simulator. Keep the
surrounding simulator, accounting, communication and policy updates in
the host and disclose this boundary.

## Measurement

Run direct Python, HIA and optimized C in forward and reversed order.
Generate a fresh selected-only simulator for each backend and route
assignment. Reuse previously selected (request,arm) only within that
one backend and route as in the original harness. Check the complete
recorded trajectories, scans, fees, feasible totals, attempts and
post-update traces. Run a separate traced replay to verify every output
against the Python predicate. Isolate construction, assembly, link,
load, packing and the function-call boundary. Also compare at least
nine rotated in-memory passes over the same frames, with a common
native outer loop, no hidden precomputed decisions, and checks after
each run. Time both wall and CPU. Require HIA to outperform both
controls on both end-to-end runs and both sets of warm medians to
claim an execution advantage. A tie fails. Otherwise report only
functional coverage and actual timings. Never infer model training
speed from a fast predicate.
