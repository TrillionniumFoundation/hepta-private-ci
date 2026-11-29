# Necessary-row upgrade of an existing fixed-B outer certificate

This separate component does not alter the completed first study, run a neural
forward, call an optimizer, construct a candidate, or sample a world. It checks
whether some rows of an existing nonnegative multiplier witness are necessary
for every policy that attains the same fixed-B upper values.

## Exact minimum hitting mass

Let U be the fixed-B Bellman upper and O(s) its complete set of maximizing
actions, including all ties. These sets use the original edge costs and terminal
payoffs. For a target node t, define M_t(t)=1. At other nodes take the minimum,
over actions in O(s), of zero for a terminal action or sum p M_t(child) for a
continuation. Target t is absorbing for this auxiliary calculation only.

Backward induction proves M_t(initial) is the minimum target occupancy over
all deterministic policies selecting actions from O. It can exceed one when
the stored nonnegative edge weights do not sum exactly to one. Nothing is
renormalized. Edge fees affect O through the original Bellman problem; they do
not enter the separate reach-mass calculation.

Any initial-upper-attaining policy uses O at every positively occupied state,
by the exact nonnegative Bellman-regret identity. Its unreachable choices can
be completed with O actions without changing reachability or value. Thus
M_t(initial)>0 proves every upper-attaining policy reaches t with positive mass.
If O(t) is also a singleton, its unique action is necessary for all such policies.
If the minimum is zero, this sufficient test says nothing about whether a
shared neural head can implement the avoiding policy.

A unique-action forward closure is cheaper but incomplete. Two tied optimal
routes can merge at t even though that closure stops at the earlier tie. The
minimum-hitting calculation recognizes that t remains mandatory. Conversely,
an optimal route that bypasses t, or a zero-weight incoming edge, does not
establish necessary positive occupancy.

## Reusing the original outer system

The audit rebuilds the original lowest-index optimal target and original support,
then reuses the executed first study's unchanged policy_cell builder. The full
row order, binary64 A and outward b, row identities, complete original binary64
multipliers, input family and module source bytes have explicit digest bindings.
Every original nonzero multiplier is considered; no small-value threshold is used.

Keep a multiplier only if its row's winner is the unique optimal action and
the row's state has positive minimum hitting mass. All other coordinates are
set to exact zero. The original safe_q.exact_dual kernel evaluates both the
complete original vector and this filtered vector on the same original outer
rows and the same radius. No multipliers are optimized or rescaled.

The filtered lower bound may increase or decrease: deleting a row changes both
the linear term and the squared norm of the sum of row vectors. The controls
cover both directions. Only the recomputed strict inequality D > ||Q0||^2/8
upgrades the result to exclusion of jointly attaining all required graph uppers.
Otherwise the result is NO_UPGRADE, not feasibility or impossibility.

The outer rounding enclosure depends on the original radius. Neither sqrt(2D)
nor a displayed ratio is a certified required radius for actual F64 policies
outside that ball. Any new radius requires a new enclosure and separate study.

## Binding, cost and limits

The mathematical bindings do not authenticate a private artifact's origin.
A future owned driver must verify the original complete source/input/row and
multiplier artifacts and numeric premises before invoking this component.
Current flags remain source_authenticated=false and actual_head_validated=false.
The complete original lambda is bound before filtering, so a caller cannot
supply a preselected convenient subset under the same identity.

Limits are 32 graphs, 20,000 total nodes, original 200,000 affine rows, 4,096
nonzero multipliers, 32MiB canonical binding bytes, and 8,192 bits per explicit
computed hitting fraction. Failed prefixes remain in the work dictionary;
Python internal temporary integer operations additionally need an owned CPU
and memory envelope. Each distinct relevant unique-action node incurs one
exact minimum-hit DP. Rebuilding Bellman profiles and original rows, source
reads, both exact dual evaluations and all failed work must be charged.

Eight manufactured controls cover merging optimal ties, bypasses, zero edges,
initial and absorbing targets, nonunit stored mass, a useful upgraded witness,
both directions of dual-bound change, full binding corruption and budget
failure. No actual fit37/71 result or upgrade is asserted here.

If no upgrade is obtained, the existing [complete action frontier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a660cef5593fc7e1422687165e529dc117162e32/qualification/wsp_renewal_global_frontier_20261129/THEORY.md)
remains the fallback. Branch only at a node proven reachable by the current
prefix, include every relevant optimal tie, and retain every unresolved prefix.
A numerical failure or a budget cap cannot remove a branch.
