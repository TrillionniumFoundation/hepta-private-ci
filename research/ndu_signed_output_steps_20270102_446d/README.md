# Signed finite output steps for the fixed OOF portfolio

## Common direction across the four fixed sources

The later scalar audit found eight positive and eight negative source-level cases among the four separate reverse directions. `common_output02/` retains those cases and constructs one signed mixture with a positive bound for every mixture of the same four empirical source laws.

One actual mixed-output execution used step 1 after exact cross-ray second moments replaced a loose Cauchy bound. Its all-source-mixture F gain lower bound, including both endpoint rounding errors, is `4.1363831820687803e-10`. The unchanged half-mass image law may range over the original quality box. The exact step, all raw receipts, failed-source labels, source provenance and independent review are retained.

[Read the actual report](common_output02/M02_Common_Output_Four_Source_Actual_20270102_446d_ZH.md), [the uniform-mixture proof](common_output02/UNIFORM_MIXTURE_THEOREM_FINAL_ZH.md), and [the modality-mass/cost extension](common_output02/MODALITY_MASS_AND_COST_ZH.md). The fee allowance remains unmeasured, and a deployable fixed-network mapping and unseen-source acceptance remain open. The following single-ray results are the earlier retained stage.

Four saved positive OOF directions are strictly negative. Allowing signed output weights with l1 norm at most one gives four reverse directions with positive finite steps on the same empirical objective. This directory records the proof, one exact aggregate arithmetic execution and its independent static review.

In existing ridge order `[1e-6, 1e-3, 1, 1000]`, the coefficients applied to stored post-tanh outputs are `[-2^-10, -2^-10, -2^-10, -2^-1]`. Ideal F gain lower bounds are approximately `[1.3615557252833953e-9, 9.8713486230985866e-10, 2.2796908564000497e-10, 2.787539880146019e-10]`. Exact fractions are retained in `SIGNED_STEP_RESULT.json`.

The Chinese theorem proves signed-family concavity, a curvature lower bound, finite steps, speech MSE improvement, the outer NDU bound and a sufficient added-cost gate. Its error allowance is the total comparison error across both baseline and candidate endpoints.

## Transfer to an actual deployed head

The verified reference baseline is zero speech output / a zero decoder head. The bound does not compare the common direction against an arbitrary currently deployed checkpoint or the earlier full-fit head.

[The deployment error transfer theorem](deployment_transfer03/M02_Deployment_Error_Transfer_20270102_446d_ZH.md) gives the conditional bound `B - K * (D_old + D_new + C)`, with `K = 1 + 4 beta`. Both endpoint quality differences, the reference and deployment loss-evaluation errors, corresponding unchanged modalities, and real added costs must be bounded on the same samples and masks. Strict thresholds use the saved exact fractions, not rounded display values. No new model, head solve, training or scientific execution accompanies this theorem.

## Inputs and execution

Inputs come from commit `3f5d53f69a584709cfc268a554e249d1ee4c7c1c`, below `research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/oof_output_portfolio_20270102/`:

| Driver input | Original path below that directory | Git blob |
|---|---|---|
| OOF_RESULT.json | actual_v1/RESULT.json | 51c09146cc443220b1a71d0e3d5557a84db30c27 |
| OOF_INDEPENDENT_READBACK_V3.json | independent_readback/v3/INDEPENDENT_READBACK.json | 727d46ebfd2a5fb88d5fb20bbcc71af164611d9b |

For an independent reproduction, put the driver and these two exact inputs in a fresh empty directory and run `python3 -B evaluate_signed_steps.py`. The driver verifies byte counts and SHA256 hashes; exclusive start/result files refuse accidental reuse of a completed directory. Committed results preserve the original execution.

That execution completed four aggregate ray evaluations in 0.005706750991521403 seconds. It performed no new coordinate dots, row aggregate reductions, model calls, tanh, fits, inverse roots, image atom reads, validation/test reads, prediction-array writes or weight writes. The original owner's 81-check OOF readback was read, not rerun.

## Scope

The OOF data were already used for development. The result applies to their saved binary64 words interpreted as real outputs and uniformly to each original admissible fixed image law. Image outputs are unchanged. Output scaling does not equal scaling a pre-tanh head.

The small margins must pay for actual rounding and added costs. Production floating-point reductions, a tensor deployment mapping, actual cost conversion and new-source adoption remain unqualified. The prior fullfit validation failure is unchanged. All six macro blockers remain open.

## A shared parameter direction for one tanh head

[The independently reviewed parameter-space proof](parameter_direction04/M02_Single_Head_Common_Parameter_Direction_20270102_446d_ZH.md) works with fixed features, the zero-head baseline and a single shared affine-tanh decoder. It reduces the sufficient source-mixture condition to 16 corner linear functionals, gives a minimum-norm convex-hull construction, and proves an explicit all-step curvature bound and a positive finite step when the verified directional margin is positive.

Its deployment corollary requires uniform bounds on both endpoint errors and real nonnegative costs over the same source/image-law family. It is a conditional proof with no new feature reads, fit, solve or model execution. It neither changes the frozen one-candidate OOF distillation experiment nor supplies actual projection, quantization, fresh-source or production qualification.

## One shared F32 head: recorded negative result

The one pre-registered masked-gelsd construction is now complete. Its 45 valid-mask groups produced one serialized F32 head. Re-read F32 parameters were evaluated using the frozen scalar F64 path on the original 64 development rows. There was one worker invocation, no retry, and no fresh evaluation data. The outer duration was 6.222759218988358 seconds; worker duration was 5.632956299989019 seconds.

Both pre-registered uniform gain checks failed: A = -1.3927949456519045e-9 and B = -1.203320387911224e-10. Three source-specific B lower bounds are positive; lucas is negative and its exact MSE increases. Program completion does not authorize adoption. The complete originals, including the F32 head and all output words, remain in Library with SHA256 82c49597d726c9c5aaf447c0bc976ecf3586df492686d70b3d9362fda2a07e4c.

- [Frozen source and actual negative result](single_head05/ACTUAL_NEGATIVE_RESULT_ZH.md)
- [Original-result summary and complete artifact references](single_head05/ACTUAL_RESULT_SUMMARY.json)
- [Reviewed strict actual-loss upper bound for the fixed lucas law](single_head05/lucas_actual_loss_bound_ZH.md)
- [Independent fresh-sample statistical acceptance theorem](fresh_sample06/THEOREM_ZH.md)
- [Gram reduction and approximate common-direction construction](gram_direction07/THEOREM_ZH.md)

The lucas result is stronger than a nonpositive lower bound: a separately reviewed concavity argument gives an exact strictly negative actual-gain upper bound, approximately -5.6045261037507323e-11, for the fixed pure-lucas development law and every allowed unchanged image law. Exact fractions and the distinction between exact bounds and decimal displays are retained.

The fresh-sample theorem and Gram construction are conditional derivations. They contain no new samples, Gram solve, model run, or production qualification. A future construction must retain the failed candidate and independently verify its actual endpoint outputs. Existing validation/test metadata explicitly reports prior exposure. All six macro blockers remain open.

## One Gram–FW shared F32 head: actual positive result

A separate frozen common-direction construction has now been executed once. It uses the same 64 development rows and one saved/read-back F32 head. All four sources have positive actual F lower bounds. At speech mass 1/2, the uniform lower bound after both endpoint quality errors is approximately **5.0427169288629585e-6**. The original scalar pipeline's mean reconstruction MSE decreases by approximately **0.7530794254791124%**.

- [Actual result and complete all-speech-mass proof](common_head_fw08/ACTUAL_POSITIVE_AND_ALL_MASS_PROOF_ZH.md)
- [Saved exact aggregates and independent algebra](common_head_fw08/SAVED_ACTUAL_ALL_MASS_ALGEBRA.json)
- [Frozen worker](common_head_fw08/run_common_direction_fw_once.py), [launcher](common_head_fw08/launch_common_direction_fw_once.py), [freeze](common_head_fw08/FW_FREEZE.json), and [one execution request](common_head_fw08/EXECUTION_REQUEST_R1.json)
- [Actual result summary and complete-original custody](common_head_fw08/ACTUAL_RESULT_SUMMARY.json)
- [Original outer execution result](common_head_fw08/OUTER_RESULT.json)
- [Independent worker source review](common_head_fw08/STATIC_SOURCE_REVIEW_ZH.md)
- [Variance-adaptive one-sided fresh-sample theorem](variance_adaptive09/THEOREM_ZH.md) and [required inputs](variance_adaptive09/ACCEPTANCE_QUANTITIES.json)
- [Independent statistical and all-mass review](variance_adaptive09/INDEPENDENT_REVIEW_ZH.md)

The same saved actual outputs give a further exact lower bound of **m * B_s**, with B_s approximately **5.881726360236286e-6**, simultaneously for every speech mass m in [0,1], every mixture of the same four empirical source laws, and every allowed unchanged image law. At m=0 the gain is zero. The displayed decimals are not acceptance thresholds; exact fractions are retained.

The 4096 Frank–Wolfe iterations construct one candidate. Gram/assembly/evaluation error bounds remain unknown, so this does not certify exact convex-hull optimality or the whole tanh parameter path. The actual positive gate is the endpoint output-space bound, not the construction diagnostics. There was one worker invocation and no automatic retry: worker 5.716920924009173 seconds, outer 6.056531982991146 seconds.

The prior gelsd candidate and its strict lucas loss remain unchanged. The fresh-sample theorem includes the reviewed zero-width deterministic branch, five one-sided events per source, joint Hoeffding/Bernstein budget allocation, and explicit finite-precision moment control. It contains no new samples or accepted population gain. Complete Torch forward replay, genuinely new data, uniform deployment error, actual cost conversion, and production qualification remain open. All six macro blockers remain open.

## Nonzero checkpoint comparison and fixed three-endpoint protocol

The saved original `speech.pt` head has different parameter identities from the zero head. The existing 0.7530794% scalar MSE improvement therefore remains a zero-head comparison. `nonzero_baseline10/` proves the output endpoint bound for an arbitrary bounded reference and fixes the first complete-model comparison to original / zero / unchanged FW: 54 batches and 432 forward rows across the original 64 and fixed external 80. No model forward, fit or new numerical acceptance has occurred for these proofs.

The companion fixed-feature parameter theorem gives the rational curvature constant `kappa = 5/4 + (4669/729)*beta`, corner-gradient construction, trace upper bound and explicit storage/runtime error budgets. The convex-hull equivalence is limited to strict positivity for all enumerated corners; it is not a necessary condition for the smaller realizable mixture family. All numerical parameter bounds remain null. Both proofs have independent static reviews; the precise final quantifier correction and prior reviewed hash are recorded.

The variance theorem's zero-width correction and all-mass proof revision have a separate closure review in `variance_adaptive09/REVISION_CLOSURE_AND_HEAD_ENVELOPE_ZH.md`. All earlier positive, negative, unknown and source-only states remain preserved.
