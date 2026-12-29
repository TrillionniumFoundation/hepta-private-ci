## Purpose

Implement encoder-to-initial-state generation with a shared recursive NDU objective and bounded output-portfolio control. Correct gradients and a solved local allocator are necessary, but generator quality, physical cost and the conditional law also determine whether the resulting multimodal outputs improve.

This draft includes the executed shared-encoder and full-coordinate Torch/HIA results, all 40 strict saved-endpoint enclosures, complete final100 video recovery, and conditional-moment/continuous-risk portfolio proofs. Negative comparisons remain part of the evidence.

## Executed results

| Component | Actual evidence | Scope and finding |
| --- | --- | --- |
| Strict saved endpoint enclosure | 40 endpoints, 200 saved roots, 1120 partials, 120 fixed comparisons; no new model/control solve | All 16 trained-arm versus initial train/eval mean gains are strictly positive after the old optimization gap. Omitted-denominator still exceeds joint in all four seed/split comparisons. 77/1160 old floating observations lie in strict real intervals; all outside observations remain. |
| Report metadata isolation | Original method: two failures; deep-copy successor: two passes | AST-extracted actual report method; zero Torch import/model/native calls. Historical numeric qualification is not automatically transferred. |
| Shared 80-parameter encoder | Two seeds × four arms × four updates; 32 updates, 68 forwards, 32 backwards, 136 control solves; 143 checks | All eight saved train/evaluation gains are positive. The deliberately wrong pullback arm also exceeds the joint arm in both seeds. Four fixed public contexts; historical evaluation, not new heldout quality. |
| Saved-gradient analysis | 32 saved clipped updates; no new model or optimization | Only the two initial comparisons share the same parameters. Wrong-arm initial steps are longer and less aligned; this is not a causal explanation for later trajectories. |
| Full20 Torch/HIA bridge | Four graphs; 20 forwards, 20 backwards, 156 guards, 390 native scalar-leaf calls; 486 integration gates | Floating-tolerance comparisons pass. Strict P160 containment is 48 true / 84 false and is retained separately. The shared experiment uses law denominator 20; full20 uses denominator 16. |
| Independent full20 audit | 1181 saved-evidence checks; complete 51 original files | No model/native rerun. Host root orchestration, transcendental functions and Torch remain in the implementation. |
| Video COPY residual | 100 updates per arm; 254 forwards, 204 backwards, 28 separate rollouts | Functional/capture gates pass; both learned-quality gates fail. COPY validation MSE 0.0003829452809911789; final HCSN 0.0005939383753381954; final MLP 0.0005136159452894396. Both select step zero. |
| Fixed-point dual completion | 1538 checks at the saved controls, no solve/model/training | Completing the empty-row multiplier tightens the M1 distance/error bound; it does not improve the control or policy. |
| Strict fitting boundaries | Original direct regression PASS records and identical Bellman/local dependency closure | Reuses the original cancellation and sample-limit regressions. The original combined run had 454 passed / 1 skipped; those totals are not transferred to subsequently changed NDU/neuron or the whole workspace. |

The historical natural C7FA and public-cohort policies still lose to the train-mean STOP baseline. The saved decoder cache retains bitwise outputs and its original gradient tolerance. Speech reconstruction remains worse than silence/mean-waveform, and the cross-book memory comparison retains its failed hybrid-versus-fast gate. Earlier failures and the previous PR body are [preserved verbatim](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/data_audit/ndu_pr8832_r345/PREVIOUS_BODY.original.json).

## Mathematical and interface changes

- Derive the complete state/alpha envelope and numerical encoder-pullback error, including a sufficient actual-step ascent inequality and the additional terms needed for moving feasible sets.
- Prove the shared four-context curvature bound `mu = 97/1225125`. The observed learning rate is not accepted from that bound alone; actual numerical and segment errors are separate.
- Derive the variance-scaled diffusion limit with full cross-modal covariance, a nonlinear recursive-risk HJB and the STOP obstacle. Local consistency does not establish global DPP or convergence.
- Prove fixed-policy BSDE well-posedness under the stated filtration/integrability assumptions, and the attained robust risk representation under separately proved changed-measure bounds.
- Expand a frozen physical jet with affine drift/diffusion and quadratic cost into a quadratic-plus-norm control problem. PSD R gives an exact SOCP; beta zero gives a convex QP.
- Retain all complementarity slack in KKT gap/distance bounds. Connect uniform jet and solver errors to local action regret and, under additional global verification assumptions, finite-horizon and stopping error bounds.
- Define the separate `FrozenPortfolioJetV1` HIA interface. Existing scalar-leaf qualification does not qualify new matrix assembly, square-root bounds, factorization or an optimizer.

- For already-generated outputs under fixed public information, derive an exact conditional reduction using the complete Gram matrix and full covariance of `(L0,2B)`. The inner problem is concave for any nonnegative beta, with an exact SOCP/QP representation, true-feasible support gap and conditional moment-error/W2 transfer bounds.
- Keep pre-generation activation, post-generation mixture and during-generation feedback separate. Finite two-stage control still requires whole-domain outer monotonicity, actual joint time/cost laws and realizable public selectors. No empirical moment calibration is inferred from the proof.

The canonical [NDU specification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/docs/learning/NDU_FBSDE_SPEC.md) and its exact Git blob in `docs/learning/ALGORITHM_SPECS.json` are synchronized. Documentation updates do not advance production claims.

## Evidence

- [All 40 endpoint intervals and strict signed gains](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/experiments/multimodal_output_portfolio/shared_encoder_endpoint_enclosure_v1/ACTUAL_README_ZH.md)
- [Conditional-moment theory and implementation contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/docs/research/ndu_generated_conditional_moments_r346/README_ZH.md)
- [Complete video peer, four prediction arrays and all adverse windows](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/experiments/multimodal_output_portfolio/video_final100_mix_v1/PEER_REVIEW_ZH.md)
- [Completed fixed 647-path review, with original transcription correction retained](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/data_audit/ndu_a809_complete_content_review_r346/REVIEW_ZH.md)
- [Normal format execution and complete original logs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/data_audit/ndu_normal_fmt_r346/README_ZH.md)

- [Completed final100 train-only mixture and adverse validation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/experiments/multimodal_output_portfolio/video_final100_mix_v1/ACTUAL_README_ZH.md)
- [Activation-portfolio proof and complete-cost bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/docs/research/ndu_activation_portfolio_r346/README_ZH.md)

- [Shared encoder originals and negative comparisons](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/experiments/multimodal_output_portfolio/shared_encoder_joint_v1/README_ZH.md)
- [Saved-gradient analysis](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/experiments/multimodal_output_portfolio/shared_encoder_saved_gradient_v1/ANALYSIS_ZH.md)
- [Full20 original execution and independent audit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/experiments/multimodal_output_portfolio/hia_torch_full20_v1/ACTUAL_README_ZH.md)
- [Video original execution](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/experiments/multimodal_output_portfolio/video_copy_residual_v1/ACTUAL_README_ZH.md)
- [Encoder training-error proof](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/docs/research/ndu_encoder_training_error_r345/README_ZH.md)
- [Diffusion and STOP proof](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/docs/research/ndu_diffusion_hjb_stop_r345/README_ZH.md)
- [Risk dual / BSDE proof](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/docs/research/ndu_risk_dual_bsde_r345/README_ZH.md)
- [Frozen-jet portfolio control and HIA contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/docs/research/ndu_hjb_portfolio_control_r345/README_ZH.md)
- [Direct strict regressions and dependency identity](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/data_audit/ndu_learned_strict_reuse_r345/REVIEW_ZH.md)
- [Original actuals and dependency audit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/ndu-shape52-qualified-f607-282018-v1/data_audit/ndu_a809_semantic_recovery_r345)

The complete R345 research/actuals export is also retained in the user's private Library. It contains the original weights, source, full logs and five complete archives; it is not a replacement for the repository evidence above.

## Completed R346 work and active blockers

The 40-endpoint interval run and all 108 original-file recovery are complete. The final100 video archive is also complete: 41 originals, four full F32 predictions, 171 transport pages, 1031 recovery checks and 550 saved-data checks. Both train-fitted coefficients still lose to COPY on all 68 observed validation windows; old learned-path gates remain false.

The fixed 9198-to-a809 647-path review is complete. Subsequent main `28cb55193e2fb9373c293635dd464d9910f3790b` adds a separate 1755-path / 1363-unique-blob delta; the web comparison's 300 files were not treated as the full inventory. New real-forward, joint/durable state, completion, video v2, finite/stochastic DAG and cell work are being reviewed against that exact snapshot.

1. Complete the frozen same-initial, same-nominal-radius direction experiment; report actual floating parameter-step lengths and all radii. This addresses the observed wrong-pullback advantage without tuning against evaluation outcomes.
2. Bind real task quality, conditional moments/laws, physical time, complete cost, public conditioning and generation dynamics. The conditional theory's error bounds require actual uniform error evidence.
3. Implement and qualify the frozen-jet evaluator/optimizer with full diffusion/cross covariance and the same work account. New finite/stochastic Rust DAG APIs do not provide this continuous matrix-control interface.
4. Complete the separately inventoried new-main semantic review and reconcile any new production-caller evidence. Full repository semantic completion remains unclaimed.
5. Establish global reachable-state, dynamic monotonicity and clock/STOP assumptions before claiming optimal feedback or multimodal quality.
6. Observe the applicable current-head CI. The original normal formatting command passed once at `5c4cac79`, with 244 paths and no files owned by that formatter; this is not a research-Python or whole-workspace CI pass.

## Resources and GitHub status

Colab/Kaggle were checked first. Kaggle returned HTTP_ERROR; the observed Colab runtimes require explicit task-ownership binding. No runtime belonging to another task was adopted or released. The recorded scientific runs use the qualified ROG CPU fallback.

At observed head `a412af4aa1bde6f4198c403f60d20d0f9a0741c1`, pull-request workflow, push workflow and combined-status queries each returned empty lists. These observations do not establish green CI. The prior queued run and previous PR bodies remain in the evidence history. This PR remains open and draft.
