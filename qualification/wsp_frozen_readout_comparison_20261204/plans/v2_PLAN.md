# Frozen readout CE convergence continuation, 2026-12-04, v2

## Concrete remaining question

The completed, independently audited v1 evaluated all 69 distinct frozen public
MHEALTH representations with three ridge, three LDA and three CE candidates.
Ninety-three of 207 CE candidates, including 40 of 69 validation-selected CE heads,
reached the fixed 200-iteration limit. This experiment isolates that optimization
precision risk without changing features, labels, objective, lambda menu, or test
panel. All v1 artifacts and results remain immutable. The task and test have been
historically exposed: this is an explicitly exploratory continuation, not fresh
blind evidence. No encoder, private trading input, or cloud runtime is used.

## Uniform continuation of all 207 CE candidates

Every v1 CE candidate, including candidates previously marked solver-success,
starts from its saved v1 raw W and b. The raw objective remains

    mean cross-entropy(XW+b,y) + lambda*||W||_F^2/2,

with unpenalized bias and exactly the same three lambda values per representation
as v1. The fit-only coordinates remain s=sqrt(var_fit(X)+lambda), Z=(X-mean)/s,
V=s*W, c=b+mean@W, with penalty lambda*||V/s||^2/2. Float64 W/b to V/c round-trip
error is recorded and must satisfy normalized 1e-12. Initial and terminal raw vs
coordinate objective, logits and chain-rule gradient equivalence must pass the
same 1e-8 gate. No feature standardization or lambda unit is changed.

SciPy L-BFGS-B is restarted at these parameters: v1 did not preserve its internal
curvature history, so this is parameter continuation with a new L-BFGS history,
not an exact continuation of its hidden optimizer state. Every candidate receives
the same stricter gtol=1e-8 and ftol=1e-15, maxcor=10 and maxls=20. Its additional
maxiter is 2000 minus its actual v1 accepted iterations. Additional maxfun is 5000
minus its v1 function evaluations; SciPy's own stopping semantics apply and all
actual counts are reported. The process has a hard internal 600 s wall budget and
660 s supervisor budget, one CPU thread, CPUQuota=100%, nice=19, MemoryMax=2 GiB.
Do not expand budgets, restart failed candidates, or omit an arm based on outcome.

Each accepted iteration records total iteration index, additional index, objective,
coordinate-gradient infinity norm, reconstructed raw-gradient infinity norm,
objective-evaluation count and elapsed time. Initial and terminal points receive
direct raw-coordinate checks. A callback reuses a matching last evaluated gradient
or explicitly counts an extra diagnostic evaluation. These trajectory records are
observations, not formal outward-rounded certificates of the optimizer's history.

## Uniform failure handling and fixed primary comparison

If a continued solver returns a finite qualified point with status success or a
documented iteration/evaluation limit, and its objective is no worse than its v1
objective by more than 1e-12*max(1,abs(v1 objective)), use that point. Otherwise
retain the original qualified v1 parameters for that lambda and record the solver
failure/fallback explicitly. This fixed training-objective rule never uses
validation or test to select an intermediate optimizer checkpoint.

The **primary** selection fixes each representation's lambda to its already-sealed
v1 CE selection. It changes only solve precision. The **secondary** selection uses
the original validation rule among the same three now-continued candidates:
correct count, macro-F1, smaller raw W norm, then menu index. It is explicitly
reported as a new validation selection rather than attributed to solve precision
alone. Both selections for every representation are sealed together before a
separate evaluation process opens the test arrays. Only the union of selected
heads is evaluated; identical primary/secondary choices alias one evaluation.
Transformer projected32 aliases its native representation as before.

All 207 candidate arrays and iteration traces, all training and validation
metrics, original-to-continued objective changes, stop reasons, gradients, actual
iteration/evaluation counts and fit/selection/serialization time are saved.
The test process verifies plan/source/input hashes and the complete selection seal,
then creates an exclusive test-open marker. It cannot alter parameters or choices.
It compares primary continued heads with the corresponding v1 CE heads and uses
v1 ridge/LDA results as unchanged baselines. It does not rerun the encoder or the
closed-form fits. Retain the complete arm/seed/mode panel; do not report only wins.

## Limits of the inference

The CE objective is convex in W,b, and its W penalty is strictly positive. The
bias retains a constant-logit gauge and there is no claimed global uniform strong
convexity in raw W,b. Small numerical gradients or a SciPy success flag alone are
not a rigorous global optimum-gap proof. Report the actual numerical stopping and
objective evidence, including any remaining limits or failures. Objective
convergence need not improve heldout accuracy, and even a fully solved CE
objective differs from ridge MSE or LDA's generative model. Three fixed candidates
do not establish equal optimal HPO. No production, NDU or trading-utility claim
follows from this public frozen-feature classification experiment.

The adjacent PLAN.json freezes v1 source/result/seal/input identities and all new
executed sources before fitting. v1's independent arithmetic audit verified all
621 train and validation metric pairs, all 207 selected test heads, 207 ridge
normal equations, 207 LDA systems and 207 CE objectives/gradients; no class
mismatch occurred. Its result SHA is
bfbaed85a77f21a26790cf20ce059e55ac27ce53cf9c04a129865b7eeb1e0fc5.
