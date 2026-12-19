# Neural conditional recursive utility: finite kernel v1

Frozen before execution. All twelve original generator plus residual adapter
checkpoints stay frozen. No fitting, checkpoint selection, hyperparameter
selection or access to old sealed test seeds is performed.

Generate 32 requests with NumPy seed 930101, uniform over the 60 IID factors.
Each block of eight sees only one modality, with independent Gaussian noise of
known standard deviation 0.30; other modalities are zero. Masks are observed.
Compute the finite posterior by the known Gaussian likelihood and uniform prior
in float64, using the recorded unrounded observations. The neural encoder sees
their float32 version. The actually sampled target is stored for reproducibility
and never used for policy selection. Subsequent independent generation noise
does not update this posterior. The target is resolved for scoring only at STOP.

Horizon two. Each action applies the frozen residual update, adds an independent
fair plus/minus perturbation before its only decode, and retains the full core
state. Directions are the first four nonconstant orthonormal DCT vectors in
width 12, fixed by modality. Evaluate perturbation L2 norms 0, 0.05 and 0.20.
This is a rank-one discrete kernel, not learned or isotropic diffusion and not
a claimed continuous FBSDE discretization. Enumerate all 73 action/noise states,
including duplicate zero-noise branches. Validate the zero-noise transition
against the frozen residual function.

For reward C_eta(X)=-log E exp(-eta X)/eta (mean at zero), STOP at depth d
aggregates hidden-target utility with eta_d. Continuation aggregates the two
next-state values with eta_d after subtracting the known action cost. Use all
profiles (0,0,0), (4,4,4), and (2,4,8). The schedule is externally declared in
the fixed task standard; the controller cannot rewrite it. Variable eta keeps
the specified target revelation time and cannot be replaced by one flat CE.

For each input/profile/budget obtain exact finite-known-model feedback value
and values of all 21 predetermined paths under the same information and risk
structure. The strongest open-loop comparison can choose a path conditional on
input but commits before future noise. It is not a learned held-out fixed
baseline. STOP wins ties; modality tie order is 0..3. Use generation budgets
13872, 17376, 25184 including initialization/decoded outputs (10368 MAC);
action costs [3504,3504,3600,5328]; kappa=0.01/18336. Mask invalid paths.

Verify every chosen generation trace obeys its budget; feedback dominates
every legal conditional open-loop value within numerical tolerance. For
constant eta flatten selected terminal outcomes with exact posterior and the
four equally weighted future coin sequences; flat and nested values must
agree. Retain expected U, expected and maximum generation MAC, node values,
actions, open-loop values/masks, and chosen terminal node IDs. This is finite
float64 numerical verification, not a directed-rounding proof.

The planner actually enumerates alternatives and evaluates the known utility
dictionary. Its actual neural Linear MAC is separately measured, along with
phase/overall time; posterior, nonlinear operations, Bellman work and memory
are outside the Linear count. Planner cost is not free deployment computation.
Report when full planning exceeds the small request budget. This reference
does not establish a budget-feasible deployed critic or scalability. The
conceptual state retains latent, full core state, depth/budget, input mask and
target belief; no claim that a compressed latent alone is a sufficient belief
state is made.

Require CUDA through HeptaRuntime Colab/Kaggle, source <=480 seconds and
provider <=600 seconds. Retain frozen input/source/protocol manifests, inputs,
targets, posterior, directions, complete per-state/per-target U tables, values,
actions, masks, probability weights, counters and failure logs. Independent
NumPy audit must recompute Bellman, open-loop, trace and flattening identities.

Completion establishes actual neural forward integration with this finite
conditional recursive utility profile only. It does not establish full NDU
preference dynamics, continuous FBSDE learning, gradient-free weight learning,
calibrated human utility or a superior multimodal foundation model.

Settlement contract: STOP immediately resolves the target at the current eta.
This is not a fixed-horizon settlement contract. Earlier STOP can avoid a later
risk-aversion increase; that effect is not evidence of improved model quality.
Raw values from different eta profiles must not be ranked as capability gains;
common external utility and generation costs are reported separately.
