# Continuous portfolio choice on the four-date observation tree

Reuse all 24 trained [networks](TREE_RISK_ZH.md), original prices, current
signals, conditional empirical law, random expiry and [integer comparison](TREE_POLICY_ZH.md).
No voluntary stopping for this comparison. All people are known. Do not
use the nine reserved people. No training on diagnostic panels. Treat the
neural proposals and two endpoint spending schedules as fixed instruments.

* Choose one real number in [0,1] per paid history at each of the first
  three dates (8, 52, 104 variables). Scale both pairs of the signed
  exposure at that history by this number. Respect all cash and per-head
  terminal margins. Any nonnegative-payment constraint coupling a parent
  and a child stays in the optimization. Include both endpoints.
* Optimize the moving-risk price. Price the same controls under constant
  risk. Solve a separate constant-risk control on the same opportunities.
  Report the entire 2 by 2 table. Retain the five-level and all-on price,
  rounding losses and every non-improvement. A global upper bound must
  apply to every feasible history-dependent fraction, including fractions
  that violate the fitted solver's search heuristics. Derive it separately
  from any local numerical convergence flag. Compare to the independently
  evaluated incumbent, use an explicit rounding margin and report the
  gap. Report numerical bounds as numerical. No claims of exact real
  arithmetic or global neural-network training optimality.
* Check by enumeration on small trees, by original endpoint replay and by
  directional derivatives away from nonsmooth points. Round chosen controls
  to Q24 and pairwise signed displacements toward zero. Repair at the
  current node from prior paid amounts if necessary. Recheck payment
  identities, nonnegativity, fees, transfer and common information. Compare
  price before and after rounding. Publish decisions and checks on training
  before revaluation on the other 3,072, 11,732 and 796 records. No model
  selection on those panels. Preserve all four component losses and
  individual contrasts.
* Reuse the previous controlled environment for this private calculation.
  No new model dispatch. No recording-level data or weights in GitHub.
