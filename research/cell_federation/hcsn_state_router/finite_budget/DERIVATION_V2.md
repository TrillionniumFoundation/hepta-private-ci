# Finite-block edit budget for the dynamic circuit — V2

Status: algebraic consequence of DYNAMIC_TRACKING_V2.md. No new numerical
control, model prediction, training run or scheduling measurement.

Use the same invariant domain, common weighted norm, actual publication clock,
fair-update window H, state age D and parameter age P. Let B=H+D,
0<=kappa<1, epsilon>=0 and delta>=0. Delta bounds adjacent complete published
maps. Set g=1-kappa, R0=epsilon/g, K=(B+P)/g+B/g^2>0 and R=R0+K delta.
The existing theorem gives E_k<=R+kappa^k max(E0-R,0). Here k is the proof's
covering-block index, not a model-call count or wall time. E0 must bound the
actual initial history and cannot be selected after seeing the outcome.

## Finite-horizon admission

For integer k>=1 and tolerance tau>=0, set a=kappa^k and

    R_cap = min(tau, (tau-a E0)/(1-a)).

If R_cap>=R0, the sufficient finite-block drift budget is

    0 <= delta <= (R_cap-R0)/K.

Then E_k<=tau, and the same envelope stays within tau at every later block.
If R_cap<R0, this bound cannot establish the specified horizon even at zero
edit drift; this is not a claim of physical impossibility.

Proof. If R>=E0, the envelope is R<=R_cap<=tau. If R<E0, it is
a E0+(1-a)R<=tau by the second cap. For later blocks, a decreases and the
envelope cannot increase. Substituting R0+K delta gives the rule.
When E0>tau and 0<kappa<1, the finite-horizon cap is strictly smaller than
the steady-state cap. For kappa=0 and k>=1 it instead equals that cap.
Neither a local objective decrease nor a utility improvement was assumed.

## Earliest block established by this envelope

For 0<kappa<1, E0>tau and R<tau, a sufficient first block is

    k_min = ceil(log((tau-R)/(E0-R))/log(kappa)).

An implementation must verify the resulting integer inequality or round
outward; floating logarithms must not admit one block too early. Exact
rational or conservative fixed-point evaluation of the admission rule above
avoids logarithms altogether.

If E0<=tau and R<=tau, the envelope stays within tau. If R=tau<E0 and
0<kappa<1, this envelope remains above tau at every finite k. For kappa=0,
one covering block instead gives E_1<=R, including R=tau. The k=0 case uses
the actual initial bound separately; do not divide by 1-kappa^0.

## Execution consequence

Choose the required covering-block horizon and valid initial-history bound
before admitting a drift rate. A four-transition version control cannot
inherit a sixty-transition convergence claim merely by sharing kappa.
Sparse topology does not establish a fixed H on an overloaded scheduler.
This argument does not establish a wall-clock training advantage.

The exact drift prefix and latest actual records give a separate a-posteriori
current-proxy residual bound. Their publication clock, executed old-map
identity and stored prefix must remain intact. This finite-block rule does
not replace materialization, authority, outcome evaluation or reward gates.
