# Conditional-moment critic execution

The objective and candidate menu are frozen in `CRITIC_PLAN.json`, SHA256
`522f1c246f57149b8f28da6e713218c727ed193cc7fc4d8856b59a91983164da`.
The mathematical argument is in `CONDITIONAL_MOMENT_CRITIC_ZH.md`.

`critic.py` implements two strongly convex log-link moment heads and the matching
expected-value ridge heads. `critic_inference.py` is the shared inference-only
implementation of the seven features and two-dot-product gate; it uses only the
Python standard library. Every coefficient, including the intercept, is regularized.
Ridge uses `mean(square(error))/2 + lambda*norm(weight)^2/2`.

The Newton solver keeps the gradient-norm threshold `1e-10`. A first synthetic
scalar check exposed loss-rounding stagnation. The retained failure shows a
predicted decrease around `1.45e-20`, below the objective's floating resolution.
The corrected solver accepts a residual-improving step at that scale only when
the new objective is within eight machine-epsilon units of the old magnitude.
This changes neither the objective nor the stopping tolerance. Residual-derived
distance/gap values remain floating diagnostics, not rigorous rounding bounds.

## 1. Fit and freeze before test scoring

The 96-context actor must first retain all 192 initial/refinement records and its
complete attempt ledger. The following command validates that evidence, binds
inputs to the three frozen cohort input files, then reads only train and
calibration targets:

```bash
python fit_critic.py \
  --inputs /absolute/generation/INPUTS.json \
  --outputs /absolute/generation/OUTPUTS.json \
  --runtime /absolute/generation/RUN_MANIFEST.json \
  --fixed /absolute/generation/PREDICTIONS_FIXED_BEFORE_SCORING.json \
  --selection-manifest /absolute/selection/SELECTION_MANIFEST.json \
  --train-targets /absolute/selection/scoring_only/TARGETS_train.json \
  --calibration-targets /absolute/selection/scoring_only/TARGETS_calibration.json \
  --out /absolute/new_critic_fit
```

It retains 36 controller candidates: two terminal representations, three token
utility rates, two learning objectives, and three regularization choices. Each
candidate has two heads. Calibration CE includes already-paid initial tokens.
Candidates within `1e-12` of the largest calibration CE use the largest ridge.
The 12 selected families, all candidate weights and optimization histories remain
in `CRITICS.json`.

`ONLINE_GATE.json` contains only the preselected primary family,
`ndu/known_projected/eta_1_256`, its two seven-coefficient vectors and execution
contract. `CRITICS_FIXED_BEFORE_TEST_SCORING.json` binds both files. The online
actor must check these identities before importing the gate. Fitting does not
load a sealed target file.

The offline and cloud interfaces are identical:

```python
from critic_inference import features, decide
feature = features(damaged_text, initial_record)
decision = decide(feature, initial_record["output_token_count"],
                  online_gate["heads"], "ndu", 1/256, budget=128)
```

Each dot product forms seven separate binary64 products in feature order 0–6,
then reduces them with `math.fsum`. There is no platform-BLAS reduction in the
gate. Training linear algebra still uses NumPy. The online actor imports neither
the training module nor SciPy, and retains every actual fresh initial response
before applying this function. Artifact identity does not imply a separate GPU
generation will return identical text; any differences must remain in its ledger.

## 2. Freeze every test decision before reading test labels

`predict_critic.py` accepts the same four retained generation inputs, plus
`--critics`, `--critics-fixed`, and a new `--out` directory. It has no target-file
argument. It retains all 12 fitted policies and 11 fixed baselines on indices
64–95, then writes `TEST_DECISIONS_FIXED_BEFORE_SCORING.json`.

The gate consumes only the initial response features. Refinement output and cost
are selected from the retained trajectory only after choosing the action.
Changing future payloads or future latency cannot change that decision. Prefix
trace cost remains distinct from a new online execution.

## 3. Score the sealed files last

`score_critic.py` requires `--critics`, `--critics-fixed`, `--decisions`,
`--decisions-fixed`, `--selection-manifest`, `--targets` pointing to the isolated
`TARGETS_sealed_test.json`, and a fresh `--out` JSON path. It verifies the weight
and decision identities before its first sealed-label read. The source selection
manifest binds the scoring target identity.

All declared token-utility rates, per-participant summaries, the full actual
generation batch ledger, and all fixed policies are retained. The scorer does
not choose a test winner or equate prefix replay with online latency.

## Verification

`verify_critic.py` compares 15 scalar cases against 80-digit roots, eight
multivariate cases against separately coded BFGS objectives/gradients, and a
ridge case against exact rational normal equations. It checks calibration cost,
regularization ties, budget admission, and the absence of a numerical deadband.
Its tail-risk example has stop quality `0.5`, refinement mean `0.55` and refinement
entropic CE about `0.4272`; the two objectives correctly select different actions.

`verify_critic_pipeline.py` executes the three separate command-line programs
using artificial responses and labels on the frozen damaged inputs. It verifies
all 36 candidates, 23 test policies, primary online-gate export, immutable output
selection, and rejection of unknown calls or changed inputs. These are functional
and numerical checks; they execute no model and read no real scoring target.
