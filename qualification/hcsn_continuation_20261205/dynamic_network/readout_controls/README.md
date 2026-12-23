# Head controls reveal a conditioning confound in the primary comparison

The fixed primary ridge penalty did not provide a strong frozen-representation
baseline for this task. Allowing the predeclared validation grid to include zero
penalty changes the mean frozen-HCSN test MSE from 0.260984 to **0.000013090**.
The same head procedure on the primary selected trained hidden representation
gives **0.000041909**, which is worse on all three original test splits.

This is a post-primary control prompted by the independent runner review, after
partial primary scores were visible. The [protocol](PROTOCOL.md) was written
before these fits. All nine supplementary candidates were fitted with training
data, selected with validation, serialized and sealed before their single new
test forward. The original test populations had already been observed; these
results are not presented as a fresh independent cohort.

## Results

| Model seed | Frozen head Adam | Frozen hidden, selected ridge | Trained hidden, selected ridge |
|---|---:|---:|---:|
| 65201 | 0.25448952 | 0.0000086189 | 0.0000345264 |
| 65203 | 0.26103160 | 0.0000290554 | 0.0000611243 |
| 65209 | 0.25684301 | 0.0000015956 | 0.0000300766 |
| Mean | 0.25745471 | 0.0000130900 | 0.0000419091 |

All six selected ridge heads use lambda=0 from the fixed grid
[0,1e-5,1e-3,.01,1]. Frozen-head Adam starts at exactly the original .01 ridge
solution, optimizes the same unregularized half-mean-square objective as primary
Adam for 80 steps, and is selected at epochs 10/80/80. It does not approach the
least-squares result in this budget. Initial feature extraction exactly reproduces
the three original frozen ridge heads.

The complete selection grids, coefficients, original-primary cached comparison,
test predictions and costs are in [control_run](control_run/). The primary
trained-HCSN mean MSE was 0.231737 under joint hidden/head Adam. That difference
from the original fixed ridge baseline cannot be interpreted as proof that
training created task information absent from the original representation.

## Conditioning and scientific interpretation

The selected unregularized training designs have rank 25 at the recorded
numerical cutoff, but are ill-conditioned:

| Model seed | Frozen design condition | Largest frozen coefficient | Largest trained-hidden coefficient |
|---|---:|---:|---:|
| 65201 | 3.84e8 | 401,368 | 195,607 |
| 65203 | 1.16e8 | 274,277 | 173,520 |
| 65209 | 1.26e8 | 67,760 | 39,739 |

These observations support a readout-scale/conditioning explanation for much of
the weak primary fit. They do not establish a stable low-precision deployment:
small feature or weight errors can be amplified by the large coefficients. The
separate `deployment_precision/` protocol freezes these candidates and tests
head-only quantization, true FP32 recurrence, and new synthetic ID/OOD episodes.

The head-family comparison equalizes the final ridge grid, objective, labels
and selection rule. The trained hidden representation still used more training
and prior validation-based epoch selection; total budgets are not equal. The
result is specific to the fixed 80-step optimization and synthetic task. It
does not establish a general inferiority of backpropagation or full multimodal
learning, and it does not compare financial rewards fairly against every
generic-feature alternative without their own equivalent head controls.

## Costs and replay

The fit phase took 5.6682 seconds after imports, including frozen and trained
feature extraction, all head fits/selection and serialization. Evaluation took
7.7903 seconds after imports, including nine full-model test forwards and
evidence writes. Feature caches are shared within a fit; their cost is recorded
once. These observations are not total project or language-model search costs.

Use fresh directories; the fit phase and exclusive test marker reject reuse:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualification/hcsn_continuation_20261205/dynamic_network/readout_controls/run.py fit \
  --primary qualification/hcsn_continuation_20261205/dynamic_network/task_run \
  --output /tmp/hepta_head_control_replay
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualification/hcsn_continuation_20261205/dynamic_network/readout_controls/run.py evaluate \
  --primary qualification/hcsn_continuation_20261205/dynamic_network/task_run \
  --output /tmp/hepta_head_control_replay
```
