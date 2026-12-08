# HCSN boundary and phase mechanism study

Prepared 2026-12-08, before this study's cloud execution and results.

## Questions and scope

1. Does the production Pen phase formula contain a reset-independent leaky
   component? Verify the identity and event derivatives independently.
2. How much does its remaining phase bump contribute to the existing model's
   predictions? This is a retrospective checkpoint ablation, not a newly held
   out generalization experiment.
3. In a small, equal-epoch PenDigits study, how do exact-event phase cells,
   their leaky ablation, surrogate LIF cells, a small Transformer and an MLP
   compare? This measures this budget and initialization procedure, not the
   best possible member of each architecture family.
4. For the *same frozen features and the same quadratic objective*, does a
   direct readout solve reach the objective of a strong gradient solver more
   quickly? Account for feature extraction and selection, not just the solve.
5. Can a spatially varying birth--death generator be compiled from two
   discounted boundary observables without BP, and what fails when the
   discount or observation conditioning removes identifiability?
6. How should a genuinely moving boundary transport surviving probability,
   refractory cohorts and derivatives between input blocks?

The last two questions are mathematical/operator experiments, separate from
the PenDigits architecture comparison. The Pen phase family is not the full
stochastic population model used by the other recent HCSN branches.

## Fixed identities

- Main: `494689d10dde0883f9140b9ed6c42f1c97833fac`.
- HCSNPD01 checkpoint SHA256:
  `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`.
- Cloud source SHA256 after the observed-CUDA arithmetic guard:
  `c8b1560663bd22ee82c7b5ccdb71cf1f961cfead4bd4f866dce011051bd9b754`.
- UCI PenDigits official archive, dataset DOI `10.24432/C5MG6K`.
  The downloaded bytes and resulting split identities are hashed by the run.
- Fit/validation partition: per-class seeded shuffle, seed 812080,
  20 percent of each official training class reserved for validation.
  The official writer-independent test file is unchanged.
- Initialization seeds: 812081, 812083, 812089. All results are retained.

The fixed 1025-by-2 table comes from the existing checkpoint. It is a shared
structural prior for the phase, leaky and LIF arms; this experiment does not
derive or independently validate its He--Xiong equation residuals. Learned
embedding, gain and readout parameters for the training comparison are newly
initialized, not copied from the checkpoint. The Transformer and MLP have
their own declared inductive biases. This is not a comparison with pretrained
foundation models or a demonstration that the entire system learned from
unstructured data with no prior knowledge.

## Mathematical mechanism

Between resets let `dv/dt = d - v`, `dz/dt = -z`. At threshold `v=1/2`,
reset `v` to zero and increase `z` by one. Then `q=z+2v` is continuous and
satisfies `dq/dt=2d-q`, including across a reset. With held drive it has the
event-free update `q_next=exp(-h)q+2d(1-exp(-h))`.

The additional bump is `0.2 exp(4-1/(p(1-p)))`, `p=2v`, extended by zero
at its endpoints. Its ideal extension is flat at both endpoints. The actual
floating-point implementation also has clamps and a piecewise-linear table;
no claim of global analytic smoothness is made for that full implementation.

The event formula admits at most one crossing per step because `h=0.2`,
`0.15<d<1.85`, `0<=v<0.5`, and the reset-to-threshold time at maximal
drive is `log(1.85/1.35)>0.2`. This is not a generic multiple-event solver.
Safe operands are used in the inactive `torch.where` branch. A deterministic
double-precision central-difference test checks 24 gradient coordinates.

## Learning and selection

All five trainable architecture arms use 60 epochs, batch size 512, Adam
learning rate 0.003, weight decay 0.0001 and cross-entropy. They have close,
not identical parameter counts, recorded in the output. Validation occurs
at epochs 0,10,...,60; minimum validation cross-entropy chooses the state.
All 15 chosen states are saved and hashed before any joint-model test score
is calculated. This is a fixed-budget comparison, not a time-to-target or
hyperparameter-tuned state-of-the-art comparison. The Transformer is a tiny
eight-position classifier, not a proxy for the quality of a multimodal LLM.

The frozen-feature study uses the same newly initialized phase/leaky bodies
for both solvers, train-only mean/scale, and squared one-hot error plus ridge.
The four penalties are 1e-6, 1e-4, 1e-2 and 1; validation MSE selects one.
The reference solve uses an augmented least-squares system. L-BFGS uses the
selected identical penalty, FP64 arithmetic, strong-Wolfe line search and
up to 1500 iterations/3000 evaluations. Its actual objective gap, prediction
difference and evaluation count are reported, including nonconvergence.

Feature extraction is reported separately and includes all three splits.
The direct timing includes all four penalties; the L-BFGS timing includes
only its one selected penalty. No writer-LLM work is charged because this
experiment uses a prewritten algebraic solver, not an autonomous LLM editing
session. These head timings cannot be used to claim faster full encoder
training. Test features may be extracted before head selection, but are
never used to compute normalizers, objectives, targets for fitting or choice.

## Execution and precision

Use a new HeptaRuntime-managed cloud task, preferring an available T4.
Require an actual CUDA tensor matrix product with a checked result, device
name and synchronization. Record source/dataset/model hashes, backend versions,
download time, fit/selection time, inference time and total process time.
Provisioning/collection overhead belongs in the outer runtime receipts.
Do not substitute a long unattended process for active research progress.

The checkpoint ablation is a PyTorch recomputation of the same mathematical
model. The Rust source uses endpoint-aware FMA interpolation and sequential
accumulation, while the tensor implementation has different rounding order.
It must not be described as bitwise Rust parity. The independent leaky lift
within this run is checked against the event formula in the same backend.

Required success artifacts: `RESULT.json`, `selected_models.npz`,
`test_predictions.npz`. On failure keep `FAILURE.json` and all observed runtime
receipts. No attempt may be removed from the final accounting or silently
replaced. No training result is deployed or substituted for a production model.
