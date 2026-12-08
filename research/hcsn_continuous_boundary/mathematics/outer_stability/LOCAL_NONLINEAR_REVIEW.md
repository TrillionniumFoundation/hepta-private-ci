# Independent in-session review of the local nonlinear theorem

These checks were performed by the root and sibling research agents in this session on 2026-12-08. They are independent mathematical reviews within the session, not external peer review. The reviewers did not independently rerun the complete numerical qualification.

## Root review

The root read the complete draft of [LOCAL_NONLINEAR_STABILITY.md](LOCAL_NONLINEAR_STABILITY.md). It checked the moving initial physical position `b0+x`, the resulting `h(t)-h(0)=O(t)` cancellation, the first- and second-variation powers in the initial source, the `T>tau` birth-source space and final-strip derivative continuity, the whole-velocity-history implicit-function theorem, and the equilibrium-relative intermediate-time estimate. It found no blocking error in these arguments.

The root requested two corrections: justify the Durbin equation directly for Lipschitz walls without claiming smooth functions are norm-dense in `W1,infinity`, and fix a missing LaTex backslash. Both were addressed. The first correction now occupies §2: the Gaussian-tail identity first proves that the first-hit measure has an L1 density, then its differentiated form and the sub-wall Gaussian-density identity yield the Durbin equation almost everywhere.

## Sibling review

The sibling weight-training agent independently read §§3–9 and found no circular step or substantive blocker. It checked the arbitrary-L1 initial-source envelope, the final-time birth-potential derivative, bounded observation kernels after spatial integration by parts, the explicit `O(sqrt(H))` suffix bound, the finite causal block inversion, and the long-step contraction.

The sibling then reread the revised proof, including the direct measure-to-density argument for Lipschitz walls and the displayed suffix constants. It found no new blocking issue. A remaining notation typo in the first Gaussian-tail display was corrected from `ds` to `dF(s)`, consistently with the derivation and its explanatory paragraph.

The reviews specifically retain the distinction between an eventual full-state C1 map and an invalid short-time joint-C1 assertion. The whole-history implicit-function theorem is applied to the boundary velocity, not to an intervening short-time full-state map. The recent-reset derivative is bounded only after proving that recent release density is bounded when the terminal time exceeds the refractory delay.

## Scope upheld by the reviews

The conclusion is local nonlinear exponential attraction of each of two specified equilibria of the autonomous **scalar half-line** reset-QVI neuron. The state consists of the boundary, the complete active density in a specified exponentially weighted L1 space, and the complete refractory age density. Initial data are normalized nonnegative densities near the corresponding stationary law, with relative initial coordinates as stated in the proof. The decay rate may be any fixed positive number below `.05`.

The local attraction radius and transient constant are existence bounds, not numerically certified basin sizes. These reviews do not establish attraction from point-reset initialization, a global basin partition, arbitrary linked-network stability, equilibrium equivalence for a finite permanent-escape solver, or any task-performance advantage.

## Numerical qualification

[EVENTUAL_SMOOTHING_QUALIFICATION.md](EVENTUAL_SMOOTHING_QUALIFICATION.md) records eighteen actual FV/B3/FIFO runs and three complete-state finite-difference checks. Every state, tangent, and finite-difference endpoint is retained in the accompanying compressed array file. These are mechanism and implementation checks under a prescribed constant wall. The nonlinear theorem is established by the analytical argument, not inferred from those runs.
