# Same-state paired tool policies on a public flight simulator

The [matched archive](../direct_strict/README.md) rarely supplies two
usable outcomes for the same input. Generate new structured queries to
two fixed, read-only tool policies, both executed locally. This is a
routing test. There is no language model, host capture, account access,
booking, real travel advice or full τ² task success claim.

## Frozen scope

Use the locally available public τ² commit
9daa383b5fe51615248e320759c86a9e100ba5fa only. Verify the objects below.
Extract just the typed flight classes, airport catalog and read-only
search methods. Exclude decorators and the rest of the runner. Only the
flights section of the mock database enters the simulation. Never load
customer records into the simulator, build profiles from them, consult
recorded actions or train on prior transcripts.

| Airline file | Git object |
|---|---|
| data_model.py | 1b65884c10349950a1fc31c8ad96a8d804e093a1 |
| tools.py | c7726b561aeab186c4c2a5386604230c4a92542f |
| db.json | c6a1e817aa9102c5822e83affb3595acbc312701 |

Use all 20 listed airport codes. Group both directions by unordered pair.
Sort 190 groups by the SHA256 digest of compact UTF-8 JSON
`["flight-pair-v1",[lower_code,higher_code]]`. Train on the first
126 groups and keep 64 for testing. Use the first, middle (index n//2)
and last unique May 2024 dates with at least one available departure
across the simulator. This calendar and the airport list are public
design inputs. No route-specific inventory enters the gate. Cross each
direction and date with three separate requests for economy one person,
economy four people, business one person. Perform separate calls for
all profiles, without response caching. The success unit is one request.

## Exact business outcome

Return a minimum total fare for a same-day itinerary with at most one
connection in the requested cabin and enough seats on every leg. Require
positive same-day flight time on the common simulator EST clock, no
overnight markers, no repeated airports and at least 45 minutes between
arrival and the connecting departure. Sum leg fares times party size,
break equal prices by flight number tuple. Check complete feasible
candidate lists with an independent inventory join on each request.

Direct policy D calls search_direct_flight once. Transfer policy T calls
search_onestop_flight once. Each sees the identical request and initial
state in separate local instances. Only the chosen policy can act at
deployment. Score 1 for any globally cheapest valid fare, 0 for a
loss, an empty answer or a request with no possible service. Report
the no-service fraction separately and track secondary success on
finding any feasible itinerary. Union of D and T is a two-call reference.
Measure actual public calls, internal full inventory scans, result
counts, CPU and elapsed time. Charge .10 success units per public call
for a second, declared cost comparison, without equating compute costs.

## Learning and checks

Fit one ridge on T minus D success with 46 one-hot features for origin,
destination, date index and request profile. Penalty 4 on these features
and zero on the intercept. Route to T for a strictly positive prediction,
otherwise D. Train only after the source lock. Freeze the fitted parameters
and training totals before held evaluation. Independently solve the same
objective by augmented least squares. Include D, T, fitted intercept,
an expected fair coin, a cyclic label shift by one entire training
group (preserve direction rank, date and profile) and the two-call
union. On the held requests actually re-execute the learned policy on a
fresh instance, including feature construction, routing, search and
filtering. Confirm equality with the corresponding paired execution.

Primary requires strictly more cheapest successes than each one-call
control on the held split and a positive lower endpoint for every paired
difference. Use 20,000 paired resamples of unordered groups with replacement,
NumPy default_rng seed 1906401, two-sided 95% percentile intervals.
These are descriptive for the frozen schedule. Report paired gain,
loss, tie counts for deterministic comparisons, cost per success and
contribution by request profile, date and direction rank. Keep unavailable
requests in the denominator. Repeat with the two call orders reversed,
requiring identical non-clock outputs, state digests, independent joins
and route choices. Retain only source, aggregate results and clocks.
