# Direct peer averaging with equal traffic and moving local models

Reuse the 114 exposed tasks and eight streams. Fresh processes compute their
own 12-graph exponential weights u(t) from already settled local tasks.
Use dedicated directional OS pipes between peers. The trusted fixture
provisions file descriptors, provides only own inputs and, after all eight
receipts, own labels. Collect probabilities and traffic/audit metadata.
No snapshot relay, central training table or returned labels. An independent
post-run numerical check may reconstruct the system from the same archive.

Start with z = u uniform. Before prediction t > 0 mix z + u(t) − u(t−1)
with a symmetric doubly stochastic matrix W(t). Give each planned neighbor
weight 1/(degree+1), keep missing mass on self. Without exchange use identity.
Transmit signed tracking states, project onto the simplex only for readout.
Also mix this estimate with current self using two-expert exponential
weighting on own prior task losses, rate 1/2. No source-specific tuning.

* Controls are pure adaptive self and direct all-to-all every step. Equal
  clean budget is 784 directed frames. Compare full degree 7 every eight
  tasks, degree 2 ring, random perfect matchings by common nonzero 3-bit XOR
  offset, and deterministic three-step butterfly offsets 1, 2, 4.
  Degree d schedules fire on increases of floor(t × (98/d) / 112) through
  t = 112. Peers compute neighbors from slot and clock alone. A fixed
  per-round random seed 2412267 + round (one-based) defines random offsets.
* Repeat with all edges between slots 0..3 and 4..7 cut at t = 33..64
  inclusive and then restored. This is a known symmetric fault calendar.
  Count actual directed payload, framing and fixture traffic separately.
  Verify conservation of the average and a product-contraction plus drift
  bound. Compare state error during and after the cut, including the first
  full mixing window. Do not claim tolerance of unilateral packet loss.
* Primary utility comparison uses the clean butterfly adaptive blend versus
  self and the equally budgeted periodic-full blend. Require lower task
  Brier with strictly negative 95% whole-task paired intervals (4,000 draws)
  and no lower accuracy on both sources. Report raw projected averages,
  phase costs, partition degradation and any negative results. This tests
  local coordination, not open membership, private learning or new users.
