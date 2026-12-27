# Worst-record-aware allocation within the same portfolio

All tuning results in [filtered development](filtered-dev-scores.json) are known.
At 1/512 contamination the centered adaptive improvement over shared schedules
survives in the bounded ordering but the movement head fails. Replacing the risk
law by the mean also changes the movement head's sign. Before inspecting any
test score, solve a constrained problem on the same development data. Treat the
result as tuning. Do not alter the grammar, prices, scales or learned offers.
No hard-coded minimum purchase of a weak head.

* For each of leakage, centered reissue and GRU use its own **executed shared**
  order at all four dates as reference. The observed optima always remained
  open until external expiry. Work in the corresponding class of stop-free
  adaptive increments, with the same bits, 30 nodes, 120 real decision variables,
  no overspend on any continuation, and the same hidden expiry.
* For any record i preserve the three seeds and four dates. Define d_i as
  candidate minus reference conditional mean transformed loss, evaluated at
  the same preference path. Replace this by candidate minus reference loss of
  each individual head for its respective constraints. With w the original
  equal-speaker weights, set R(d) = (511 w'd + max_i d_i)/512.
* Minimize R of the bounded loss subject to R no larger than zero for each head.
  Additionally keep the nominal mean transformed loss nonincreasing for each
  tuning speaker. The reference is feasible. Search the continuous domain with
  global supports and dual lower bounds. Include the empirical cost of extra
  protection relative to the previous unconstrained plan. Preserve numerical
  failure or a weak bound in the record.
* Reprice actual Q24 orders directly. Admit an update only if all constraints
  hold at deployment precision and the robust objective is strictly negative.
  Exact unchanged orders are eligible. Favor the reference over a numerical
  tie or an unverified improvement. Retain and recheck all three adjudications.
  Compare actual payments, both risk orderings, per-head losses, and the
  same 1/512 reweighting on an independently declared evaluation set later.
* No contamination in the exponent, no alteration of clips or input perturbation.
  This is robustness to the support weights only. A new speaker or an arbitrary
  signal shift can invalidate any fitted guarantee.
