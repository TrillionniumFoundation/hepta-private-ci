# Development-only first-divergence coverage, before solving

Two arms use the same177 development worlds, E6, READ49 and radius
0.6290078693833516. Both laws are optimization inputs. No exposed confirmation
world enters fitting or target selection. The earlier145 utility candidates
(both exact Q^E6 advantages>1e-6 and positive E6 occupancy in both laws) form
the common pool. Cost retains only the108 with both call advantages<=0.

Globally, crossing is allowed only if both utility advantages>1e-6; cost also
requires both call advantages<=0. Other READ states retain E6. Among baseline
root-reachable states, only the arm's eligible states may cross. Safe states
outside baseline support may change; all actual advantage signs are checked.

Compress each baseline DAG to eligible states. r_i is first eligible-hit
probability; T_ji is next eligible-hit probability after baseline action at j.
All r,T,M come from the exact normalized original law; M_i is E6 occupancy.
Unhit flow satisfies y_i+t_i=r_i+sum_j T_ji*t_j. Binary z_i chooses crossing,
with0<=y_i<=M_i*z_i and0<=t_i<=M_i*(1-z_i). Thus y is first-divergence mass,
not full candidate occupancy. Ancestor contributions are not double counted.

Global nonnegative one-step advantages imply DeltaV(s)>=A_U(s). Therefore
the first-divergence identity gives DeltaV(root)>=sum_i y_i*A_U(i). Maximize
the minimum of the two law-specific equal-world mean lower bounds. This is a
lower-bound objective in a restricted policy family, not global NDU optimality.

Use scipy.optimize.milp/HiGHS, fixed180s solver limit, requested gap0, presolve,
one thread. Retain any incumbent and its solver gap. READ coordinates are in
[-rho/7,rho/7], rounded inward; this box is inside the49D L2 ball. Big-M bounds
derive from that box. Crossing margin1e-6; retention=min(1e-8,parent gap/4).
Every score inequality is tightened uniformly by1e-12 before float solving.

Then solve min0.5||delta||^2 for the incumbent's complete selected/retained
actions with SLSQP ftol1e-14,maxiter2000. Serialized actions, all margins, exact
advantage signs, radius and frozen nonREAD words must pass. Otherwise abstain;
no alternate target or retry. Preserve all raw failures. Each arm CPU<=300s,
wall<=360s. Exact post-check uses original first-hit and full-policy DAGs.

Floating MIP values are not exact global optimality proofs. For one subsequent
new64 test, history4432 includes the first exposed64. Freeze both new arms with
existing fourBP/E6/R3/old twoDirect before entropy. Preserve every round and
negative result; do not pick the best round to claim significance.
