# Label-only actuator editing on UCI Daily and Sports Activities

Eight new people and 19 activities supplied a second, distinct inertial dataset. The four held-participant pairs cover every one of the 1,824 selected real segments exactly once per model. Each five-second segment used 72 statistics from three accelerometers. A person-held fold had 1,368 training and 456 test segments. There are no teacher event rates. The only external supervision is the activity label. The preregistration specifies every method and the three random codebook seeds.

The directly fitted 5,256 physical actuator parameters map normalized inputs through a sigmoid, the actual two-stage financial event wire and a fixed decoder. A generated reachable class prototype is inverted through the event wire to an actuator target. One ordinary ridge system fits the weights. Its exact objective is latent squared error. End-to-end BP differentiates all 5,256 actuator parameters through the same financial probabilities; the price law remains specified. The nearest-packet classification loss is generally nonlinear. A reachability construction for each class is therefore insufficient for a proof of optimality on the classification objective.

|Method|Held accuracy, random codes|Mean train seconds|Mean cold archive-to-test seconds|Held accuracy, train-feature class prototype|
|---|---:|---:|---:|---:|
|Direct one-hot ridge on input|70.83%|0.0046|1.855|70.83%|
|Analytic inverse and ridge write|69.48%|0.0170|1.883|66.23%|
|Same direct weights with plain latent-code distance|70.36%|0.0018|1.853|68.20%|
|Iterative solve of identical latent objective|69.48%|0.2161|2.078|66.23%|
|End-to-end packet-MSE BP|68.57%|1.6077|3.470|65.79%|
|End-to-end classifier CE BP|71.99%|1.7506|3.613|69.19%|
|Direct initialization, then classifier CE BP|72.61%|1.7334|3.596|71.44%|

All subject-condition estimates in summary.json average the three seed predictions within subject before the cluster bootstrap. Against the strongest random-code classifier the inverse-write point difference was −3.125 percentage points, with eight-subject 95% bootstrap interval [−6.74,+0.46]. The registered one-point tolerance failed. For the train-derived codebook the difference from direct+CE was −5.21 points [−10.14,−0.44]. The original analytic and converged iterative fits agreed on every held decision. Their actuator output discrepancy was at most 1.87e−9. Inverting the reachable codebook reproduced its actuator logits within 3.19e−14. Exact CE and MSE gradients agreed with directional differences to 6.42e−8 and 1.06e−8.

On randomly coded folds, analytic training including code construction and target inversion was 103.27 times faster than zero-start cross-entropy training. Charging the measured 1.819-second raw archive read and feature construction to each arm plus normalization/loading and test inference reduced the ratio to 1.92. Both comparisons are against the measured 240 updates of Adam on one thread of an Intel Xeon Platinum 8573C. Four folds occupied four different logical cores. Ordinary one-hot ridge was faster end to end and had greater held accuracy than the inverse write. The timing does not identify time to equivalent accuracy for the inverse-write method. Exact weight and prediction files have recorded checksums, and the data source plus decoder reproduce the scoring.

From this directory, use the parent har.py, reversible.py, depth.py and rounding.py plus the Lamperti price table at ../../price_table.json. A typical replay uses:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python sport.py prepare dsa.zip run
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python sport.py run run/panels.npz run --price ../../price_table.json --fold 0
```

Repeat the last command for folds 1 to 3, then run summary.py on run. The official data source is https://archive.ics.uci.edu/dataset/256/daily+and+sports+activities (DOI 10.24432/C5C59F).