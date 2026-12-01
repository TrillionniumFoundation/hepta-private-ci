# One fixed, source-native 4-bit AdaRound baseline

Status: **DRAFT, no training, data download, array decode, or provider request**.
This independent study cannot retry or replace the earlier five-arm CIFAR request.
It is not an extra arm inserted into that already frozen study.

## What is being reproduced

The primary implementation is `analysis/ptq_calibrated.py` at
[urbste/weight-space-programming-ptq commit 6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8](https://github.com/urbste/weight-space-programming-ptq/blob/6d5f1385a22b5f61395f4fe7a9d39f48405a6dd8/analysis/ptq_calibrated.py).
Its complete 5,264 bytes and SHA256 are pinned. The MIT license is retained.

The complete module must not be imported: its top level loads CIFAR and weights,
creates calibration tensors, and executes GPTQ/AdaRound at both 4 and 3 bits.
The new source authenticates the complete original files, selects only the
unchanged definitions of T, layer_op, post, float_targets and adaround_layer,
and uses a fixed one-endpoint 4-bit driver. The original quantizer, run(), GPTQ,
3-bit loop, validation evaluator, and script main are not called.

The original stored float32 and RTN4 files are reused. The prior weight-only
study authenticated those bytes and the stored RTN identity; this new baseline
does not regenerate RTN on a new platform. The native author dequantize function
is called once, after all five optimized code arrays have returned.

## Objective and exact source order

The original float preactivation target for each layer is computed on the float
prefix of 1,024 normalized calibration images. The input to an optimized layer
comes from the already quantized preceding layers. This is asymmetric layer
reconstruction, not a whole-network classification loss. No labels enter the
optimization objective.

For a layer, the stored per-output-channel scale is fixed. The original code
forms u=w/scale, floor(u), and a soft-rounding variable V initialized so that
h(V) approximates the fractional part of u. It uses
h(V)=clamp(1.2 sigmoid(V)-0.1,0,1), then clamps floor(u)+h(V) to [-7,7].
Each iteration minimizes its original preactivation MSE plus the original
regularizer with lambda=.01 using default Torch Adam at learning rate .001.
Biases and scales are protected; only V is optimized.

Every layer executes exactly 10,000 iterations with minibatch64. The first
2,000 iterations have zero regularizer. Thereafter the source computes
beta=20+(2-20)*(it-2000)/8000. At it9999 this formula is near2.00225, not an
executed step at exactly2. Final codes use h>=.5 and clipping to [-7,7].
There is no best-iteration selection, line search, validation selection or retry.

The new driver uses the original five-layer order conv1, conv2, conv3, conv4, fc.
It preserves the original target/prefix/post-activation functions. Calling the
restricted driver is not reproducing the author's entire four-run script.

## Data and random-stream scope

The official archive URL and MD5, plus all six train/test member MD5s, are taken
from the pinned torchvision source in INPUT_CONTRACT.DRAFT.json. The complete
archive and each fixed member must be authenticated before pickle decoding;
there is no generic tar extraction. An observed whole SHA256 is additionally
retained. It is not called a separately published authoritative checksum.

The original val_idx.npy is independently whole-pinned. Calibration is exactly
setdiff1d(arange(50000),val_idx), followed by one default_rng(0).choice of1024
indices without replacement. The exact selected indices and normalized F32
calibration arrays must be retained. Training labels are loaded only because
the unchanged data helper returns them; they do not enter the optimizer.

One torch.manual_seed(0) precedes the first AdaRound4 loop. The earlier GPTQ4
branch of the full original script has no explicit RNG call in its audited
source; it is not executed here. This source observation is not a claim that
all possible library versions have identical hidden RNG consumption. Original
GPU/RNG/NumPy hardware parity is not assumed. There are 50,000 actual randint
calls and3,200,000 sampled indices; calling this method deterministic does not
mean it uses zero RNG. No additional seed or calibration subset may be tried.

## Observation wrappers and failure scope

All original author function bodies remain unchanged. Only the isolated
definition namespace receives a Torch facade whose randint and Adam constructor
delegate once to the real operations. A returned optimizer proxy delegates each
zero_grad and step once with the original arguments. No global Torch module,
tensor backward method, numerical operation, parameter update or optimizer
default is patched.

The observer records attempted and returned calls separately. A completed
backward count is inferred from the audited source's backward immediately before
a completed Adam step; it is not represented as an independent autograd hook.
The actual returned minibatch indices are copied, never reconstructed from seed.

A fixed checkpoint follows every1,000 completed steps, including the last step
of each layer:50 checkpoints total. The intended durable sink stores the
disjoint actual index block, V, Adam step/first/second moments, and CPU/CUDA RNG
state. The sink must serialize whole tensor words synchronously before allowing
the next optimizer mutation. These copies and synchronization are extra
observation work inside the study's budget.

Full calibration arrays and endpoint words are retained. Large returned float
targets and quantized-prefix tensors are retained as complete word hashes only,
not misdescribed as saved full arrays. Each target layer identity is emitted
before that layer's following budget check. A failure may leave only previously
acknowledged checkpoints; a hard termination has an unknown unsaved tail.
No optimizer step is replayed to fill it.

The sink, runtime admission and external ordinary GPU owner now have explicit
source-only DRAFT implementations. The author self-audit revision adds owned-child
cleanup and output reserves; none has run or become a dispatchable qualification. Their callbacks are explicit dependencies, and a
successful caller return cannot substitute for later external exit/reap/archive
evidence.

## Workload and cost

On complete training, the source requires:
- 5 full-calibration target layer forwards;
- 50,000 minibatch layer forwards and source-implied backwards;
- 50,000 Adam steps, 50,000 zero_grad calls and 50,000 randint calls;
- 5 full-calibration quantized-prefix layer forwards;
- one final native dequantization.

These are layer calls with different shapes, not50,010 full-network passes.
A separate final test function uses the original NumPy predict/forward order,
20 batches of500, 80 convolution calls and10,000 predictions. It retains all
returned logits, predictions and labels, then reports exact integer counts and
the author's rounded displays. It does not re-evaluate FP32 or the previous four
endpoints. Any later cross-study comparison must disclose runtime differences.

The proposed body ceiling is1800CPU/1800wall seconds and the proposed whole
ceiling1860CPU/1920wall; these include observation and final CPU test costs and
are not speed measurements or guarantees. The output proposal is64MiB.
CUDA needs unlimited inherited address-space RLIMIT under the already observed
worker model; a12GiB host-memory observation ceiling is only a proposal, not a
configured hard cgroup limit. The final image/owner must state actual memory
enforcement rather than relabel a CPU8GiB address-space profile as CUDA-ready.
No active GPU kernel-time measurement is claimed.

## Fair interpretation

AdaRound consumes1,024 real calibration images, float targets, derivatives and
50,000 optimization steps. Stored P2 consumes an already-written author patch;
deterministic balancing consumes stored weights only. Their information and
compute budgets differ. This baseline may illuminate accuracy tradeoffs, but
cannot establish same-compute writer superiority, universal all-input benefit,
optimal rounding, Hepta quality, or NDU improvement. No test percentage is an
acceptance threshold and no result authorizes a second endpoint.
