# Frozen H2 neural last-head VJP audit v1

Freeze this protocol and all new source before computing new scientific
derivatives. Retain every declared cell and every direction/step. No training,
policy reoptimization, model/noise/eta selection or source-protocol revision.

## Fixed grid and objective

Seed11 hepta/ordinary x latest/initial_only; existing32 requests from seed930101;
all73 nodes and60 hidden targets; fixed noise norm0.20 and budget25184.
Profiles neutral=(0,0,0), constant=(4,4,4), increasing=(2,4,8).
Use the already audited fixed-T saved policies, NOT the original immediate-STOP
contract. STOP freezes outputs and settles with terminal eta. Hidden posterior,
fair generation coins, path fees, hard budget and actions remain fixed.

For each request compute its complete fixed-policy conditional recursive NDU;
the parameter objective is the arithmetic mean of those32 values. There is no
additional cross-request CE. Only the5200 last-affine decoder weights/biases
vary. First head layers, encoder, core, residual drive/delta and all node latent
states are fixed with respect to those parameters. Heads do not feed back into
the generator under the fixed policies. This is the H2 last-head subspace,
not the full generator/actor parameter gradient.

## Identity and state reconstruction gate

Bind original manifest520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d,
residual manifest9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a,
recursive result61980a77e711e395d1a2118851f5e5f94af5f0cfd761c8cecf9e821393128091,
recursive manifest038ca6c0b4526e295544ee43bdc7e11da3cf593a0584bcb1e511d929136c3b80,
fixed-T analysis92da24f2810eb76441ee492030d6db107b70a72718400839024df5b5827fbef8,
fixed-T manifest79b1bee04251ba26a872a746797a3fb4e7cefd2a8861bc00e0929d6a6999ab2d.
Check all used checkpoint/evidence bytes and SHA256 plus every reused source.

Use an independent NumPy/SciPy float64 reconstruction of encoder, LayerNorm,
frozen-interval first-passage core, residual context and all73 latent states.
Observations and constant noise vectors first follow the original float32
input conversion. Independently replay the frozen source on Torch CPU float32,
without gradients or updates. Require all latent/core coordinates to agree
within3e-6, all reconstructed U to agree with original GPU tables and CPU
frozen-source U within3e-6. Use declared branch-specific mean-reset dynamics.

The original recursive NPZ has only U, not modality losses. Do not claim old
loss-array comparison. Check every new modality loss against frozen
base.losses in float64 on the same new predictions, allowance2e-12. This
loss check is a new independent reconstruction, not original loss evidence.

## Composite adjoint and independent parameter differences

For each frozen request policy, recompute dV/dU using recursive_adjoint.py on
the reconstructed float64 U. Verify nonnegative mass summing to1, unchanged
terminal nodes and exact physical path budgets/MACs, and reconstructed root
value within3e-6 of the saved fixed-T value. Match an independent vectorized
fixed-policy value recursion within2e-12. Constant-eta root values also match
a padded coin-path terminal flattening that includes path-dependent fees.

For each terminal node, contract over hidden-target weights BEFORE applying
the24-feature final-affine VJP. Accumulate by request and then average. Never
allocate an [requests,nodes,hidden,5200] tensor. Holding the risk weights fixed
in this first-order VJP avoids double differentiation.

Use the same10 predefined unit directions as the STOP audit:8 separate
sin(index+1) head weight/bias blocks, then dense sin/cos across5200 parameters.
Retain centered differences at h=1e-4 and1e-5. Every perturbation uses an
independent Torch float64 last-head/true-quality forward with frozen first
head layers and node z, followed by the independent fixed-policy recursion.
Only the union of reachable terminal node/request pairs needs reevaluation;
this is exact for the declared fixed-policy objectives, not result filtering.

Check all7680 request-level and240 mean-objective directional derivatives.
Allowance5e-9+1e-6*abs(analytic derivative), no best-step selection.
Also check text-common-logit-shift invariance (2e-12), fixed-policy costs,
all32 request values and risk mass. A chosen tie-broken policy gradient is
not every directional derivative of a reoptimized max-policy objective.

## Outputs and computation

Save all four reconstructed node-z/U/modality-loss artifacts, saved policies,
mean5200-parameter gradients for all12 cells, all request-level direction
projections, full FD root values and summaries, source/protocol/input hashes
and a manifest. Intermediate request-by5200 gradients may be streamed and
discarded after their complete directional checks. Posterior and original
source evidence remain bound, without duplicating large input archives.

Use existing ROG CPU venv with NumPy/SciPy/Torch, one CPU thread, no package
installation, no GPU, no new training. Record wall time, exact frozen-source
Linear-hook counts, and declared NumPy/FD linear work separately; nonlinear,
memory and validation work are not free deployment inference. Bound runtime
to300 seconds and memory to1GiB. Preserve a failed run and its reason if any
predeclared gate fails; do not widen tolerances after inspecting values.

This is a smooth float64 interpretation of frozen model parameters and
reconstructed state, not a derivative of IEEE rounding. The fixed-T H2 policy
class is explicit, not the whole positive-cost budget horizon. No training
improvement, model superiority, belief calibration, global neural optimum or
deployable planner-cost claim follows from this derivative audit.
