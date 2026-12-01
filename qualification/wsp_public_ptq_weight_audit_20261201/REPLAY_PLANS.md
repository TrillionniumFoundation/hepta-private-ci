# Fixed public CIFAR-10 replay and restricted AdaRound: source-only plans

Status: DRAFT / NOT_RUN. No CIFAR archive has been downloaded here, no array has
been decoded, and no model, optimizer or new editor has been executed.
These plans do not authorize a provider submission.

## Shared authority and the first weight-only artifact

Author repository: urbste/weight-space-programming-ptq at
6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8, MIT.
The three original public inputs are pinned in PROTOCOL.json. The separate
weight-only study must first retain the four endpoints RTN, P2_STORED, DET_CONV,
and DET_CONV_FC, their protected scales/biases, reconstructed RTN equality and
complete source-native/dequantized words. Its exact residual audit is diagnostic:
failure of an all-h contraction predicate is not a reason to delete a fixed arm.

The five-arm replay will consume those completed endpoint bytes, not regenerate
the deterministic edits or call a writer again. Its FP32 arm uses the original
folded weights. The future input manifest must bind the whole weight-audit archive
and exact member identities; no current completion identity is invented.

## A. One complete fixed five-arm test replay

Order: FP32, RTN, P2_STORED, DET_CONV, DET_CONV_FC.
Each arm consumes exactly the original 10,000 test examples in test_batch order.
There is no validation-set scoring, per-chunk P2 curve, alternate reply, seed,
layer choice, hyperparameter or test-driven arm selection.

Use the exact author quant.py functions conv3x3, relu, maxpool2 and forward_folded,
and the author evaluate.py predict operation order with default batch size 500.
Thus there are 20 top-level forward calls per arm, 100 in total, 50,000 predicted
labels, 400 conv3x3 calls and 100 FC evaluations. This is five measurements of the
same 10,000 examples, not 50,000 independent observations. Preserve each returned
500x10 logits frame immediately, then the final 10,000 predictions per arm.
All model operations and returned-prefix persistence are counted and budgeted.

Extract only the audited source functions after complete source authentication;
do not import a main script that evaluates val/test, sweeps bit widths, loads
other replies or retrains. The data path uses the original _load_batches with
names=["test_batch"], followed by the original normalize. It intentionally
excludes load_raw/load_eval's unnecessary 50,000 training/5,000 validation loads.
MEAN/STD are the original F32 constants. Data order, F32 /255 normalization,
convolution layout, einsum optimize=True, mean reduction and argmax first-index
tie handling remain source-native. Observed NumPy/BLAS/CPU/version identities,
thread settings and input/output shapes must be saved; author hardware word
equivalence is not assumed.

The author forward is NumPy CPU code. Requesting a Kaggle GPU alone does not
accelerate it. Prefer a formal Kaggle CPU session when available; if a GPU session
is allocated for other authorized work, this replay is still CPU arithmetic.
Replacing it with a Torch CUDA forward would be a separate numeric implementation
and is outside this plan.

### Official data identity

The immutable official torchvision source at pytorch/vision
4174d08e42fb04453a373a1208bb086913347adf,
torchvision/datasets/cifar.py (5784 bytes,
0a2d6786e8e9d1e9bc7db0664d0185bc14fb22c6733e8ee6dde750038b6ed835)
declares:
- URL https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz
- published archive MD5 c58f30108f718f92721af3b95e74349a
- test_batch MD5 40351d587109b95175f43aff81a1287e.

Only an explicitly reviewed, bounded anonymous download is proposed; no account,
editor or model API is involved. A transport owner must record whole byte extent
and SHA256, authenticate the published archive MD5, validate the fixed member
path and its MD5 before loading the trusted original pickle, and retain the
download receipt. A pre-known authoritative SHA256/extent has not yet been
obtained; do not fill one by guess or claim MD5 is SHA256. The official URL/MD5
identity is a predeclared input contract, independent of any model result.
The tar must not be generically extracted or allowed to write paths. No dataset
bytes have been requested during this source review.

### Metrics and budget proposal

Store full labels, all 50,000 predictions and logits, exact integer correct counts
over 10,000, per-class counts, and paired disagreement/correction counts relative
to the new same-job FP32 and RTN arms. Rounded percentage display follows the
author format; the integer counts are authoritative. These are descriptive
public-test replication results, not blind validation or new editor success.
Author published percentages are reference claims, not test acceptance targets.
Do not stop after a favorable arm or use accuracy to change any endpoint.

Proposed body ceiling: 480 CPU seconds / 600 wall seconds, one CPU thread pool,
8 GiB AS, 32 MiB output; external whole ceiling 510 CPU / 660 wall, including
authentication, loading, export and cleanup. Anonymous data transfer gets a
separate bounded preparation receipt and cannot silently enlarge model time.
These are pre-execution planning ceilings, not performance measurements or
guaranteed-completion claims. Final provider/image/owner and download caps remain
to be reviewed and frozen. Failure retains completed frames and halts; no smaller
batch, alternate BLAS or rerun under a new identity is planned.

## B. Separate optional 4-bit AdaRound only

This is a new calibrated gradient baseline, never silently added to the five-arm
replay. The source is analysis/ptq_calibrated.py (5264 bytes,
4f0d12a1bfbbac5c109cc08b59402c23ae3d550eeda572cb6a82c5d38451f182).
Importing that module would execute its top-level calibration and all GPTQ /
AdaRound 4-bit and 3-bit runs; doing so is prohibited by this plan.

A narrow adapter would authenticate the complete file, then extract only T,
layer_op, post, float_targets and adaround_layer definitions, keeping their
decorators and source bodies. It would explicitly provide the original globals
and execute the one fixed 4-bit sequential loop. No GPTQ, 3-bit, retraining,
learning-rate selection or new LLM call.

Inputs additionally require the complete original val_idx.npy
(40128 bytes, 5d022908e18a0ded2d83c69668c9801b0b901b91bf5206b6ef16bfefea3ec1d5)
and all five original training batches. Authentication precedes pickle/array
decode. Reproduce train_idx=setdiff1d(arange(50000),val_idx); one
default_rng(0).choice(...,1024,replace=False) selects the calibration examples.
Preserve those exact indices and normalized arrays' identities. Labels/test
correctness do not select calibration or parameters.

One T4 is required; there is no silent CPU fallback. Record actual Torch/CUDA,
NumPy, device and TF32/deterministic settings, then freeze their interpretation.
The original torch.manual_seed(0) is called once. There is one fixed NumPy choice
and 50,000 original torch.randint calls, not "zero RNG". GPTQ has no explicit RNG
call in the original source, but omitting it does not authorize a claim of author
hardware/random-stream bit parity on a different runtime.

For each of five layers, use the original 10,000 iterations, batch size 64,
Adam learning rate 1e-3, lambda .01, warmup 2000, and beta schedule 20 toward 2.
Scales/biases stay fixed to RTN; the only trained variables are the soft-rounding
V values. Targets are original float preactivations on float calibration inputs;
successive layer inputs come from the previously quantized prefix (asymmetric
reconstruction), exactly as the author code. Final threshold is h>=.5, clipped
codes [-7,7]. One endpoint is kept; no best-iteration/test selection.

Declared workload: 50,000 layer forward/backward/Adam steps and 3,200,000 sampled
calibration indices, plus five complete-calibration target layer forwards and
five quantized-prefix layer forwards. These are not 50,000 full-network
forwards. A final single 10,000-test pass is a separate 20 full-network NumPy
forward calls. Preserve per-layer/periodic failure prefixes, endpoint codes,
protected fields, RNG states and synchronized wall/CPU/whole-owner costs.
No active-GPU-kernel-time measurement is claimed unless separately instrumented.

Proposed one-run ceiling: body 1800 CPU / 1800 wall, whole 1860 CPU / 1920 wall,
one T4, host AS 12 GiB and output 64 MiB. This is an unmeasured planning bound,
not an authorized run or a guarantee; the final source/owner must be reviewed
before execution and failure cannot trigger extra iterations or a bigger budget.

## Fair comparison and what this cannot establish

P2 consumes a stored text patch generated under the author's protocol; this work
does not rerun the editor or count its historical inference as free.
Deterministic balancing consumes the same stored float/RTN weights and no images.
AdaRound consumes 1024 actual calibration images, targets, derivatives and
50,000 optimization steps. Their information and compute budgets differ.
Report source-native arithmetic, exact post-audit and test accuracy as separate
evidence layers. A successful public CIFAR replay would not establish universal
all-input improvement, optimal rounding, blind writer capability or Hepta Q/NDU
transfer.
