# Degree three, depth two

A root with two children can reach at most six other nodes.
With three children there are four grandchildren. Each child
can accept at most two of them. The three direct children can be
chosen in 35 ways. Among the 81 assignments of grandchildren,
three overload a parent with four, and 24 assign three to one
parent. This leaves 54 and hence 1,890 choices. A sorted codebook
needs 11 bits. Send a two-byte index in a response with four
bytes each of request, echoed stamp and acknowledgement. Seven
such deliveries cost 98 bytes, assuming direct setup links.

## What is available to the learners

Each simulated Cell initially sees only its training accounts.
It partitions these on the earlier digest split. In the static
control it shares its three period rows directly with all peers
once. In the dynamic model all parties start with the distributed
sum of pilot counts. One time-slot count per party and the maximum
length from the coordinator allow synchronized replay on padded
slots. Both are unsigned two-byte values. At every eighth slot
send local cumulative validation increments to all peers. A
receiver can now simulate omitting any subtree before predicting
its next task. Forecasting changes neither the subsequent local
observation nor the purchase order. All validation data are
subsets of the existing training reads. The simulation records
which cached purchases would be reached. There is no access to
held outcomes in fitting.

For the dynamic model, score by the mean of the two orders'
Brier savings against current local increments and the same
pilot prior. For the static model use savings against a local
pilot alone. Neither sends any individual task, key or label.
The totals and scores do reveal aggregate information. This
protocol assumes reliable direct connections and public IDs for
the participants, wave, mode and panel. It charges the schedule
and each response, even after a final slot with no future tasks.
It does not test the cost of obtaining reliable setup links or
guarantee any privacy definition.

## Decision precision and assignment

Each feasible cut has one, two or three non-root suppliers.
A receiver inside a cut sees the same contributions as in the
healthy case. Per non-root receiver it suffices to send the
healthy score and scores for all nonempty cuts of size at most
three among the remaining six. This takes 42 signed words,
168 bytes plus 12 for the message exchange. Root scores are
rounded locally for parity. All integer magnitudes fit in 32
signed bits as the absolute gain is at most twice the number of
training requests, at most 2,624 before multiplying by 2^19.

Averaging the orders precedes rounding. Each of eight score
errors is at most 1/(2*2^19). Taking a minimum over the links
preserves the aggregate absolute error bound 4/2^19. Optimizing
on the rounded table can lose at most 8/2^19 versus the exact
training optimum. No such bound transfers to future data.
The volume rule sends each non-root training sample count in
a two-byte response and minimizes the maximum missing count
weighted by affected receivers. It sees no labels in selection.
Ties for all rules use the same public structural ordering.

## Outage and hindsight

For two unseen directions let a_i(t) and b_i(u) denote exact
savings against local updates when the same supplier i fails
under two preselected routes. The joint ceiling is

    max_{t,u} min_i [a_i(t) + b_i(u)].

The search tests all 3,572,100 pairs. First rank the at most
63^2 distinct cut pairs using exact sums, then take the minimum
rank and count its frequency. The latter also gives the mean
of the per-draw minimum for independent uniform random trees.
For one fixed failed provider and independently assigned trees,
its expected score is the sum of the two per-direction means.
The minimum of these expectations is at least the expected
minimum. This quantity can even exceed a deterministic optimum
if the failed link must be chosen without observing the draw.
Neither hindsight nor a fit that sees the failed link in
advance is used to assign a real route.

For a fixed opponent the difference between two worst-case
values need not equal the minimum paired difference. Compare
both, accounting for the setup bill as well. If a route's
paired improvement is g per deployment and extra setup costs
S bytes, then with byte price b and identical subsequent
communication it takes R uses with Rg > Sb to cover setup.
This condition requires g positive for nonnegative extra
cost, and applies only when the same assignment and gains are
reusable. With additional training or connection costs c,
replace Sb by Sb+c. The protocol provides no reason to expect
repeated identical gains in practice.