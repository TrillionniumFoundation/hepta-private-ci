# Bound damage on contiguous intervals of unknown domains

Follow [cold_start](../cold_start/README.md) on exactly the already exposed
simulated data and calendar, reusing the original causal decision unchanged
at nonempty receivers. The empty default is 1/2. Use static fit-only pooled
role and role-blind priors from the same serialized single-bit study.
No access to domain, timing, identity, trial length or scoring labels in
the rule. Only previously *ended* visible actions on the same stream can
settle an issued forecast. Include all failures. This is an exploratory
response to a known counterexample.

## Budget

For each stream and receiver separately, reserve an upper bound on
task-mean excess Brier over 1/2 at issue. A largest absolute forecast
shift r across the two roles costs r+r^2 regardless of unknown role mix,
task length or binary labels. Nonempty receivers change nothing and cost
zero. Replace a reservation only with its exact task-mean excess computed
from the original prediction when feedback becomes eligible. Outstanding
or missing tasks keep their reservation.

For a new task, take the largest sum over all suffixes of the old books,
including zero for the empty suffix. Subtract this from a fixed B=0.015.
Allocate one eighth of the remainder to this task, and contract the two
proposed probability shifts by a common factor so their worst cost fits.
Use a numerically stable quadratic root. Prove and check cumulative excess
<=B on **every** contiguous interval. Verify separately whether each
domain is a single block in each stream. This implies at most 0.001 mean
excess per block of at least 15 starts even if labels are adversarial.
Show why arbitrary selected subsets, a new clock or conditional Brier on
just the affected consumers need not obey this per-domain conclusion.

## Controls and perturbations

Compare pacing to spending the entire remaining budget greedily, a fixed
per-task worst loss ceiling of .001, a uniform .015 / 93 ceiling,
identical pacing on the role-blind prior and unrestricted static
forecasts with and without role. Include a paced no-message control
with probabilities .75 after user and .25 after tool only at the same
eligible starts. Preserve neutral behavior in the absence of fit donors.

Use the same four independent streams, two ownership seeds, balanced and
fit-skewed regimes. Pooled inputs and empty status are layout invariant.
Use canonical reduction and count each assignment once. Only add
differences on empty forecasts to the verified calendar results.
Primary one-minute updates. Also allow credit only 60 seconds later,
withhold all transfer credit, use the immediately preceding evaluated
snapshot for transfer only, and repeat the ordinary policy on a
five-minute clock. Keep the warm baseline unchanged in each comparison.
Exclude the 15 previously identified airline starts with active supply
and no local receipts from a separate diagnostic, and separately report
non-airline effects. No role for those flags in making decisions.

Report paired Brier change and strict hit, fractional tie hit, realized
shift size, coverage above a one percentage point probability shift,
and worst-interval costs. Require overall improvement >= .0001 in
both one-minute allocations, nonpositive average excess outside airline,
the domain cap in each recorded stream, and a strict aggregate Brier
advantage over the fixed .001 and uniform controls. Distinguish a
mechanical guarantee from a useful material improvement. Include tests
for outstanding receipts, adverse labels, contradictory roles, time
boundaries, invalid or repeated feedback, violations without the rule
and interval vs subset. No timing, safety or production claim.
