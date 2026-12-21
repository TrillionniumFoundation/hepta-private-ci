# ROOT review: discrete NDU to continuous control

I read the complete 491-line proof `1aa12bfae93200ee7fdb48719951c8238eed9705`, its source readset and delivery. The following claims are accepted as conditional mathematical derivations, with no new scientific execution.

For bounded conditionally centered innovations with identity covariance, uniform C^{1,2} remainder, fixed alpha in [0,1/2] and a common [0,1] continuation domain, the h-dependent profile F_h(u)=(1+beta*h)u+gamma*h*u^3 first implies R_h-v=O(h). Substituting this bound into the implicit identity gives phi_t+L^a phi-alpha*||sigma^T grad phi||^2-beta*phi-gamma*phi^3. Uniformity in actions justifies the supremum step. The STOP obstacle has sign max{G_stop-V,H[V]}=0.

The proof correctly distinguishes cumulative terminal cost c*V_C from an added instantaneous reward; it retains the full finite-jump second moment E[(J-v)^2]. Its bounded skew innovation example gives a mean remainder (3/16)*h^(3/2), so second-order weak accuracy is not inferred. Once-terminal quantization and repeated per-step error have different sufficient precision scales. The fixed current profile 9u/8+u^3/64 is not itself an h->0 family; a positive constant test exposes this directly.

This acceptance does not supply PDE comparison, process convergence, encoder state sufficiency, shared-parameter global optimality, or a feasible checkpoint. Those are not consequences of the local proof. No current numerical profile, original kappa gate, experiment menu, output or unknown job state is changed. ROOT has not executed a new numerical example for this review.
