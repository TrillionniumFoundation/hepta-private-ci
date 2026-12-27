# Direct-programmed HCSN stem

CPU compilation of typed affine knowledge into a protected semantic subspace,
with the existing two-state phase-type HCSN branch maintaining dynamic latent
state. Construction uses NumPy, no examples, gradients, optimizer or GPU API.
GPU use in evaluate.py is forward qualification of CPU-authored tensors only.

The three presets contain 100807692, 503654412 and 996651532 stored FP32
parameters. These are generated from a small analytic description; they are
not independently learned facts. The twelve guaranteed rules also have the
compact implementation B @ input + b. Dynamic tasks must separately establish
the value of the HCSN branch and of increasing model size.

Run compile_campaign.py --root /absolute/new-output from this directory's
repository. The output must not exist. Each tensor shard has a SHA-256 and an
exact runtime shape. The fresh artifact schema distinguishes direct programming
from historical dataset-derived training. Edit patches preserve the parent.

See research/hcsn_direct_programmed_20261227 for the fixed evaluation protocol,
scope, independent review, actual results, HIA qualification and audit.

## Reproduce construction and evaluation

Run from the repository root. All output paths below must be new; keep retained
qualification results unchanged. Construction needs Python and NumPy. Dense
evaluation and sessions additionally need a compatible PyTorch CPU/GPU runtime.

```sh
python tools/hcsn/direct_programmed_stem_20261227/compile_campaign.py \
  --root /absolute/new-campaign
python tools/hcsn/direct_programmed_stem_20261227/evaluate.py \
  --model /absolute/new-campaign/models/0p1B \
  --patch /absolute/new-campaign/patches/0p1B \
  --output /absolute/new-results/0p1B.json --device cuda
python tools/hcsn/direct_programmed_stem_20261227/qualify_runtime.py \
  --model /absolute/new-campaign/models/0p1B \
  --output /absolute/new-session-results/0p1B --device cuda
```

The other size directories are `0p5B` and `1B`. Construction never imports
Torch. Evaluation uses inference mode and never optimizes parameters. Model
source hashes are part of the artifact contract: use the exact supplied
compiler, rules and upstream model/config files when loading existing bundles.

## Use an isolated inference session

```python
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path("tools/hcsn/direct_programmed_stem_20261227").resolve()))
from runtime import DirectStemRuntime

runtime = DirectStemRuntime("/absolute/new-campaign/models/0p1B", device="cuda")
session = runtime.session({"principal": "example", "run": "run-1", "cell": "prediction"}, 0)
result = session.run(np.zeros((1, 32), dtype=np.float32), expected_revision=0)
session.save("/absolute/new-state-snapshot")
restored = runtime.session({"principal": "example", "run": "run-1", "cell": "prediction"}, 0)
restored.restore("/absolute/new-state-snapshot")
```

Sessions are single-caller research objects. They accept the exact typed numeric
feature contract in rules.py, not raw language or sensor data. The full hidden
vector uses `raw_hidden_v1`; no implicit Q24 conversion or semantic encoder is
assumed. Scope/generation/revision checks prevent accidental state mixing but
do not replace the production CellOwner's authorization and journal. These
objects return no execution authority and do not adopt weights in live slots.

## Stateful operator modules

- `phase_primitives.py`: absorbing first-hit and reset-renewal semantics,
  endpoint probability, event count, and a constrained mean-to-rate inverse.
- `finite_control.py`: explicit two-state/two-action/two-observation model,
  Bayes belief, complete finite-horizon policy-tree weights, Value/Decision/
  Planner and reversible objective edits. It is a small independent operator,
  not a capability attributed to the dense billion-parameter body.
- `hia/`: actually compiled Q30 two-state update and a Linux x86-64 native
  adapter. Coefficient exponentials remain host FP64; full dense HIA execution
  is not implemented by this primitive.
- `hia_control/`: fixed H3 alpha weights compiled to Q32/Q30 native HIA,
  with a three-winner interval compression of the 128-policy selector. Host
  Bayesian updates remain explicit; two near-boundary FP64 differences are
  retained. See that directory's README for source, native and arithmetic scope.

Independent numerical references need SciPy and use fresh destinations:

```sh
python tools/hcsn/direct_programmed_stem_20261227/qualify_phase.py \
  --out /absolute/new-phase-result.json
python research/hcsn_direct_programmed_20261227/qualify_finite_control.py \
  --output /absolute/new-finite-control-results
```

Read the main research report and artifact index for exact tested sizes,
scope, actual outcomes, known simple baselines, and outstanding foundation
capability / production integration requirements.

## Structured execution of the authored dense program

`compile_structured.py` verifies every parent tensor against the fixed CPU
construction before writing a separate factor bundle. `structured_model.py`
executes its DCT sites through FFT and its protected projection through rank-32
products. This reduces stored factors to 122,916 / 282,666 / 414,770 F32 scalars;
those factor counts are not renamed billion-parameter models. Original dense
parents remain intact. Reassociation changes FP32 rounding, so full hidden,
state, rules, edit and streaming equivalence have a separate frozen protocol.

```sh
python tools/hcsn/direct_programmed_stem_20261227/compile_structured.py \
  --parent /absolute/new-campaign/models/0p1B \
  --output /absolute/new-structured/models/0p1B
python tools/hcsn/direct_programmed_stem_20261227/qualify_structured.py \
  --parent /absolute/new-campaign/models/0p1B \
  --structured /absolute/new-structured/models/0p1B \
  --patch /absolute/new-campaign/patches/0p1B \
  --output /absolute/new-structured/evaluation/0p1B.json --device cuda \
  --execution-mode fft_dense_out
```

Use the corresponding parent names for the other sizes. The fully_factored
mode is retained for reproduction of its rejected hidden-equivalence result.
The fft_dense_out mode keeps the original out.weight/out.bias bytes and Linear
execution, while replacing the other three dense sites by FFT. Its dependency
payload is approximately 101 MB / 505 MB / 998 MB, including the base factors
and referenced parent out tensors. Active runtime tensors are counted separately.
The original out files are referenced, not duplicated.

For direct inference, hybrid_model.load_hybrid(parent_directory,
factor_directory, device="cuda") returns the model, base factor manifest and
explicit execution receipt. The model retains the upstream forward/state API;
this does not register a new production CellOwner provider. Construction imports
no Torch; GPU execution is inference only. See the research `structured/`
directory for derivation, independent review, fixed protocols, actual outcomes
and original unsuccessful execution attempts.
