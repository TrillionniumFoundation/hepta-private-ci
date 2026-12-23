# Global NDU control of a forward joint-output process

This research package connects the proposed Hepta Neuron multimodal generation
framework to a concrete remaining problem: learning observable continuation
values that improve generated content enough to pay for the controller.

## Reading order

| File | Purpose |
| --- | --- |
| [FRAMEWORK_ZH.md](FRAMEWORK_ZH.md) | Encoder initial conditions, neuron dynamics, recursive NDU, physical portfolio actions, conditional Merton solutions, training and inference |
| [NDU_POLICY_REGULARIZATION_ZH.md](NDU_POLICY_REGULARIZATION_ZH.md) | Finite-action risk recursion, pathwise log-policy costs, exact softmax/Rényi identity, and the distinct external-KL objective |
| [NDU_CRITIC_PROPAGATION_ZH.md](NDU_CRITIC_PROPAGATION_ZH.md) | Action-span critic errors, a quadratic softmax loss bound, finite-budget paths and the exact risk-distorted weighting |
| [NDU_GENERATOR_GRADIENT_ZH.md](NDU_GENERATOR_GRADIENT_ZH.md) | Risk-recursive credit to encoder states, generator dynamics and token probabilities; exact and nonoptimal actor derivatives, prior dependence and the risk-neutral limit |
| [AUDIT_ZH.md](AUDIT_ZH.md) | Full main-tree inventory and focused implementation/evidence audit, with exact main/research snapshots |
| [Latest main 8ff72549 delta](../ndu_natural_phase_20261223/MAIN_DELTA_AND_REMAINING_ZH.md) | Refreshed 18,380-path inventory, all 45 new changed paths, finite-horizon assumptions and concrete natural-model integration gaps |
| [Main 379cf946 delta](MAIN_379CF_DELTA_ZH.md) | Refreshed 18,338-path main inventory, all 20 changed paths, paired-law Rust review and a complete original synthetic-array recheck |
| [RESULTS_ZH.md](RESULTS_ZH.md) | Original and new negative/positive results, sample-versus-expectation distinction, HIA execution and remaining acceptance conditions |
| [METHOD.md](METHOD.md) | Frozen-generator continuation fitting, split discipline, single-path execution and cost accounting |
| [PUBLICATION.json](PUBLICATION.json) | Immutable source and evidence publication identities |
| [confirmation/README_ZH.md](confirmation/README_ZH.md) | Predeclared evaluation on the previously unused official Optdigits partition |
| [hia_gate/README.md](hia_gate/README.md) | Direct HIA build, scoped machine verification and native-controlled generation |
| [inference_benchmark/RESULTS_ZH.md](inference_benchmark/RESULTS_ZH.md) | Five-arm matched runtime experiment, complete archive and independent checks |
| [Initial-state bridge](../ndu_hcsn_bridge_20261223/DESIGN_ZH.md) | Encoder-to-phase-to-head gradients, fixed-step state bound and three-arm training protocol |
| [Nine-run training results](../ndu_hcsn_bridge_20261223/TRAINING_RESULTS_ZH.md) | Complete encoder/phase/head training: positive trainable-versus-fixed result, negative mean versus MLP, actual costs and independent checks |
| [Phase state representation](../ndu_hcsn_bridge_20261223/INVERTIBILITY_AND_REPRESENTATION_ZH.md) | A real-arithmetic discrete inverse bound and its implications for encoder information, parameter identifiability and training comparisons |
| [Batched phase forward](../ndu_hcsn_vectorized_20261223/RESULTS_ZH.md) | Complete-trace independent audit and 54 Colab pairs: batch-32/128 throughput gains and retained batch-1 slowdown |
| [Batched phase VJP](../ndu_hcsn_vectorized_20261223/VJP_RESULTS_ZH.md) | Separately retained second qualification, all 1,901 logical cases and 816 objectives independently audited; no backward speed claim |
| [Torch interface qualification](../ndu_hcsn_torch_20261223/CLOUD_QUALIFICATION_REPORT_ZH.md) | First actual Colab execution, all 493 cases and 23,321 fields independently read, full originals and owned resource release |
| [Complete natural reader](../ndu_natural_phase_20261223/audit_v1/README_ZH.md) | Eleven modules frozen before natural outcomes: original media/laws, state layouts, actual-output acceptance and retained proposal chains |
| [Natural-media preparation status](../ndu_natural_p16_20261223/evidence/P16_STATUS_SUMMARY.json) | Aggregate P16 completion and audit counts; original media and per-context provenance remain private pending specific publication authorization |

## Current natural-input and derivative progress

All 64 real encoder forwards on 16 natural contexts are complete, with independent F32/direction/concatenation checks and full originals on the owned host. See [E64 results](../ndu_natural_p16_20261223/e64_verification/README_ZH.md). Media and embeddings remain private. Existing typed text/image/audio/video heads and feedback advance provide the next three-arm initial-phase training target; all three formal executions and their complete independent comparison are now finished. The [full formal report](../ndu_natural_phase_20261223/FORMAL_THREE_ARM_RESULTS_ZH.md) retains all six fixed comparisons and the failed initial-law control.

The [batched VJP qualification](../ndu_hcsn_vectorized_20261223/VJP_RESULTS_ZH.md) now has a separately identified second Colab run and a first-attempt independent array PASS: 1,901 logical cases, 7,569 lossless objects, 204 directions and 816 independently checked objectives. The complete original archive and full audit JSON are published. The first local run's original was lost during execution-environment replacement; its [explicit loss witness](../ndu_hcsn_vectorized_20261223/evidence/first_run_lost/FIRST_RUN_TOOL_WITNESS.json) remains a distinct, incomplete record.

The [Torch qualification](../ndu_hcsn_torch_20261223/CLOUD_QUALIFICATION_REPORT_ZH.md) is now complete: one actual scientific execution, 96 numerical comparisons, 336 finite-difference directions, 1,344 independently recomputed objectives, 20 structural and 35 invalid-input records. The first frozen independent reader passed all 493 cases. Complete raw arrays, logs and receipts are public; actual environment admission is exported from the original qualified artifact. This is numerical/interface qualification, not a training-throughput result.

The [natural phase candidate](../ndu_natural_phase_20261223/SOURCE_AUDIT_AND_DESIGN_ZH.md) includes real codecs, all four proposal rounds and an [actual-output NDU acceptance bound](../ndu_natural_phase_20261223/ACCEPTANCE_SEMANTICS_ZH.md). All 295 current private-bank files have passed a fresh two-pass hash admission. The [private Colab transport](../ndu_natural_phase_20261223/transport_v2/README_ZH.md) now retains complete failures, unchanged source/bank/environment identities and all original streamed volumes. The [eleven-module independent reader](../ndu_natural_phase_20261223/audit_v1/README_ZH.md) is frozen before any natural pilot outcome. The [owner-bound single-pilot admission](../ndu_natural_phase_20261223/evidence/PILOT_OWNER_BOUND_ROOT_ADMISSION_V2.json) fixes the exact source/config/input bytes. One actual zero-update, train-only pilot is complete and COLLECTED. The first frozen independent reader passed the full original, all 827,147 parameter and gradient words, eight actual trees and 584 terminal atoms. Every text output is empty; reconstruction scores do not establish semantic generation. The [pilot report](../ndu_natural_phase_20261223/PILOT_RESULTS_ZH.md) retains this result. The [all-three request freeze](../ndu_natural_phase_20261223/evidence/three_arm_request_freeze_v2/REQUEST_FREEZE.json) was publicly committed before formal dispatch, with identical base and phase initializations and trainable-final minus fixed-final as the sole primary.

The [typed model-law interface](../ndu_natural_model_law_20261223/ENUMERATED_LAW_ZH.md) also passed its first conversion of all eight actual pilot trees. Complete private laws and all 41 output files were checked. The separately retained [driver revision](../ndu_natural_model_law_20261223/DRIVER_ZH.md) now preserves partial writes and requires a completed manifest plus a terminal record; its first six focused finalization checks passed. The actual pilot conversion remains bound to its original driver bytes.

The [observable posterior constructor](../ndu_natural_posterior_20261223/README_ZH.md) now implements complete public-history grouping, exact Bayesian masses, all five paired reward/successor kernels, and lossless projection to all 584 original source leaves. Its first fifteen synthetic checks passed; an independently identified nested terminal-type gap was then repaired and covered by six separate focused checks without relabeling the earlier run. Both original closures, complete synthetic originals and independent source reviews are retained. The [complete-original posterior driver](../ndu_natural_posterior_driver_20261223/README_ZH.md) has now converted all seven batches from each of the three formal original archives: 411 complete files, 168 source trees and 12,264 terminal projections passed the output gates. All 15 training graphs have subsequently received fixed-law portfolio optimization as reported below; production Rust consumption remains integration work.

The [quality-feasibility and training derivation](../ndu_natural_phase_20261223/QUALITY_FEASIBILITY_AND_TRAINING_ZH.md) separates task completion, semantic quality, actual-output CE and full costs. It proves the positive-STOP/incomplete-cache incompatibility, the inability of a frozen empty-text generator to recover content through scheduling alone, and the discrete-law plateau behind repeated rejected proposals. It specifies constrained public-policy occupancy and finite candidate training interfaces while leaving the current three-arm experiment unchanged.

## Completed formal result and next fixed proposal

The three original natural experiments are fully collected, independently audited and converted to typed laws and observable posteriors. The preregistered primary final trainable-minus-fixed unquantized CE enclosure is `[9.458974444184233e-8, 9.505540572915007e-8]`; both phase variants remain below plain. Every one of the 21 actual batches has empty text with probability 1. Mean fee falls by 45/4096 in every arm, while mean content-quality gains are below 2e-7. These are exact finite-model comparisons with numerical enclosures, not population confidence intervals or semantic-generation success.

The [read-only initial-law diagnosis](../ndu_natural_phase_20261223/diagnostics/initial_law_control_v1/RESULTS_ZH.md) confirms identical full initial parameters and identical policy probabilities/counts but differences in hidden-state words and 33 PCM16 sample occurrences. The initial training Q32 laws are equal; evaluation initial CE differs by about 5.40e-13. No cause has been established and the failed controlled-initial-law qualification is not restored.

The [finite proposal implementation](../ndu_natural_proposal_20261223/IMPLEMENTATION_INTERFACE_ZH.md) preserves the protocol fixed before formal quality reads: 32 head-only steps with both 8/32 endpoints saved and scored, then at most two joint steps with both endpoints retained. Exact completion, modal nonregression and the original strict CE margin govern first-pass selection. The 13-file implementation, complete 47-file producer closure and private transport have source reviews; all 20 constraint and 9 worker-control synthetic cases passed. These checks use explicit scientific mocks. The single actual loss-qualification execution is now completely collected and has passed its first independent a16 numerical audit and full 51-file completion gate. The [qualification report](../ndu_natural_proposal_20261223/LOSS_QUALIFICATION_RESULTS_ZH.md) retains all 30 native originals, complete audit identities and the actual loss admission; maximum saved finite-difference error is 2.4407171162615926e-12. The unchanged capability candidate has now completed its single actual Colab training execution, full collection, first independent a16 audit and 51-file completion gate. The [capability results](../ndu_natural_proposal_20261223/CAPABILITY_TRAIN_RESULTS_ZH.md) retain all five checkpoints: the first-passing step-8 head reduces fixed-training text-completion failure from 1 to 0 and increases Q32 CE from 0.0966761 to 0.2190342, with the same fee and nontext metrics. Step 32 also passes but is not selected under the frozen first-pass rule; both joint proposals are rejected. No evaluation semantic outcomes were read. The capability request is COLLECTED and released; the earlier loss-qualification request alone still has RELEASE_PENDING/FIXED_RUNTIME_NOT_FOUND.

The [constant-text conditional counterexample](../ndu_natural_proposal_20261223/CONSTANT_TEXT_NEGATIVE_CONTROL_ZH.md) proves that this structural-completion and strict-CE gate can admit an input-independent text head. It preserves the scheduled experiment and establishes why a future positive result must still be distinguished from input-conditioned semantic ability. No constant model or additional candidate has been executed.

## Fixed-generator portfolio and fixed-head mathematics

The [fixed public-history portfolio solver](../ndu_natural_portfolio_solver_20261223/IMPLEMENTATION_ZH.md) now has an unchanged eleven-file source closure and its [first 18-case synthetic qualification](../ndu_natural_portfolio_solver_20261223/evidence/synthetic_first/SUMMARY.json): all 18 passed, including 12 expected rejections, with original process exit 0 and all 165 archive members independently checked. It preserves physical posterior kernels, derives rigorous terminal-CE bounds, separates continuous occupancy from 16-count policies, and verifies exact primal, dual and infeasibility witnesses. That original eleven-file exporter does not itself contain a generic coupled-constraint optimizer; the later exact optimizer and a16 constraint adapter are recorded below. The complete-original driver passed its first 12-case synthetic qualification and then optimized all 15 fixed training graphs from the three original archives, retaining all 30 requests. The [complete numerical results](../ndu_natural_portfolio_results_20261223/RESULTS_ZH.md) show positive CE gains driven mainly by lower fees, text quality still exactly zero and hard-zero completion infeasible on all 15 graphs. Every FREE policy selects the same count vector (1,1,1,1,12). All original gates and full-member checks passed; the separate [path reader qualification](../ndu_natural_portfolio_path_audit_20261223/evidence/synthetic_first/SUMMARY.json) passed 15 synthetic cases, while the old actual-graph path job was observed to exit 0 before its host disconnected; its inner terminal and whole original archive have not been read, so that older result remains unaccepted. Neither saved solver evidence nor synthetic path checks are an independent optimizer reproof.

The [fixed-head derivation](../ndu_natural_proposal_20261223/FIXED_HEAD_CONVEXITY_ZH.md) proves the ideal fixed-feature cross-entropy/margin objective convex, derives its explicit matrix gradient and a 17-by-17 Gram smoothness bound, and distinguishes this result from the actual threshold branch and F32 Adam program. It also shows why a ridge edit solves a different objective and why clipping an unconstrained solution does not generally solve the box-constrained problem. No update to the frozen 32-step experiment follows from these proofs. The [separation and support derivation](../ndu_natural_proposal_20261223/FIXED_HEAD_SEPARATION_ZH.md) additionally proves the exact box-constrained binary margin formula, conditional cross-entropy lower bounds and positive-policy-support error bounds; it distinguishes real-arithmetic geometry from F32 output correctness.

The [prospective content-pairing diagnostic](../ndu_natural_proposal_20261223/INPUT_DEPENDENCE_DIAGNOSTIC_ZH.md) defines exact within-split 8-by-8 content matrices after original output generation. Its pairing statistic separates content from computation fees, with an explicit counterexample showing how fee-dependent CE can otherwise suggest an advantage for input-independent content. The diagnostic has since run for all five fixed training checkpoints: 25 complete matrices, 1,600 cells and 6,096 independently recomputed media-quality items. All positive and negative pairing gaps are retained in the [complete training-split results](../ndu_natural_proposal_20261223/CONTENT_PAIRING_RESULTS_ZH.md).

## Subsequent exact optimization and execution results

The fixed initial/head8 comparison on the previously used eight-row evaluation cohort is now complete. Both checkpoints ran once on Colab, with zero updates and no post-evaluation checkpoint selection. Independent reconstruction of the original outputs gives text quality 0 → 0.143149357805, joint quality 0.354259227032 → 0.443727575660, valid nonempty completion 0 → 1, and unchanged fee/depth/nontext bytes. Pooled terminal CE changes from approximately 0.091735217315 to 0.180341743672; the rigorous unquantized difference bounds are approximately [0.08860652612435056,0.08860652659001185], including Q32 rounding and **not** a statistical confidence interval. The text pairing gap is only 0.003476977487 (diagonal 0.143149357805, off-diagonal 0.139672380318). The earlier training-cohort gap was 0.037282806479. This describes the fixed cohorts and byte/SSE metrics, not population generalization or semantic model completion. [Full evaluation results](../ndu_heldout_eval_audit_20261223/RESULTS_ZH.md).

Root has fully checked the 101-member independent-audit archive, 388-member scientific archive, 123-member operator archive, both complete copies of the 30 native artifacts/logs, all current 39 reader and 35 runtime sources, and six original private inputs. The actual audit, completion gate and ordinary collection exited 0; the router is COLLECTED and the owned Colab runtime/kernel are released. Original warnings and failed retention/byte-reader attempts remain preserved.

The generic rational two-phase LP optimizer passed 27 initial qualification groups; the independent saved-arithmetic audit checked 23 tableaux, 24 witnesses and four invalid cases without re-solving. The a16 constrained adapter passed 10 groups and 18 expected rejections, with 16 complete/reduced primal/dual/Farkas witnesses independently reconstructed. Its two-context global-action constraint has exact mass 1/3, outside the equal-weight count16 grid. These are fixed-kernel terminal-CE optimization results, not shared-neural-policy optimality. [LP theory](../ndu_natural_portfolio_lp_20261223/SIMPLEX_DERIVATION_ZH.md), [a16 constraint results](../ndu_a16_constrained_runtime_20261223/qualification_results/RESULTS_ZH.md).

The a16 adapter also rebuilt and optimized all five saved real training graphs: ten requests, 139 inner and 256 outer originals. Initial text remains infeasible under hard-zero completion; the four trained checkpoints have the same FREE/hard-zero solution. Their CE gains include substantial fee savings. The first serialization failure is retained separately from the completed v4 run. [Five-graph results](../ndu_a16_proposal_portfolio_20261223/actual_v4_results/RESULTS_ZH.md).

The integer-policy result gives TV ≤ 6/(5M), positive floor preservation, and bounded path/CE error. All 74 initial rows and the independent complete 285-member audit passed. HIA sampler v4 has Core, encoding and independent native proofs within its declared profile, and all 473 frozen legal/invalid comparisons agree across both native programs and both VMs. The smaller instruction/step/stack counts do not establish an end-to-end speed advantage. [Quantization](../ndu_natural_hia_quantization_20261223/saved_audit_v1/RESULTS_ZH.md), [HIA proofs and measurements](../ndu_natural_hia_quantization_20261223/hia_v4_results/RESULTS_ZH.md).

The recursive profile implements the exact admissibility conditions for V=c+gamma CE_kappa(r+beta V'). Effective risk is lambda=kappa/gamma; matching lambda_child=kappa_parent beta removes nonlinear powers in the exponential recursion. A positive count16 counterexample has an exact midpoint defect of 1/2048, so general recursive NDU is not the existing terminal occupancy LP. Its first 11 groups and 11 expected rejections passed; root checked all 48 original archive members. A rational deployment bridge represents the constrained example exactly at M=48 with rows (29,3,3,3,10) and (3,3,3,3,36). [Derivation](../ndu_recursive_profile_20261223/DESIGN_ZH.md), [results](../ndu_recursive_profile_20261223/qualification_results/RESULTS_ZH.md).

The current media model uses Hepta dynamics in initial(), while advance() remains the base MLP. A separate thin implementation is being reviewed to carry all 16 physical state coordinates in F64, admit nonzero U0 and bounded public feedback, and propagate complete state/input/body cotangents across generation steps. The affine state/readout map itself is invertible and is not a reset; a readout cast must not overwrite the carried physical state. A general recursive-value/pullback backend is also being implemented separately. Neither new component is claimed experimentally complete here.

Main was re-read at 2026-12-23 16:16:01 America/New_York and remains 8ff72549f6972c29fa4466e1b77be918ad353b83. The work above is on this research branch, not a production-main release. [Refresh](evidence/main_refresh_20261223_161601_ET.json).

## Evidence and version boundaries

The initial main audit is bound to `17568f4011b1947a3731dbc764689244b6ef0ac5`
and its 18,322 Git leaf paths. A later remote refresh is bound to
`379cf946f195d3a46fca7a08138da6b699d47deb`: 18,338 paths, 16 added files and
4 modified files. The [delta review](MAIN_379CF_DELTA_ZH.md) records the full
change inventory, focused Rust review and actual independent reading of the
original paired-law synthetic experiment. Path inventory is distinct from
proving every file correct. The audit follows the relevant encoder, neuron,
NDU, Bellman, generation, budget and native execution chains.

The latest exact main refresh is `8ff72549f6972c29fa4466e1b77be918ad353b83`, with 18,380 leaf paths. Its three-commit delta contains 42 added and three modified files, all in the finite joint-law experiment directory, with no production Rust changes. The [new review](../ndu_natural_phase_20261223/MAIN_DELTA_AND_REMAINING_ZH.md) distinguishes the finite independent-sample proof from the current shared neural training cohort and identifies the missing model-law and generation-state interfaces.

| Study | Frozen source commit | Retained output |
| --- | --- | --- |
| V1 additive continuation | `9b0495cb42b13068b5ff451d719f952c32cf27d3` | `evidence/v1/` |
| V2 token-conditioned continuation | `d215b4eb4595fc53379b8e3577704c262d8c8871` | `evidence/v2/` |
| Official-partition confirmation | `3de1a0a869b6bd33c0764e4bb5235728eaee7a37` | `evidence/confirmation/`; full independent audit in `independent_audit/` |
| Five-arm inference benchmark | `11afdd48b5ae8e0d08fafbc4e33103b9b65e23b7` | `evidence/inference_benchmark/`; exact ZIP byte parts with a reassembler |
| Three-arm initial-state/phase training | `01f878876464eae77b83fbd2906233e6d130452e` | `../ndu_hcsn_bridge_20261223/evidence/three_arm_training/`; nine runs and all 45 epoch checkpoints |

Each original experiment ZIP is immutable. Later analysis and corrected
formatting are stored separately. Source seals bind exact bytes and executed
call order; public chronology is recorded separately rather than inferred
from a filename or self-authored timestamp.

The continuation prototype generates a digit token and an 8×8 image using
fixed, trained generators. The separate initial-state study now trains an
encoder, an actual two-layer Hepta phase process and both output heads. Its
trainable phase improves mean joint quality by 0.001695574 over fixed phase,
but remains 0.001288884 below direct MLP; the current scalar phase is much
slower. A separate full-forward benchmark now measures 11.765x and 31.196x throughput at batches 32 and 128, while batch 1 is 90.1192% slower. These forward timings do not measure optimizer or training throughput. The full proposed model still requires meaningful natural
text/audio/image/video generation, feedback-controlled neuron dynamics,
general recursive NDU training, quality constraints and measured device costs.

## Reproduce the existing V1/V2 analyses

Obtain and hash-check the original joint-digits archive documented in
[evidence/audit/README.md](evidence/audit/README.md). The commands below use its
extracted `hepta-ndu-joint-20261220` directory as `/path/to/old_bundle`.

From the repository root:

```bash
python3 research/ndu_continuation_20261223/analyze_results.py \
  --input-bundle /path/to/old_bundle \
  --output /path/to/v1_analysis

python3 research/ndu_continuation_20261223/analyze_results.py \
  --input-bundle /path/to/old_bundle \
  --source-ref d215b4eb4595fc53379b8e3577704c262d8c8871 \
  --artifact research/ndu_continuation_20261223/evidence/v2/continuation_results.zip \
  --receipt research/ndu_continuation_20261223/evidence/v2/public_execution_receipt.json \
  --output /path/to/v2_analysis

python3 research/ndu_continuation_20261223/diagnose_sampling_noise.py \
  --input-bundle /path/to/old_bundle \
  --output /path/to/sampling_noise_diagnostic.json
```

These programs require NumPy; plot generation also requires Matplotlib.
They read experiment source at the specified Git object. They do not fit a
new head, select a new policy, or replace retained samples. Environment
versions and numerical tolerances are recorded in the evidence.

## Audit the collected confirmation archive

From the repository root, these commands check the exact public archives, all
3,823 inputs, all 22,938 actual paths and the original 5,000 bootstrap draws:

```bash
python3 research/ndu_continuation_20261223/confirmation/analyze_confirmation.py \
  --archive research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --receipt research/ndu_continuation_20261223/evidence/confirmation/public_execution_receipt.json \
  --receipt-sha256-path archive_sha256 \
  --v2-archive research/ndu_continuation_20261223/evidence/v2/continuation_results.zip \
  --extract-dir /path/to/new_confirmation_extract \
  --output-dir /path/to/new_confirmation_audit
```

The paired expected utility difference is +0.007130631457, with an image-row
95% bootstrap interval [0.006478274156, 0.007825992985]. This is the same
benchmark with previously unused official images and three fixed generators.
The original implementation took about 6.33 times as long as static T, despite
lower mean registered MACs. The separate inference benchmark addresses that
implementation cost; its results cannot change the frozen confirmation.

That matched benchmark is now complete and independently checked. Across
172,035 timed paths, one-time array preparation and validation made the
dynamic implementation 7.398593 times faster than its raw JSON-list version,
with identical outputs. Prepared NumPy remained 6.9257% slower than the
original generic static-T implementation; HIA action choice added 8.4572%
relative to prepared NumPy. The complete results retain both slowdowns,
setup time, all seed/round means and exact output identities.

The initial stricter score check failed; its record and the complete numerical
diagnosis are retained. The final audit uses the existing native cross-version
profile, with exact equality required for discrete actions and integer costs.
See [CHECKER_USAGE_ZH.md](confirmation/CHECKER_USAGE_ZH.md) for the precise
numerical checks and their limits.

## Replay a collected confirmation archive

The complete confirmation ZIP includes the frozen implementation, required
old data/checkpoints, sealed V2 selection, original official ZIP, generated
inputs, per-input expectations, actual output paths, bootstrap values and a
file manifest. Check the published archive identity before extracting it to
an empty directory. Its layout supports replay without new data downloads:

```bash
python3 /path/to/confirmation_archive/source/confirmation/confirmation.py \
  --bundle /path/to/confirmation_archive/old_bundle \
  --policies-dir /path/to/confirmation_archive/v2_selection \
  --official-zip /path/to/confirmation_archive/official/optical_recognition_handwritten_digits.zip \
  --output /path/to/new_confirmation_run
```

The output directory must not already exist. The source relation check runs
before the new partition is parsed. The replay retains all rows and fixed
policies; it does not turn the evaluation partition into training data.
Runtime measurements and archive bytes can differ across executions, while
input identity, model identity and declared numerical checks remain explicit.

## Execution checks

Six V2 mechanism tests, seven confirmation mechanism tests and five
independent-checker synthetic tests cover the
nontrivial training split, continuation target, action/cost and data-alignment
contracts. Independent artifact analyses additionally check real generated
outputs, source/policy identities and complete path ledgers. HIA proof and
native execution have their own scoped records under `hia_gate/`.

This package changes research Python/HIA and evidence files. No production
Rust path was edited. `just fmt` was attempted in the repository environment;
the `just` executable was unavailable. A full Rust regression run is not
represented as having completed.
