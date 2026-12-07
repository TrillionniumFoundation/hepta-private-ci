# HCSN clock/readout repair: retained failures and mechanism results

Base: `7670d999169f3fc4e63feef9d5a5d872496e5053`. The original sealed
`evaluate_raw_norm.py` was run unchanged: 2 fresh populations, 6 hidden seeds,
9 arms, 7 conditions and 6 heads; 756 encoder calls and 4536 head rows in
330.54 seconds. There was no fitting or post-test selection.

## 1. A cap of 1000 fails the task-retention objective

| Condition | HCSN cap 1000 MSE | HCSN prior ridge MSE | Generic polynomial cap 1000 | Generic polynomial prior ridge |
|---|---:|---:|---:|---:|
| ID | 0.146109 | 0.021731 | 0.166241 | 0.002012 |
| Amplitude | 0.329202 | 0.053322 | 0.373405 | 0.005371 |
| Timing | 0.154127 | 0.055734 | 0.170839 | 0.017036 |
| Distractor | 0.149635 | 0.043835 | 0.166837 | 0.005962 |
| Half step | 0.145894 | 0.022870 | 0.166181 | 0.002915 |
| Quarter step | 0.146952 | 0.029443 | 0.166224 | 0.003013 |
| Eighth step | 0.148012 | 0.041754 | 0.166255 | 0.014715 |

The cap controls raw-coordinate gain but removes useful discriminative
directions. It cannot be promoted as an accuracy-preserving repair. All nine
arms and all finite/unconstrained/prior heads remain in `evidence/raw_norm`.
The unconstrained head is still diagnostic and was not reselected.

## 2. Higher precision in the head alone is insufficient

All 4536 recorded MSEs were reconstructed exactly. Re-evaluating the same
stored features and heads with FP64 normalization/accumulation changed HCSN
prior-ridge ID MSE from 0.0217306913 to 0.0217307100, and eighth-step MSE
from 0.0417541960 to 0.0417542618. It removed most head-operation error but
did not remove errors already present in the internal features.

For the generic-polynomial prior head, maximum arithmetic error against the
FP64 affine map reached approximately 2.39e-4; stable accumulation reduced
it to FP32 output-rounding scale, approximately 6e-8. The explicit bounds
had no numerical violations in 4536 head rows and 1944 mesh-pair rows.
These are checked finite-operation bounds, not interval-arithmetic proofs.

## 3. Real internal meshes reveal a first-order error mechanism

FP64 replay of the old integrator, using promoted frozen table/parameter
bytes, was compared at common physical times. The diagnostic used previously
seen population 870701, indices 0/17/511 and seeds 860201/860239. All nine
arms and three adjacent mesh pairs were included; this is development data.
HCSN final mean feature differences were 0.00282012, 0.00150132 and
0.000775505. The local-defect/state-propagation inequality held numerically
for every trajectory, but its accumulated upper bounds were loose. Probability
mass error was at most 3.11e-15. No external packet adapter was involved.

## 4. Positive midpoint integration reduces internal clock error

`midpoint.py` changes the internal integrator: symmetric refractory release,
an absorbing active-law semigroup evaluated by positive uniformization, and
a half-time feedback predictor. It retains the physical 0.05 refractory
duration and frozen force/reward/recurrent parameters. The tanh control gets
the corresponding exponential-midpoint update. Both compared profiles use
FP64 dynamics; this is not an FP32 result or a new learned network.

Mean feature difference between internal dt=0.00625 and 0.003125, over the
same six diagnostic episodes:

| Arm | Original FP64 integrator | New midpoint FP64 integrator |
|---|---:|---:|
| HCSN | 7.75505e-4 | 6.558e-7 |
| Financial polynomial | 5.18850e-4 | 5.966e-7 |
| Generic financial | 1.32909e-3 | 6.9e-9 |
| Generic polynomial | 3.29448e-4 | 1.9e-9 |
| Affine financial | 1.64019e-3 | 1.392e-7 |
| Affine polynomial | 8.70499e-4 | 3.41e-8 |
| Quadratic financial | 1.98385e-3 | 5.0871e-6 |
| Quadratic polynomial | 1.53790e-3 | 4.9214e-6 |
| Tanh | 1.05377e-3 | 2.46895e-5 |

Across the four meshes, the new feature differences decrease by approximately
a factor of four per refinement. HCSN values are 1.04958e-5, 2.6234e-6 and
6.558e-7. This supports the proposed second-order mechanism on these episodes;
it does not prove convergence for every delayed nonlinear trajectory.

The frozen HCSN old head's corresponding final pair output difference fell
from 0.0218709 to 0.0017861. However, the frozen quadratic heads had *larger*
coarse-mesh output differences under the new method. Their failures remain
recorded. Frozen old heads are not automatically calibrated to a new solver.
No new-method task-accuracy claim follows from this diagnostic.

Mass error across both profiles was at most 9.66e-15. Independent dense
27-state matrix-exponential checks and all-arm state-domain tests passed.
The new method used about 1.0–2.6 times the original wall time in this tiny
batch diagnostic, depending on arm. Equal mesh size is not equal compute.

## Reproduction and evidence

The evidence manifest records stored and uncompressed-source SHA256 hashes.
Long JSON evidence is losslessly gzip-compressed; all original arrays and
per-row failures are retained. Decompress `*.json.gz` into a temporary copy
before passing a result directory to `audit_readout.py` or `probe_mesh.py`.
`START.json` records the original command source and environment versions.

The verification command is `python -m unittest discover -s
qualification/hcsn_continuation_20261207/clock_sensitivity -p 'test_*.py' -v`.
Run numerical scripts with OPENBLAS_NUM_THREADS, OMP_NUM_THREADS,
MKL_NUM_THREADS and NUMEXPR_NUM_THREADS all set to 1. Five mechanism tests
passed in the recorded environment. `just fmt` could not yet run because
`just` is unavailable; no Rust source was changed.

`MIDPOINT_PROTOCOL.md` separates development evidence from the reserved new
training, validation and untouched confirmation populations. Accuracy,
retention, internal-clock error and matched compute must all be assessed
before promoting the new method. This stage establishes a working numerical
repair candidate, not a positive end-to-end qualification.
