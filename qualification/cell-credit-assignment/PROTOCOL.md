# Frozen candidate credit assignment experiment

This protocol tests a small synthetic mechanism: whether candidate identity, permutation symmetry, and the ability to represent a context-dependent risk relation improve action selection. It does not test seven learned biological cell types, a production Hepta circuit, native HIA performance, or recursive self-improvement. Earlier six-cue owner closure results are motivation only; no earlier outcome is an observation in this experiment.

## Fixed design and timing of the freeze

There are exactly three environments (`aligned`, `context_reversal`, `hidden`) and twelve seeds in each:

`17041, 17053, 17077, 17093, 17107, 17123, 17137, 17159, 17167, 17183, 17203, 17209`.

Each of the 36 conditions supplies **512 uniformly logged training observations** and **8,192 confirmation rows**. Every fit uses those same 512 records, each containing one observed physical candidate and its outcome. The penalty is fixed at **lambda = 1**. There is no hyperparameter search, adaptive stopping, seed replacement, confirmation-driven retraining, or choice of the best arm after inspecting confirmation.

Before executing the study, `--protocol-only` records SHA256 hashes of `experiment.py`, `scorer.py`, `test_scorer.py`, and this protocol. It creates no training or confirmation observations. The source and this protocol are committed and pushed before confirmation is run. The execution command requires that frozen manifest and rejects any difference in source hashes or design constants. A hash establishes byte identity; it does not independently establish when the source was committed or confer evaluator authority. Git provenance and the provider execution receipt must be retained separately by the caller.

During execution, **all four distinct fitted models in all 36 conditions are fitted and frozen before any confirmation batch is generated**. Every condition writes `MODEL_FREEZE.json`, including weights and training-log hash; `ALL_MODELS_FROZEN.json` binds all 36 model records before the confirmation phase begins. Numpy weight arrays are marked read-only. Confirmation does not update weights, choose hyperparameters, or replace a seed. An execution error leaves partial evidence and prevents a completed summary; it does not authorize dropping a condition.

## Observations, identities, and independent random streams

Each row contains two physical candidates. Their risks are independent Uniform[0,1] draws; the visible context is independently uniform over `{0,1,2}`. Each candidate receives an independently sampled 64-bit hexadecimal identity from a separate identity stream. Identity is independent of risk, context, outcome, and displayed position. A within-pair identity collision fails execution. Candidate identities stay attached to the same physical candidate when display order is reversed.

The logging policy chooses either candidate with probability 0.5. A training record includes the source-row identifier, context, both visible candidate risks and identities, the chosen identity, its binary failure label, and propensity 0.5. **Only the chosen candidate's failure is generated for training.** A reordered pair is the same observation, not another example. No outcome for its unchosen candidate enters fitting. Positional heads receive only rows in which their position was chosen, whose counts may differ; shared and monolithic models each receive all 512 observed rows.

The sampling root is `SeedSequence([seed, environment_index, phase])`, where environment indices follow the declared order and phase 0 is training, phase 1 is confirmation. Five spawned purpose streams are allocated to visible features, physical identities, logging choices, latent state, and outcome noise. Confirmation streams are instantiated only in the evaluation phase after all model freezes. This separates training and confirmation pseudorandom draws. It does not turn different seeds, contexts, or environments from one synthetic generator into independent real-world sources.

## Environment mechanisms

Let `r` be a candidate's visible risk and `c` the visible context. Outcomes are Bernoulli failures.

| Environment | Failure probability |
|---|---|
| `aligned` | `p(failure | r,c) = r` in every context |
| `context_reversal` | `r` when `c=0`; `1-r` when `c=1`; `0.25 + 0.5r` when `c=2` |
| `hidden` | A fresh latent flip, shared by the pair, is sampled independently with probability 0.5 on each row. Conditional on that latent state, each candidate has probability `r` or `1-r`; policies cannot observe the flip. Conditional on visible inputs alone, each candidate's failure probability is exactly 0.5. |

The first environment favors the frozen parent ordering. The second requires a context-by-risk interaction that the shared six-feature representation can express and the positional seven-feature affine head cannot generally express. This deliberately controlled representational difference is a mechanism probe, not evidence that modular organization generally outperforms an unrestricted monolithic model. The hidden environment provides a negative control for claims of useful information absent from the observations.

For confirmation only, the simulator generates both physical candidates' potential binary failures using independent candidate-specific outcome noise conditional on the row state. All six frozen policies see the same visible row and use the same potential outcome when selecting the same candidate. The learner has no access to confirmation labels or latent flips. This is direct simulated policy evaluation with common random numbers; it is not off-policy inference from a logged real environment, and it makes no IPS or counterfactual-identification claim about real data.

## Six prespecified arms

All arms choose the candidate with the lowest un-clipped predicted failure score. Exact score ties use the lexicographically smaller physical identity, preserving the same physical choice under a display swap.

| Arm | Representation, prior, and fit | Fitted coefficients |
|---|---|---:|
| `parent` | Frozen score equal to the candidate's visible risk | 0 |
| `raw_positional` | Two position-specific affine heads on `[left risk, right risk, left-right, I(c=0), I(c=1), I(c=2), 1]`; each head sees only its actually chosen observations. Prior equals its own position's risk. | 14 |
| `symmetrized_positional` | The **same fitted positional weights**; average each physical candidate's original-order score and its mapped-back reversed-order score. No extra training rows or fit. | 14 |
| `shared_linear` | One shared two-feature candidate scorer `[r,1]`, prior `[1,0]`, fitted on all chosen candidates | 2 |
| `shared_context` | One shared six-feature scorer `[r I(c=0), r I(c=1), r I(c=2), I(c=0), I(c=1), I(c=2)]`, prior `[1,1,1,0,0,0]` | 6 |
| `monolithic_context` | The same six-feature hypothesis and prior, independently assembled and fitted by augmented least squares; not a copied model object or copied weight array | 6 |

For every fit, minimize `sum_i (y_i - x_i^T w)^2 + lambda * ||w-w0||^2`, with lambda fixed at 1. `scorer.py` accumulates normal equations and solves them. The monolithic control independently constructs the chosen-candidate design matrix and solves the augmented system `[X; sqrt(lambda) I] w ≈ [y; sqrt(lambda) w0]` with `numpy.linalg.lstsq`. The model copies must not share weight memory, maximum weight difference must be below `1e-11`, and shared-context and monolithic-context physical actions must agree on all confirmation rows. A discrepancy fails the control instead of being interpreted as a modular advantage.

The raw and symmetrized positional arms intentionally share their fit; only the readout intervention differs. Their fit cost is recorded once and referenced by both arms. The two six-feature controls test equivalent hypotheses, while the positional, linear, and contextual hypotheses have **different parameter counts and fit procedures**. This design is not parameter-budget matched, optimizer-time matched, or a measurement of full cost-adjusted NDU.

## Recorded endpoints

Every condition records the canonical JSONL training log and its SHA256; all weights, little-endian float64 weight-byte hashes, observed row counts per head, fitted coefficient counts, fit wall/CPU time, and model-freeze hash; the confirmation NPZ and its SHA256; and one result record for each arm.

The confirmation NPZ contains visible features, identities, physical candidate failures, visible conditional failure probabilities, and the latent flip for simulator reproducibility. The evaluation scorer receives only visible risk and context; identities are used only for deterministic tie-breaking. A recorded latent variable must not be used to add a new fitted arm or revise the registered result.

For each arm, report:

* Realized success count and rate, where success is one minus the selected physical candidate's binary failure.
* Count and rate of physical-action changes when the same pair is displayed in reverse order, plus maximum mapped-back score discrepancy. A permutation-consistent policy may still be incorrect; symmetry is not the success endpoint.
* Mean expected regret relative to the best action given **visible information**, `p_visible(chosen) - min_a p_visible(a)`. For `hidden`, both visible probabilities are 0.5, so this regret is zero for every policy. It is not measured against a clairvoyant policy that observes the latent flip.
* Evaluation wall/CPU time, including original and swapped scoring and endpoint calculation. Preparation and whole-run wall/CPU are also recorded. These timings are local process measurements, not GPU energy, vendor billing, amortized training cost, or complete agent-system cost.

## Sole confirmatory contrast and error control

The only formal contrast in each of the 36 declared conditions is:

`shared_context success - symmetrized_positional success`.

For a fixed condition, define the paired row difference `D_i` using the shared potential outcomes. Then `D_i` is in `[-1,1]`, and the frozen policies are independent of subsequently generated confirmation rows. Under the generator's independent-row assumption, a one-sided Hoeffding bound with a union bound over all 36 conditions yields:

`radius = sqrt(2 * log(36 / 0.05) / 8192)`

`simultaneous lower bound = mean(D_i) - radius`.

Report the paired integer sum, mean difference, radius, lower bound, and whether the lower bound is strictly above zero. The union bound requires no independence between the 36 condition-level contrasts. It does require the within-condition row assumptions and the stated freeze. A positive bound supports a directional success difference for that synthetic condition under this design; it is not an effect-size sufficiency threshold, a seven-cell-system superiority claim, or a claim about an unseen real-world source distribution.

All other comparisons, swap statistics, regret summaries, timing differences, and across-seed summaries are descriptive. In particular, no significance claim is made by counting favorable seeds, choosing the largest contrast, or treating 36 generated conditions as 36 independent real-world task families. Confirmation outcomes cannot be used to change this protocol and retain the original confirmatory interpretation.

## Execution and output discipline

Both modes require a new output directory and refuse to overwrite an existing directory. From this directory, freeze without generating any observations:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B experiment.py \
  --protocol-only --output /absolute/path/protocol-freeze
```

After source/protocol commit and publication, run the frozen study with the retained manifest:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B experiment.py \
  --frozen-manifest /absolute/path/protocol-freeze/PROTOCOL_MANIFEST.json \
  --output /absolute/path/confirmation-run
```

The runner does not submit a cloud job, change production weights, perform an external action, or grant adoption authority. `SUMMARY.json` explicitly records `general_rsi_demonstrated=false`, `production_adoption=false`, `independent_real_world_sources=0`, and `parameter_or_full_cost_matched=false`. Execution environment and original provider receipts must accompany any later cloud result report. A separate hand-constructed smoke fixture of at most eight rows may validate mechanics before the freeze; it is not confirmation data and must never be appended to the 512 logged training observations or 8,192 confirmation rows.
