# Can a choice of one observation improve the net forecast?

Keep the public read-only account split and independent categorical
date estimates from direct_cancel_cells. Use only flight number,
travel date and the eligibility features from reservation details
to choose at most one distinct status key before its observation.
No recommendation is executed or sent. Pay one identical mandatory
reservation lookup per request per method. Compare zero or one paid
status read and predictions in the declared three-way action order.

Use unhalved multiclass Brier loss. For leg i let s_i be probability
of no departure, n_i of normal (no departure and no cancellation).
Let P be the product of all s_i. Let Q be the product of n_i or
zero if the reservation already suffices for the exception. For
positive denominators, test the predicted reduction
2[P(P-Q)(1/s_i-1)+Q^2(1/n_i-1)]. Give a division-free form,
independently verify by summing over outcomes, and include degenerate,
mixed and correlated examples in tests. Distinguish ex ante random
selection of a leg from a hidden leg whose signal is not identified.
This is a model-based expected gain and may miss on actual fixtures.

Always buy variants use the earliest date, latest date, fixed shuffle
from direct_cancel_read, highest predicted departure probability,
or highest modeled Brier gain. One more variant chooses the earliest
date by the three-period predictor and evaluates with that predictor.
Include the date and period no-query baselines. All ties preserve
itinerary order. For date-model value targeting and the earliest
date, add charge-sensitive variants that buy only if predicted gain
for the chosen leg strictly exceeds the per-status-read price. Use
prices 0, 1/100, 1/20 and 1/10 of an unhalved Brier unit. Exclude
the invariant mandatory lookup fee from paired differences. Report
the number of purchased reads, accuracy, false confirmations,
raw loss, expected gain versus realized gain, net loss including
price, equal-account means and paired account changes. Reconstruct
and verify each full-read target separately after the choices are
locked. Avoid conditioning the choice on previously observed test
outcomes or calling unpurchased alternatives inside a policy.

Run an additional flight-number holdout. The low bit of the first
SHA-256 byte of UTF-8 'cancel-number-v1/' plus the flight number
assigns two fixed panels. For held itineraries with all distinct
legs in panel j, fit only on training legs from the opposite panel.
Precompute and lock both tables before scoring, neither using
any held-account label. Evaluate both directions and their disjoint
union. Exclude mixed-panel itineraries from this comparison, reporting
their count. Keep the full-training result on the identical pure
subgroup to show the effect of restricting training. Include all
requests in the original full-exposure analysis. Verify the no-shared
flight-number claim for each pure subgroup. The training table
collector still incurs its full scan. These are synthetic simulations
on a reused public database, with no new users or independently
sampled fleet.
