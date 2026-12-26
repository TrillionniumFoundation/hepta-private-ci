# Same-day decentralized feedback and hidden per-cell history

Use the same static public simulator calendar, warm-up and 17 logical
placements as [boundary feedback](../direct_flight_implicit/PLAN.md).
At rounds 24 and 48 require complete global publication. Consider
K ∈ {8, 1, 2, 4, 12, 24} separately in each half, always preserving
that tie order. All divide 24. No new tool calls or telemetry for
deployed rules. Per policy the common cost is 4,860 calls × 0.10 and
3,080 startup bytes × .0001. Charge every synchronization byte at the
same rate.

## Online choices

Deploy K=4 for the first half. Each peer computes h from the Hamming
distance of the public opening and midpoint tables. For the second
half minimize

    h × 7/8 × (K−1)/48 + .0001 × 70 × 24/K.

Use exact comparison. This assumes the observed amount of change
persists, uniformly timed within 24 rounds. Include these controls.

* The same rule given the previous evaluated day's first-half change
  count, K=4 on the first day.
* A clock-only cycle over 4, 8, 2 for the second half.
* Every fixed 4→K, including 4→4, and all six K→K anchors.
* The previous zero-telemetry daily controller, verified and chosen-only
  signals, private and the previous whole-day hindsight optimum.

Apply each rule only on its actual path. Run twice in opposite reduction
orders. Freeze choices and observations from selected actions before
paired scoring. All eight peers must independently agree. Require the
primary rule to beat fixed 4→4, every fixed 4→K alternative and delayed
feedback in average net across the 16 shuffled placements and be no
worse than private in every one. Report the original placement
separately, worst assignment and group harm. Prior outcomes are known,
so this remains an exploratory comparison.

## Full-history diagnostics

Keep each cell's cumulative same-day evidence across the midpoint,
including values used to suppress redundant uploads. Pending records
must be clear at both publications. Verify full-day K→K equivalence to
the original rollout, including every action, end state, charge and
scan count. On the published K=4 morning table of each date enumerate
all 36 prefix and suffix pairs with the paired evaluator. For every
pair of prefixes with equal midpoint tables, compare their per-cell
history, the action sequence, utility, uploads, downloads and terminal
tables under every identical suffix K. Replay with the uploader's
suppression history cleared at noon, retaining full validation against
all prior facts. Record every change in actions, fees and final tables.
This reset is a diagnostic and not an online controller.

If every pair ends at the same published terminal as K=4 on every date,
sum the best day-level pair values to obtain the exact unrestricted
hindsight maximum for this new schedule family. Also calculate the
ceiling after fixing K=4 in the first half, the best single pair across
all days, and the best diagonal. Check the daily optima against a
separate recomputation from the recorded successes and ledgers. If a
terminal differs, report only one-day alternatives from the specified
morning history and do not sum these as a multiday optimum. Never
supply these offline results to the deployable rules. Distinguish
simulator queries, offline evaluations, wall and process time from
per-path logical messages and fees.
