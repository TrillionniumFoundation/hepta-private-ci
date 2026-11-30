# Retained completed research; no repeated DP or threshold experiment

The earlier fixed-B quantitative study already evaluates the proposed
forced-nonoptimal counterfactual. In regret_bound.best_without, exactly the
given action at one node is removed, every other state's full allowed set is
retained, and an exact reverse DAG Bellman pass returns the initial value.
This allows all upstream avoidance of that node. certify caches each distinct
(world_index, node, winner), saving upper, without_value, gap and weighted_gap.
The original 32-world weight is exactly 1/32.

Source: hepta-private-ci e652990809bf3952be2a156cf11fe116ea7361d3,
qualification/wsp_renewal_regret_bound_20261129/regret_bound.py,
SHA256 7e39b7b3446df0093ece537b2a948442d9a16c8ff6594e91b0d7c6a3869d16de.
The original frozen actual adapter is fdcab0e4c26a300c0be5a7ebddefb55eb5f34201,
qualification/wsp_renewal_regret_actual_20261130/. Its exact fit53 result records
45 such node losses. This is a different quantity from minimum optimal-policy
hitting mass, even though the necessity proof separately used that quantity.

The subsequent completed loss-filtration study already retained original
lambda entries at every distinct positive weighted-loss threshold. For each
subset it saved unscaled alpha-beta/2 and the exact best nonnegative scalar
multiple of the same retained direction. For beta > 0 and alpha > 0, that
scale is alpha/beta. Thus an unscaled-only repeat cannot improve this recorded
finite-family result.

Source: hepta-private-ci c6c69a6ff3304e223e608cb67e5b74df033ef088,
qualification/wsp_loss_threshold_filtration_20261130/loss_filtration.py,
SHA256 c3cb2107b586d566bf229ea565e2e9643448437188034ec96bb96a391aeb7cae.
Frozen actual adapter: 84b44753dd180331355d102dfbe780f26799a88c,
qualification/wsp_renewal_loss_filtration_actual_20261130/.
The retained original fit53 result is 55,534 bytes with SHA256
c0617aadad6bc4b5d313e50b1b8b5648ed1cd31f6ef0196fe8177fdf56685f70.
Its earlier complete readback covered all 32 thresholds and found no increase
of the original strict loss floor. No test, DP, solver or arithmetic sweep is
repeated by this source audit.

The original necessary archive is a small report archive; no authenticated
complete exact per-state V/Q cache has been located in it. The later
reconstruction's raw_q/aligned_q arrays are single-rounded F64 targets and
must not be promoted to exact Bellman caches. This absence is not a reason
to repeat the already-computed counterfactuals, whose exact scalar results
are retained in the quantitative study.
