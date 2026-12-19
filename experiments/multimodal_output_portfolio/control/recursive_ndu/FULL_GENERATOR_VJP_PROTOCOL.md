# Fixed-policy full generator parameter VJP: prospective audit

Protocol ID: full-generator-fixed-policy-v1. This work extends the published H2 last-affine audit to all registered generator and residual parameters. It is a derivative audit on already opened requests. It performs no optimization, policy reselection, heldout gate, or new quality-improvement experiment. Old sources, policies, data and evidence are immutable.

## Objective and scope

For each of the same 32 requests, use the saved fixed-T H2 policy, known 60-state hidden posterior, independent fair generation coins, noise sigma .20, initial/action fees, and budget 25184. Report seed 11 hepta/ordinary crossed with latest/initial_only and the three eta profiles (0,0,0), (4,4,4), (2,4,8): all 12 cells.

STOP freezes the output until T=2. Its terminal value is CE at eta_2 over the fixed hidden posterior. A selected non-STOP action aggregates its two generation-coin children by CE at eta_depth and subtracts its fixed fee. The primary scalar is the arithmetic mean of 32 per-request conditional recursive values. It is not CE across the request batch.

For this audit, each saved policy is a fixed map from request index and history-node index to the saved action. Perturbed parameters do not change that map. This is a derivative of the fixed-policy objective, not a derivative through a moving state-feedback classifier, argmax reoptimization, or the optimal-value envelope. Ties require no derivative of argmax here. A learned state-feedback controller would additionally need its state-to-action derivative or appropriate score terms.

Posterior, noise vectors, fair coin probabilities, input data and fee schedule are held fixed. Their parameter derivatives are excluded by the contract. Hepta first-passage probabilities and the interval-end mean reset are deterministic differentiable core computations, not sampled spike transitions in this experiment. Differentiating them is different from differentiating an external probability law.

## Full registered parameter coverage

| Group | Parameters |
|---|---:|
| Four input encoders | 2544 |
| Fusion | 588 |
| Hepta/ordinary core including LayerNorm and seven softplus vectors | 1308 |
| Original base.refine, structurally uncalled by residual wrapper | 624 |
| First head affine layers | 1248 |
| Last head affine layers | 5200 |
| Four residual drive layers | 4656 |
| Four residual delta layers | 624 |
| Total | 16792 |

All 67 named parameter tensors are retained in registration order, with shapes, offsets and groups saved. The uncalled base.refine 624 parameters must have exact zero derivatives; they are not removed before claiming coverage. Other zero or autograd-unused tensors caused by the fixed policies are reported rather than suppressed.

The original residual constructor freezes the base parameters, and its initial method calls base.initial under no_grad. Merely turning requires_grad back on would leave an incorrect initial gradient chain. A NEW audit-only differentiable initial wrapper calls the unchanged base.initial without no_grad and retains the original latent/core/anchor clones. All registered parameters are marked differentiable. Neither old scientific source nor its old training behavior is edited. Releasing this isolation is new training semantics; it does not retroactively imply that the original training differentiated through it.

## Primal and chain verification

First replay the ORIGINAL frozen Torch forward in float64 at all 73 nodes and compare every latent and hidden-state terminal utility with the existing independent NumPy H2 evidence (absolute tolerance 2e-12). Original inputs and generation-noise coordinates retain their original float32 rounding before promotion. Targets, posterior and derivative arithmetic are float64.

The differentiable replay executes only the union of request/history ancestors and terminals reached by the three saved policies. That pruning is exact for this fixed-policy contract. Compare all retained latent/core entries against original dense float64 replay and against original sparse float64 replay, tolerance 2e-12. Record actual discrepancies, including zero when achieved. This does not assert bitwise identity across different BLAS batch shapes.

Use Torch reverse AD through terminal quality and nested conditional CE. Retain the complete 16792-component mean gradient, each request's gradient norm, all direction projections, tensor-level mean/request norms, and counts of unused gradients. For each profile independently:
1. Compare root values with the independent NumPy fixed-policy recursion.
2. Contract the separately implemented recursive utility adjoint with real terminal quality and reverse AD; compare all mean parameter partials with the direct nested-CE AD gradient (2e-12 absolute).
3. Compare all 5200 last-head mean partials with the previously saved independent analytic H2 head VJP (2e-12 absolute).
4. Verify all structurally uncalled base.refine derivatives are exactly zero.

This produces 12x16792 = 201504 retained mean parameter partials. The directions below are checks of declared linear combinations, not an independent finite-difference check of every scalar partial or a global floating-point proof.

## Independent finite differences, fixed in advance

There are 69 unit directions. For each of the 67 tensor blocks, populate only that block with sin(j+1) in flattened local order and normalize it. Add two dense directions sin(j+1) and cos(j+1) over all 16792 coordinates, each normalized. Do not remove zero directions or select probes based on observed gradients.

For EVERY direction and EVERY cell, central differences use both step sizes 1e-5 and 1e-6. Perturbed forwards use the independently written NumPy/SciPy encoder, LayerNorm, Hepta/ordinary core, residual refinement and head/quality formulas. Perturbations are in the float64 interpretation of checkpoint parameters, not derivatives of machine rounding. The NumPy implementation does not read Torch AD gradients. The frozen actions, posterior and fees are identical for plus/minus.

Pass each request and mean comparison only if absolute error <= 2e-9 + 2e-6 max(abs(AD),abs(FD)). Both steps must pass separately. Preserve every check and any failures; never enlarge tolerances after looking at results. Complete coverage is 52992 per-request comparisons and 1656 mean comparisons. No Richardson extrapolation, direction replacement, parameter clipping or test-driven retry is used.

## Differentiability and numerical boundaries

LayerNorm has positive epsilon 1e-5, hence no zero-variance singularity. Tanh, sigmoid, quality and finite-eta logsumexp are smooth at finite inputs. Target argmax is a constant label construction.

The Hepta branch at d=barrier-v=0 and pre-clamp logCDF=0 are treated as potential genuine piecewise boundaries in the implemented forward. Save baseline counts and minimum distances, inspect all declared perturbations, and refuse a smooth-derivative interpretation if equality or a branch crossing is encountered. The seven softplus parameter vectors are checked against the implementation threshold 20, including perturbations. No tolerance is expanded to hide a boundary.

The stable first-passage implementation switches equivalent image-term formulas at rz=0. This is an algebraically equivalent formula switch, not by itself a true kink. Its crossings are counted separately. The erfcx argument clamp occurs inside that equivalent representation. Torch and NumPy baseline genuine branch classifications must agree. Extra boundary-observer computations are identified separately from generation compute.

These finite checks do not certify an open neighborhood of arbitrary radius, global numerical smoothness, infinite-horizon stability, or gradients for different policies. A sampled-spike model would require a different derivative estimator.

## Evidence, execution and accounting

All old inputs remain bound to their original SHA256 manifests. Bind original/base and residual checkpoints, conditional_data.npz, saved fixed-T policy artifacts, and the completed H2 head VJP manifest cebc8a4c25739ce2e4b33d09d1e730ecaf24dccb04db6a38196a13edabae9e97. New source and protocol are frozen in GitHub blobs before scientific execution. Compile checks and the synthetic preflight precede the real study.

Synthetic preflight seed 930299 uses 3 requests, all four mode/arm combinations, fixed STOP and two-action histories, nonzero declared synthetic residual deltas, and 13 predeclared module/dense directions at both steps. It checks primal equivalence, restored encoder connectivity, structural zero parameters and independent finite differences. This is a code/operator check, not a performance result.

Actual execution uses the existing isolated CPU venv on ROG; no installation or modification of runtime dependencies. There are 99 reverse AD passes per model: 32 requests x 3 profiles plus 3 manual-adjoint contractions. Linear forward and backward module hooks record executed contraction shapes; backward cost counts weight gradients and the input gradients actually present at those hooks. This is a dense-contraction ledger, not a count of all hardware instructions or proof of kernel implementation choices. Bias, normalization, special functions, CE, observer diagnostics, serialization and memory are separate nonzero work included in wall time.

Independent FD reuses each perturbed forward across all 3 profiles: 69x2 stepsx2 signsx4 models = 1104 NumPy forwards. Sparse request/history scheduling avoids all-node quality graphs. The resource estimate is below 1 GiB working memory and a few minutes on one CPU thread; this is a planning estimate, not a measured result. The process may reserve 1.5 GiB and has a finite 300-second execution bound; an execution-limit failure remains a failed/partial receipt.

Save all baseline parameters, node latent/core states, terminal utilities, policies, mean gradients, per-request direction projections, plus/minus root values, boundary summaries, per-tensor zero/unused information, ledgers, versions and timings. Files are byte/SHA256 bound in a manifest. Preserve partial analysis and fatal-error tracebacks; no completed subset is called all-12 success. The final statement must distinguish this full fixed-policy parameter derivative from successful training, globally optimal control, calibrated beliefs or a general multimodal model.
