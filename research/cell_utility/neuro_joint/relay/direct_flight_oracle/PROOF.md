# Exact merging and bounded truncation

On this fixed calendar the requests, their assignment, the airline
inventory and the two deterministic tools are fixed. For a global
period dividing 48 every cell finishes with the same 384-bit table.
The next day starts with no pending or duplicate-suppression records.
Thus, by induction over requests and synchronizations, equal morning
tables on the same date induce identical observations, charges,
successes and next tables for a given K. The cache of the offline
evaluator has no state-dependent fee or policy effect. The values
of the feedback controller are not needed to evaluate a specified
schedule. They would be needed to optimize a policy under limited
observations. No statement about that latter optimum follows.

Each retained node expands every K. Count every prefix into a merged
child, including parallel edges. If a child is discarded with r days
left and multiplicity m, it removes exactly m × 8^r complete schedules.
A discarded schedule is never considered for removal a second time.
Keep the lowest table integers up to the width limit while reserving
one full eight-edge expansion per subsequent layer. There is always
a complete retained path. The independent forward pass keeps the
largest prefix value for each table and the number of maximizing
prefixes. For each discarded child, an upper bound on a suffix with
r days is the sum over future days of

    10000 × number with any successful action − 70 × byte rate.

At least one eight-party publication per day is mandatory, with seven
up and seven down messages costing at least five bytes each. The fee
rate is nonnegative. A lower bound is the best retained path. The
larger of that and the largest discarded-branch bound encloses the
maximum. Common setup and query costs subtract from both endpoints.
When any branches are pruned, optimal ties and harm ranges are
conditional on retained schedules and no claim of exactness is made.

The backward pass uses terminal value zero and one empty continuation.
For each state, retain the edges maximizing daily value plus child
value, sum their child tie counts and use the first edge under the
fixed priority order for canonical reporting. Recompute the canonical
score from group totals and wire counts. The forward and backward
root maxima and counts must match. With G route groups, one edge's
group contribution scaled by 10000 G is

    10000 G × group successes − rate × edge bytes.

Take coordinate-wise minima and maxima over all maximizing edges
after adding their child intervals. For a single coordinate, its
extreme has an attainable witness by finite induction. Different
coordinates can have different witnesses. Compare the resulting
intervals to the private path after canceling common setup and query
charges. Groups with a negative upper difference are certainly harmed,
groups with a negative lower difference are possibly harmed, and every
optimal path's harm count lies between these two counts.

If the ideal net exceeds the best fixed net by D integer units,
strict improvement after controller commands and m additional calls
requires 1000 m < D − 504 × byte rate, before other telemetry costs.
A nonpositive right side admits no m. Otherwise the maximum is the
floor of (D − 504 × byte rate − 1) / 1000. The actual verified
controller's paid observations provide one comparison of scale.
Hindsight advice alone has no online implementation here.
