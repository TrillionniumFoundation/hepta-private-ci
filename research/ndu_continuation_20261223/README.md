# Global NDU control of a forward joint-output process

This research implements dynamic joint-output control, its mathematical assumptions, and the interfaces needed to connect multimodal encoders, continuous Hepta state, actual generators and recursive utility. The current main snapshot is `8ff72549f6972c29fa4466e1b77be918ad353b83`; the research branch is `research/ndu-continuation-value-20261223-54bd`. Research evidence is recorded separately from production integration.

## Current conclusions

The architecture is feasible as a stochastic control problem. A useful implementation must preserve task-relevant state, generate meaningful conditional outputs, price the actual resources, and optimize a declared recursive objective. A Merton analogy alone does not supply these components.

The original fixed 1/8 joint update identifies a direct proxy-to-deployment failure: the continuous objective improved while actual codec utility and content pairing decreased. Its complete retained results appear below. Earlier diagnostics also identify two concrete quality problems. First, the old MLP advance reduces within-action context RMS to about 0.00733 of the root scale on the eight saved training inputs, although the augmented feature matrix remains full column rank. Second, constant grey image/video and silence already attain high scores under the existing normalized SSE metric. Numerical correctness and increased scalar utility therefore do not establish useful multimodal generation.

| Component | Actual status | Evidence |
| --- | --- | --- |
| Task-dependent continuation | V2 confirmed on 3,823 previously unused official digit inputs; mean utility gain +0.007130631457 under the frozen task and prices | [Results](RESULTS_ZH.md), [confirmation](confirmation/README_ZH.md) |
| Natural-input encoding | 16 contexts and 64 real frozen encoder forwards retained; encoder weights were not trained | [E64 verification](../ndu_natural_p16_20261223/e64_verification/README_ZH.md) |
| Natural text head | Fixed head8 reaches text q 0.143149357805 on the previously used eight-row evaluation cohort; completion 0→1, fee unchanged | [Fixed evaluation](../ndu_heldout_eval_audit_20261223/RESULTS_ZH.md) |
| Conditional correspondence | Evaluation text correct-pair minus off-diagonal quality is only 0.003476977487; original byte/SSE metrics are not semantic judges | [Pairing](../ndu_natural_proposal_20261223/CONTENT_PAIRING_RESULTS_ZH.md), [conditional quality](../ndu_natural_proposal_20261223/CONDITIONAL_QUALITY_ZH.md) |
| Existing nontext heads | Training image/video reduce constant-baseline SSE by less than 1%; audio SSE is slightly worse than silence | [Fixed baseline](../ndu_natural_proposal_20261223/zero_raw_baseline/RESULTS_ZH.md) |
| Persistent Hepta state | Full sixteen-state F64 carry, bounded public feedback, input/body VJP implemented; first 16 checks passed | [Design](../ndu_continuous_carry_20261223/DESIGN_ZH.md), [results](../ndu_continuous_carry_20261223/RESULTS_ZH.md), [stability](../ndu_continuous_carry_20261223/STABILITY_ZH.md) |
| Carry autograd | Three first Colab checks complete; 443 saved gradient coordinates agree with the original pullback, all resources collected/released | [Torch results](../ndu_continuous_carry_20261223/TORCH_RESULTS_ZH.md) |
| Recursive NDU | Finite-DAG first six checks and two Colab Torch connections complete; 175 saved gradient coordinates match references exactly | [Backend](../ndu_recursive_dag_20261223/README_ZH.md), [Torch results](../ndu_recursive_dag_20261223/TORCH_RESULTS_ZH.md) |
| Paired state measurement | Eight fixed training inputs: original within-action MLP context RMS about 0.00733 of root, zero-drive carry 1.126419; 25 of 28 L1 pairs grow and 3 shrink; no output-quality or speed result | [Actual result and independent reader](../ndu_carry_state_measurement_20261223/RESULTS_ZH.md) |
| Stateful natural joint update | One actual Colab update, 825,228 gradient coordinates checked and all update words reproduced; proxy mean CE +0.000948740800 but actual codec mean CE −0.005197287442 | [Actual result](../ndu_stateful_saved_audit_20261223/results/RESULTS_ZH.md), [model](../ndu_stateful_phase_media_20261223/README_ZH.md) |
| Actual constrained backtracking | Three predeclared independent steps, 24 actual trees, 1824 decoded payloads; 1/128 selected with actual CE and four-q protection | [Independent results](../ndu_actual_backtrack_saved_audit_20261223/results/RESULTS_ZH.md) |
| Constrained output portfolio | Exact fixed-kernel occupancy optimization, global constraints, integer deployment and separate shared-policy limitations documented | [LP](../ndu_natural_portfolio_lp_20261223/SIMPLEX_DERIVATION_ZH.md), [actual five graphs](../ndu_a16_proposal_portfolio_20261223/actual_v4_results/RESULTS_ZH.md) |
| Strict real CE | All 40 saved laws and 2,920 leaves enclosed with directed integer arithmetic; selected 1/128 mean gain strictly positive, original 1/8 strictly negative; original selection unchanged | [Numerical results](../ndu_rational_ce_20261223/results/RESULTS_ZH.md), [proof](../ndu_rational_ce_20261223/PROOF_ZH.md) |
| HIA execution | Actual generation action control, a separately proved bounded sampler, and 110 matched boundary calls connecting eleven exact F32 laws through the unchanged native ABI | [Generation](hia_gate/README.md), [integer sampler](../ndu_natural_hia_quantization_20261223/hia_v4_results/RESULTS_ZH.md), [exact-law native connection](../ndu_exact_policy_hia_adapter_20261223/results/RESULTS_ZH.md) |

The paired carry measurement is complete, and the first fixed stateful joint update is also complete. Its numerical audit passed, while actual output improvement failed: all 72 integer policy nodes moved one count from text refinement to STOP, while the complete update reduced both cost and actual content quality. Subsequent saved-path attribution shows a positive law contribution and a negative payload/feedback contribution. All negative changes are retained. [Soft-to-actual transfer conditions](../ndu_soft_actual_transfer_20261223/SOFT_ACTUAL_TRANSFER_ZH.md) distinguish quantization, feedback and reward-map error; [running costs and adjoints](../ndu_recursive_running_cost_20261223/RUNNING_COSTS_AND_ADJOINT_ZH.md) state where measured costs enter the recursive objective. No proposal was promoted merely because its proxy improved.

### Completed attribution and exact policy conversion

The [three-law, four-cell saved-output diagnostic](../ndu_stateful_law_reweight_20261223/results/RESULTS_ZH.md) completed all 96 context cells and 7008 weighted leaves. M16 mean-conditional CE changed by −0.005197287442: law contributed +0.007037711294 and payload/feedback −0.012234998735. Continuous same-floor and M256 laws still lose about 0.0119. Cross-cells reweight saved paths rather than rerunning a neural actor on the other checkpoint's state; this is not parameter-causal identification.

The [exact integer bridge](../ndu_exact_policy_bridge_20261223/results/RESULTS_ZH.md) passed 12 valid generic inputs, 11 HIA-ABI-admitted laws, 21 expected rejections and 2688 count16 action checks. Fraction probabilities and the minimum denominator divisible by 16 are checked independently. This run is a host integer reference with HIA native=false. Precision alone does not fix the observed content loss. The [derivation](../ndu_randomized_count16_20261223/RANDOMIZED_COUNT16_ZH.md) states conditional-randomness and information-graph requirements.

The subsequent [native adapter execution](../ndu_exact_policy_hia_adapter_20261223/results/RESULTS_ZH.md) connected the same eleven admitted laws to the unchanged candidate ELF and original caller. All 110 first/last action-interval ranks matched the independent Fraction oracle; both real exits were zero, and the complete originals were retained. The capacity-excluded twelfth law received no native calls. This finite connection leaves the original proof scope and random-source requirements unchanged.

The [actual-output score-gradient interface](../ndu_actual_score_gradient_20261223/ACTUAL_SCORE_GRADIENT_ZH.md) specifies a future declared stochastic output kernel, fixed-event state VJP, per-input CE normalization, parameter-dependent costs, and finite-sample ratio bias. This theory does not turn the current deterministic argmax/codec proxy gradient into an actual-output likelihood gradient.

### Actual backtracking improvement

The [fixed three-step experiment](../ndu_actual_backtrack_saved_audit_20261223/results/RESULTS_ZH.md) has completed with one Colab scientific submit, real exit 0, full collection and release, and a separate successful saved-word/codec audit. All three candidates start independently from the same original checkpoint and saved gradient. Step 1/32 improves CE but fails the frozen audio/video quality constraints. Steps 1/128 and 1/512 pass; the prescribed first-pass order selects 1/128.

Selected mean-conditional actual CE is 0.2912748883974565, up 0.007453733804168972 from before. Joint quality rises by 0.0023850278355377293; all four exact expected codec quality measures are nondecreasing and valid/nonempty completion stays one. All candidates retain the same (3,3,3,3,4) counts at all 72 decision nodes. This finite training-cohort improvement does not establish input-adaptive modality allocation, semantic quality or generalization. The original negative 1/8 update and every rejected candidate remain retained; no checkpoint was deployed or original overwritten.

### Strict numerical enclosure of the saved objective

A single fixed source run separately enclosed 40 conditional CEs, five mean-conditional CEs, five pooled CEs and eight aggregate differences. The selected 1/128 mean-conditional gain is enclosed by [0.0074537338041690275024950604224274686596, 0.0074537338041690275024950604224274719672]. The largest exact difference-interval width is at most 3.3105e-36. The original 1/8 negative result and all three backtracking candidates are retained; four singleton laws contain their exact rewards. This computes deterministic bounds for the saved finite laws and fixed prices. It neither changes the original F64 selection or quality gates nor establishes statistical, semantic or new-input performance. [Complete numerical results](../ndu_rational_ce_20261223/results/RESULTS_ZH.md).

## Mathematical and implementation reading order

1. [Framework](FRAMEWORK_ZH.md): state, output processes, control, joint utility and Merton correspondence.
2. [Repository audit](AUDIT_ZH.md): full path inventory, focused source chains, actual results and remaining integration requirements.
3. [Policy regularization](NDU_POLICY_REGULARIZATION_ZH.md), [critic propagation](NDU_CRITIC_PROPAGATION_ZH.md) and [generator gradients](NDU_GENERATOR_GRADIENT_ZH.md).
4. [Recursive profile](../ndu_recursive_profile_20261223/DESIGN_ZH.md): the exact conditions under which recursive utility reduces to a terminal CE; the incompatible-clock case remains nonlinear.
5. [Fixed-head convexity](../ndu_natural_proposal_20261223/FIXED_HEAD_CONVEXITY_ZH.md), [separation bounds](../ndu_natural_proposal_20261223/FIXED_HEAD_SEPARATION_ZH.md) and [saved feature geometry](../ndu_natural_proposal_20261223/head_geometry/HEAD_GEOMETRY_ZH.md).
6. [Source/evidence identities](PUBLICATION.json) and [latest main delta](../ndu_natural_phase_20261223/MAIN_DELTA_AND_REMAINING_ZH.md).

The implemented recursive family is V=c+gamma CE_kappa(r+beta V_child) on a fixed finite DAG. It is broader than one terminal CE, but does not implement every continuous-time stochastic differential utility. Preference kappa is fixed or externally calibrated; maximizing freely over it would change the user's risk preference. Targets and realized quality remain training/evaluation data and do not enter the inference actor's public state.

## Retained earlier results

The [formal natural three-arm study](../ndu_natural_phase_20261223/FORMAL_THREE_ARM_RESULTS_ZH.md) retains its all-empty text outputs and failed initial-law control. The subsequent [capability training](../ndu_natural_proposal_20261223/CAPABILITY_TRAIN_RESULTS_ZH.md) retains all 32 head steps and both rejected joint proposals; head8 follows the original first-pass selection rule. The [posterior conversion](../ndu_natural_posterior_driver_20261223/README_ZH.md) preserves all three arms' actual output laws without new model execution.

The [vectorized forward](../ndu_hcsn_vectorized_20261223/RESULTS_ZH.md), [VJP](../ndu_hcsn_vectorized_20261223/VJP_RESULTS_ZH.md) and [earlier Torch qualification](../ndu_hcsn_torch_20261223/CLOUD_QUALIFICATION_REPORT_ZH.md) have their own scopes. Forward batching gains do not establish training speedups. The [matched inference benchmark](inference_benchmark/RESULTS_ZH.md) retains HIA overhead and the prepared implementation's remaining slowdown against static inference.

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
