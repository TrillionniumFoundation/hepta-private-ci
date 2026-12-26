# Compare the bit-packed star with imposed and adaptive depth-two trees

Use the same 12 public four-wave streams and all eight fixed roots.
Keep integer history counts, quantized lexical vectors, proposals,
guards, projected terms, model bytes and task partitions unchanged.
This is a byte-exact in-memory experiment. It measures link layouts
on the prior corpus with no new user, task, topology service or test
score. Bind code before replay. Repeat non-clock records independently.

## Rooted trees

Order the seven nonroots by global owner ID. In a permutation of
that list, positions 0, 1 and 2 are relays. Relay 0 receives the
subtrees at positions 3 and 4. Relays 1 and 2 receive 5 and 6,
respectively. The root is adjacent only to the three relays.
There are seven active links and fanout at most three.

* Matched star. Send the seven cumulative native-format summaries
  and projected replies directly. Re-encode with the Python
  [bitstream reference](../direct_bitpack/PLAN.md) and require the
  same per-owner length and prior 63-byte-notice full bill after
  adjusting for the new notice convention.
* Fixed tree in the sorted order.
* Four fixed random layouts. For replicate j use NumPy default_rng
  seeded by [947261, root, j], j in 0 through 3, permuting the
  sorted list once for the entire trajectory.
* Primary adaptive tree. Begin sorted. Select the three owners with
  the longest previous complete encoded summaries as relays for the
  next wave, descending length and then ascending ID. Append the four
  others in ascending length and then ascending ID. Do not use the
  next batch, current predictions or future costs in choosing them.
* Reverse the adaptive ranking as a control. Begin sorted, choose
  the shortest relays, and then use the longest as their leaves.
  Keep ascending ID ties.

The current tree remains until all seven acknowledgments complete.
The root sends the next permutation index on all final installation
links as two bytes, including the ending wave, fixed and random
controls. All receipts echo this index in place of the single
acknowledgment byte. Keep the order on the final batch. Compare with
no-notice costs on genuinely fixed paths. Initial orders are given by
the public experiment and do not rely on data. No change of root or
balance handoff. Record transitions, unique links and the cost of
this notification separately.

## Exact aggregation and controls

At every leaf, send the original bit-packed cumulative summary and
the original projected reply to the assigned relay. Relays assemble
new packets including their own rows. Keep the lengths and local bids
needed to reproduce all assignments. Compare the following tree modes
using distinct opcodes and real byte buffers.

1. Forward both kinds of local items in bundles. Count framing,
   length delimiters and row counts.
2. Also try sending aggregate integer history moments and exact
   dyadic sums of rounded lexical vectors. Take the shorter complete
   grouped upload, breaking ties in favor of the bundle.
3. Also try combining the integer cross-terms using their shared
   dyadic units. Preserve all individual scales for error radii and
   both original scalar fields per contributor. Take the shorter
   complete grouped reply with the same tie convention. This mode
   is primary.

Check all exact merged values at the root, including radius terms,
and require the reproduced direction, guard, parameter bytes and
objective audit to match the fixed-root reference. Retain and
disclose any failure. Use the same public archive and one fixed
choice of credit per owner and wave. No other compressed model,
lossy reassignment or altered training is allowed.

## Costs

Each direction, final model and acknowledgment traverses all seven
links. Verify byte conservation, root and maximum endpoint traffic,
distinct edges, shortfalls, grouped-code choices and byte changes for
each up- and down-going stage. Report the longest application-hop path
under synchronized stages, with explicit fixed-delay and serialization
assumptions. Give applicable lower bounds, including cases where
aggregation cannot help. Keep slower or more expensive results. Timing
is for the host simulation and reference including code validation,
not a socket delivery claim.

Compare complete path costs against the same pooled seven-owner credit
at each prefix. Record first miss if negative. This is a feasibility
calculation under a public, known budget, not a live bid exchange.
Do not count an infeasible suffix as realized consumption.
