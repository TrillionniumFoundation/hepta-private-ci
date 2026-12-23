# Continuation source review — 2026-12-23

Reviewed actual source in `hepta-private-ci/research/ndu_continuation_20261223`:

- `fit_policy.py`: `4264e427c52d9389064bc7da9880a747efe92898510737c3a06bfae8c9d8d607`
- `runner.py`: `c73e49bb3024a76b151d0e040b00a30af5af4a30dcdcae4fd17cfa7da9252e91`
- `numpy_model.py`: `6b3fba06e38bb2e46e8e074e7781309784d55028e0e6bc7ad1298d2534218d22`

Also read the protocol, method description and existing behavioral tests. No repository files were edited by this review.

## Outcome

No blocking mathematical, channel-indexing, target-leakage or cost-accounting bug was found in the reviewed runner path. One small seal-enforcement issue is identified below; it does not change the current unmodified `run()` result but should be tightened before presenting the seal as an enforced artifact boundary.

### R1 — scoring verifies the sealed file but uses a different in-memory object

`runner.score_after_seal(bundle, out, choices)` verifies that `policies.json` matches the seal, then obtains policies from its `choices` argument. It never verifies that this argument is the same policy content as the sealed file.

In the current `run()` call chain, `choices` is returned directly from `train_and_select` and is not modified, so this is not evidence that this run changes policy after selection. Nevertheless, the function does not enforce the identity condition its seal check is intended to establish. A changed caller argument would still pass the file check and be scored.

Minimal correction: immediately after verifying the file digest, load `choices = json.loads((out / "policies.json").read_text())` and use that loaded artifact. Prediction and rollout already convert weight/bias lists through `np.asarray`, so this does not require retraining or changing the model. Alternatively compare a canonical serialization of the passed object to the sealed contents. Reading the sealed file is simpler.

## Verified source behavior

### Root continuation targets are correct

For a root token i, `root_targets` integrates over the actual T-refiner token j. After T it starts from `q0[j]` and adds the I incremental gain only where the already fitted, target-blind `after_t` head chooses I. After I it starts from `q_i[i]` and adds the expected T incremental gain only where `after_i` chooses T.

The child action decisions receive only features. The clean target and correct label appear only in regression responses and scoring. There is no `max` over target-informed child payoffs in root-target construction.

The root's own `2*width` MAC cost is common to all its choices and correctly omitted from action advantages; it is charged once in every actual/evaluated path. The reached child's `width` MAC cost is deducted once in each root continuation target, including when that child stops. Remaining-refiner costs are included only when the child selects them.

### Channel indices are correct

- First token axis i is the draft token; second axis j is the resampled T token.
- After T, the remaining I refiner reads h, token j and the unchanged image. Thus `image_ti[n,i,j] = image_i[n,j]` is valid in this particular frozen model.
- `q_ti = q_i[:,None,:]` consequently uses correctness of j and the image refined with j.
- After I, the image depends on i while the final text token is j; `q_it = correct[:,None,:] * (1-mse_i[:,:,None])` is correct.
- The added width-100 distribution after T is `p_t[n,i,:]`, which is the current text distribution available on that actual history. It is not a target or a future distribution.
- The width-90 ablation is not inherently non-Markov in this small two-refiner model. The source correctly describes width 100 as a feature ablation rather than claiming this.

### Probability-weighted regression and data split are correct

The child designs weight T histories by `p0[i]*p_t[i,j]` and I histories by `p0[i]`; the root design uses `p0[i]`. The split selects disjoint 539-image groups from the 1078 training IDs. Associated token nodes remain grouped with their image. Child heads are not refit after root fitting.

Validation selects ridge/margin candidates; the original utility cost coefficient remains `5e-6`. Test files are first read in the scoring function after all three seeds have selections and the selection seal has been written. The protocol explicitly acknowledges that these are previously used development images, not a new independent corpus.

### Route costs, stopping and budget are correct for the fixed experiment

At width 100, dynamic route costs are STOP 5992, T 9292, I 11020, TI/IT 14220. Static routes retain 5792/8992/10720/13920/13920. Width 90 uses 180 MAC at root and 90 at its reached child. No dynamic route exceeds the fixed 18000 budget.

`rollout` pays the controller before deciding, reserves the child's cost before a first refinement, executes only selected refiners and forces termination after both refiners. Root ties and threshold equality select STOP; a positive T/I tie selects T. The finite-law selector has matching tie behavior.

This is a fixed-budget, fixed-menu implementation. The reasoning above does not claim a generic arbitrary-budget mask: all registered routes fit this experiment's budget.

### Evaluation and selection are correctly separated

`build_tree` and `rollout` do not receive clean targets or labels. Target-dependent `quality` and `metrics` are separate. `decomposition` correctly labels its reference as the validation-selected static route, and allows the mixture-loss term to be negative on test. This avoids claiming it is necessarily the test-optimal static route.

Fallback is selected offline on validation; it does not run a per-input gate and then pretend that the gate was free. Actual sampled modes use independently declared random streams; the protocol does not falsely claim common-random-number pairing. The primary metric integrates finite laws rather than relying on one noisy path per image.

The image bootstrap first averages the three seed differences for each image, then resamples the 360 image rows together. It does not treat all 1080 seed/image values as independent. The result field `independent_image_count=360` is better named `image_count` or `distinct_image_count`: the code establishes a population count, not writer independence or statistical exchangeability. The existing `new_independent_corpus=False` remains appropriate.

## Independent executable check

A separate nested-loop implementation used arbitrary normalized transitions and nonseparable random rewards to check both child choices, both root targets and all five terminal route laws. It did not call `root_targets` to construct the reference values.

- Root-target maximum absolute discrepancy: `2.220446049250313e-16`.
- All five route masses match the independent nested enumeration.
- All five registered dynamic route costs match.

Receipt: `/workspace/scratch/54bd417a9a09/continuation_review_checks.json`.

The checked finite laws use the requested `2e-6` float32 normalization tolerance. Single-path sampling additionally renormalizes probabilities in float64; small roundoff differences between these representations remain numerical tolerance considerations, not a change to the declared semantic objective.

## Reporting gaps, not computation blockers

The method text asks to record weighted predictive residuals, target ranges, effective weights and conditioning. Current policy artifacts retain the normal-equation residual and ridge, but not all these statistical diagnostics. A normal-equation residual measures linear-solve accuracy, not continuation-prediction quality. Either add the inexpensive diagnostics or avoid describing them as already recorded.

The audit did not use new test outcomes for selection, run a new training experiment, or change any declared feature/fee/hyperparameter grid.
