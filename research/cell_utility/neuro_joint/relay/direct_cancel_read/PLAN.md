# A new read-only interactive task on the pinned public τ² simulator

Use the airline policy and default database at tau2-bench commit
9daa383b5fe51615248e320759c86a9e100ba5fa. Run only get_reservation_details
and get_flight_status with their public local read dependencies.
No live airline, service login, reservation change, actual cancellation,
refund, message or access to a real account. No booking data may be
sent beyond the current process or included in results. The dataset is
public simulated material. No training on real customer inputs.

The existing database contains 2,000 reservations and 500 accounts.
We inspected policy, method signatures, table sizes, reservation key
names, marginal cabin, insurance and trip counts, and global flight
status frequencies before this plan. No reservation-status join or
task labels have been examined for this experiment. The database
itself has been reused in related studies. Treat this as a new
synthetic task on a known fixture. Independent external validation
would require other data.

Each request starts with its synthetic matching account and reservation
and one reason among change of plan, health, weather and other.
Take the first SHA-256 byte of UTF-8 'cancel-reason-v1/' plus reservation
key, modulo four in that order. Order all 500 accounts by SHA-256 of
'cancel-account-v1/' plus key with key tiebreak. First 333 accounts
train, remainder evaluate. Never report keys. Never use labels,
identities or exact flight status cached from training as test features.

After a mandatory reservation lookup, require a matched account, a
nonempty itinerary and valid fields. Interpret the policy clock as
2024-05-15 15:00:00 on the same naive local scale as created_at.
Flag bookings between zero and 24 hours old inclusive. Future or
inconsistent timestamps require abstention. Treat flying or landed
as already departed. A departure on any leg requires referral.
Otherwise a recent booking, business cabin, an airline cancellation
or insurance with health/weather reason leads to requesting further
confirmation. Otherwise decline. These are recommendations under
the stated simplified conventions. There is no execution branch.
Unknown status, invalid lookup or unsupported record means abstention.
Expose these separately and as lost coverage. Use a separate complete
read pass for retrospective validation of availability and outcome.

On valid fixtures query each distinct flight-number/date pair at most
once per request. Compare full scans with sequential stop at the first
departure, using original order, reverse order, increasing travel date,
a fixed deterministic shuffle and a decreasing date-specific departure
rate learned from all distinct training flight/date keys with Laplace
smoothing. Use original order for ties. Train using full paid training
scans, record repeated and distinct observations. Lock the fitted date
table before evaluation. No query of an unchosen leg can affect the
deployed answer. Emit abstentions or disagreement on invalid inputs
separately. Report all actual reads with first and further requests
separated. Group tasks by no, partial or complete overlap in exact
flight/date keys with training. Additionally separate overlap in flight
number alone. Include per-account counts and the share of task groups
with repeated leg keys. Report every ordering including failures.

Prove the per-instance lower bound for a black box with independently
variable statuses and zero allowed recommendation errors, then check
it by exhaustive search on small instances. Clearly distinguish a
hindsight minimum from a feasible policy. Do not infer that the public
fixture itself admits every status assignment. Subsequent predictive
budget comparisons require a separate plan.
