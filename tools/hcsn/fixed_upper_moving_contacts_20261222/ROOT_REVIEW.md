# Root review: contact convergence and recorded event diagnostics

Reviewed theory SHA256: 2c41e4387ce4a396549c27c107d261911481073c44a0c3db9637295f71d354c5.
Reviewed study: e939217c8eec70d7f42798c59c7474c309de9c418a38c3b03289f38266b47766.
Reviewed event audit: 28e4edfdd1f336f83757dfc59470abb3316cf58e9ab0a5209df79517e419a0f8.

The root read the complete proof, protocol, study and event-audit source. No numerical rerun or scientific-source modification is represented by this review.

## Mathematical argument

The boundary interval stays strictly below R<H and the field normalization is bounded away from zero. On any finite admissible compact region, each branch is analytic with bounded derivatives, and the first derivatives match at the two separated seams. The resulting field is C1,1. Its time dependence through the exact held-target boundary is smooth.

Differentiating every RK4 stage gives RK4 applied to the augmented state/sensitivity system. The augmented field is locally Lipschitz on bounded sensitivity sets. These facts justify the conservative global state O(h^2) and sensitivity O(h) bounds without assuming isolated contacts.

For finitely many transverse crossings, the exact state remains at distance proportional to time from a seam near each crossing. The preliminary O(h^2) state error, together with the O(h^2) discrepancy between a stage state and the exact state at that stage time, permits a fixed-width O(h) exceptional neighborhood. It contains O(1) grid steps per crossing. Nonexceptional steps stay on one analytic branch.

State defects are O(h^3) on exceptional steps and O(h^5) elsewhere; augmented defects are O(h^2) and O(h^5), respectively. A uniform finite-horizon stability recurrence then yields the stated O(h^3) state and O(h^2) sensitivity bounds. Endpoint observations preserve those rates because their first derivatives are locally Lipschitz.

These are conditional upper bounds. The proof does not cover grazing or accumulating crossings, a changing control-hold clock, or arbitrary noncausal multilayer integration. It does not imply monotone observed errors under every grid halving.

## Source and evidence interpretation

The continuous reference integrates the state and complete five-coordinate variational equation with DOP853, using the same qualified field derivatives. Finite differences instead test the finite RK4 map. The two checks answer different questions and are reported separately.

The event audit defines its own C1 Hermite interpolation through saved substep nodes. Exact rational arithmetic proves positivity of its quadratic position derivative. The decreasing exact exponential boundary and rational endpoint signs then establish its contact counts. This proves a property of that declared interpolant, not of an unspecified RK4 continuous extension.

The event root is obtained by a binary64 Brent solve with 90-digit residual evaluation; the root itself does not have 90-digit accuracy. Field-supplied Hermite slopes and the prescribed computed target are also binary64 data. The saved residuals and comparison to the continuous reference remain useful diagnostics without being interval enclosures for the ideal ODE.

## Outcome

The conditional convergence argument and discrete derivative chain are consistent. The nonmonotone refinement pair must remain visible. Publication is supported within the stated hypotheses and numerical scope.
