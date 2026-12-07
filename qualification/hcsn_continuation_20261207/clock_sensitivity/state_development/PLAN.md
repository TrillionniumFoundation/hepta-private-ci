# Separate state-learning development slice

This directory does not replace, repair, or complete any frozen v2 confirmation.
In particular seed 860239's ambiguous provider submission remains unresolved;
no execution here supplies that missing confirmation.

## Fixed-state memory question

Use exposed population 880003 at its original 128-example count, hidden seed
860201, all nine original arms, and three frozen profiles: original legacy32,
strengthened ordinary native x2, and the half-Euler/cubic candidate. The readout
bytes are the already sealed stable heads; no fitting or selection occurs.
Insert 0, 10, 20, or 40 zero-input steps before the query, corresponding to
0, 0.25, 0.5, or 1 additional second. Query each identical (a,b) pair both ways.
Report task MSE, output variance, common-memory gain and query-interaction gain.
Stability accompanied by lost query interaction is a failure to preserve memory.

For the candidate, evaluate the entire state tangent basis at the recorded
pre-query states of indices 0 and 17, at 0, 20 and 40 extra steps. On probability
arms, compute the exact induced L1 norm of this local Jacobian restricted to
zero mass in each population using half the maximum within-block column
distance. The readout uses the corresponding dual norm. These are local
trajectory derivatives, not a global contraction certificate. The analytic
finite-horizon bound is [1+hG(1+hG/2)]^T with frozen H, bounded drive and per-block
mass one; it may be loose. Tanh is separately reported without that probability
generator bound. The calculation is FP64, not verified interval arithmetic.

## Minimal next learning mechanism

Only the scalar direction R(theta)=theta R0 is trainable; geometry, H, input map,
release delay and readout stay fixed. Forward eligibility follows
E[t+1]=J_state F E[t]+partial_theta F, without targets, reward or a backward time
tape. A separately supplied terminal error may then multiply the readout
eligibility. This is exact forward sensitivity for one shared recurrent
direction, not full-matrix R learning or a proof of biologically local credit.
The existing older implicit-clock implementation already has BPTT; the new
slice checks this different, frozen half-Euler/cubic state map.

Before an update experiment, seal its finite update budget, theta trust region,
training-only objective, matched frozen and shuffled-credit controls, and
validation acceptance criteria. Require simultaneous task improvement, each
original view's retention, delayed query-interaction retention, and internal
clock/readout stability. Recompute feedback bounds after every theta change.
Do not infer contraction from fixed-drive positivity or count a changed file,
nonzero gradient, or more optimizer/search work as RSI.

## Derivative evidence before any training

`verify_trace.py` uses exposed train population 880001 at the original count
256, then indices 0,1,2. Nine arms and nominal/quarter meshes compare the new
forward feature map to the separately compiled frozen implementation. Three
central-difference epsilons check the R direction; an independent state-direction
check tests the other derivative term. The first run took 3.62 seconds, had
zero feature replay error, maximum best relative R error 3.36e-10, and maximum
state-direction absolute error 2.84e-11. These checks establish implementation
consistency for those cases and do not establish learning benefit.
