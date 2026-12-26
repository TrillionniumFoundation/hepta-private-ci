# Learn a matching from already transmitted support changes

Can [monotone matching](../direct_flight_monotone/PLAN.md) learn from
prior days without reopening the lost-sale failure? The roster of
eight enrolled endpoints, primary support and paid tapes stay fixed.
Only willingness to provide auxiliary prices varies.

At date close, count changes for each nonroot endpoint and ordered
leg, using only bits from the real primary support difference
already sent by that endpoint. For a route u to v, score an ordered
pair of endpoints by counting previous u to r changes at one end
times r to v changes at the other, in both orientations and over
eligible intermediate r. Test exact profile counts and pooled
across-profile counts. Include two negative controls under a
one-place cyclic permutation of receiver histories only, retaining
unmodified owner histories. Rotating both sides would leave every
sum unchanged by cyclic symmetry. No future
observations, labels, leg inventory or auxiliary replies train
the assignment.

For each route independently choose the best of six cyclic shifts
of endpoints 1 through 7. Break ties beginning with the pre-existing
day rotation and continuing cyclically. Freeze all choices before
the next date. Keep the same owner commitments, notification count
and reply conditions. Only the broker knows the assignment. A
receiver returns the slot and price to that broker. No upstream
identity is needed on the receiving side to complete a question.
Track actual assignment changes among served slots, coverage of
nonzero scores, owner and receiver edges, tie rates, extra router
state and cost of updating the rank.

Run all original placements and 16 reorderings for both roles and
reverse. Compare each informed and displaced policy against the
unchanged monotone control at all 256 supply subsets. Check identical
primary support changes, exact singleton-pair event closure,
actual sale differences and write prices. Separate full supply,
original placement and random subsets. This is a post-observation
control on public simulation data, with no extra endpoint telemetry.
Do not conflate primary state changes with directly known favorable
legs or actual neural specialization.
