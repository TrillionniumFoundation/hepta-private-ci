# Fixed author m1 replay, public CRACK500

This experiment replays the public Weights2Fix m1 lowlight submission at author
commit `02ce9b42f194fda3c2d5d889fbd02bcf60b73940`. It does not rerun the author's
agent search or claim a new GPT-designed repair. The author used Claude Opus 5.5.
The ten released edits are fixed before any quality forward in this experiment.
All ten are string edits dispatched to the author's unchanged no-gradient,
forward-blocking sandbox. There is no pruning edit or tracing forward.

## Data and identity

The original dataset author's public Google Drive archive is 1,980,983,618 bytes,
Last-Modified `Mon, 17 Feb 2025 02:58:01 GMT`, with no observed ETag. We retain the
verified original train/val/test list bytes and ordering, and the nested
valcrop.zip/testcrop.zip. The full outer archive was not downloaded or hashed.
Its exact captured suffix, directory records, range lengths, member CRCs,
compressed-member hashes and nested ZIP member hashes bind the extraction.

There are 1,896 train pairs (list only), 348 validation pairs and 1,124 test pairs.
All 2,944 validation/test image and mask members were individually read and
checked for CRC, SHA256 and exact list-to-ZIP name correspondence. No pixels
were decoded for quality during capture. The W2F repository does not itself pin
the original lists or dependency binary versions; this limitation remains even
if measured aggregate accuracy later matches its report.

Capture v2 ended with a confirmed network reset after the three complete lists
and a 16,709,130-byte partial validation ZIP. It remains immutable. Capture v3
reused those exact lists and used fixed 4 MiB HTTP ranges, at most two attempts
per range on definite transport errors only. It actually needed no retries and
completed 46 requests in 244.303 seconds. The older ROG list launch remains
UNKNOWN; it was not resubmitted or relabeled.

## Separate qualification before quality

The first forward phase is `probe.py`, with a separately pinned PROBE_PLAN.json.
It binds the full capture receipt, original public checkpoint, all author source
files, isolated OpenCV wheel files and this experiment's sources. It reads the
first eight validation and first eight test images without decoding their masks.
ZIP imdecode/resize is compared byte-for-byte to the author's imread/resize;
the streamed lowlight transform is compared byte-for-byte to the unchanged
author batch transform, including normalization. Full-list RNG indices and
the exact author's seeds are preserved: validation 0, train 1, test 2.

Exactly ten synthetic all-zero CPU forwards are planned: eight on the original
model (three warmups and five recorded timings), one on a no-op deep copy and
one on the fixed edited model. Each call is durably recorded as STARTED before
invocation and RETURNED afterward. No label-based score is computed. Shape,
finite outputs and no-op F32 output identity are qualification conditions.
Every edit restores the experiment's alarm handler and remaining deadline in
a finally clause because the author's sandbox otherwise cancels SIGALRM.

The probe is one CPU, 2 GiB memory, nice19, CPU soft120/hard130 seconds, wall150
seconds and outer180 seconds. Fresh available RAM must be at least4GiB and
memory full-PSI avg10 at most2%. The plan also reserves4MiB of retained space.
These are upper bounds, not requested run durations. The existing Torch virtual
environment is read only; OpenCV5.1.0.95 is installed in this experiment's
isolated PYTHONPATH after checking its wheel SHA256 and each RECORD hash.

## Complete fixed quality menu

After the unlabelled probe passes, a separate quality plan will bind that receipt
and fix the full execution budget before any real-image forward. The scientific
menu is already fixed here: both complete splits, both clean and lowlight
conditions, original and fixed-edited m1. This is 4*(348+1124)=5,888 real-image
forwards at batch size1. The clean retention measurement is included regardless
of lowlight performance. Resource projections may reject this complete run
before its first real forward; they cannot select conditions by accuracy.

Original-model probabilities are scored at the author's default threshold0.5
and its separately published, already-fixed threshold-tuning result0.95. The
edited model is scored at0.5. The second threshold requires no extra neural
forward. There is no threshold search, label fitting or edit adjustment here.

Preprocessing is exactly 448x448 RGB with OpenCV INTER_LINEAR; masks are
INTER_NEAREST then >127. Normalization uses the author's F32 ImageNet mean/std.
Lowlight applies gamma1.8, brightness0.45, normal noise sigma6, clipping to uint8
and JPEG quality70 with independent RNG [split_seed, full_list_index]. Model
evaluation is CPU F32, eval mode, torch.no_grad, disabled autocast, one thread.
The primary metric is the author's per-image mean Dice, threshold >=, with
both-empty prediction/label assigned Dice1. Global Dice/IoU are separate.

All per-image counts, prediction and logit hashes, started/completed forward
counts, metric means, paired image improvements/declines and actual costs will
be retained. A separate exact-count readback must reconstruct metric aggregates.
Partial execution will be reported as incomplete, not as the complete test.
No quality-based early stop or candidate replacement is permitted.

This is an exposed public benchmark and an author-selected public submission,
not a fresh blind generalization test. Agreement validates this fixed program's
replay; it does not estimate an autonomous agent's probability of discovering it.
The edits add six new stem-bias parameters, so this is not merely overwriting
existing weights. Replay CPU cost is not the author's original search cost or
a same-information gradient-training comparison.

The complete retained scope is capped at384MiB, including the57,722,171-byte
wheel, its173,088,521-byte extraction, data, original failure residue, sources
and results. Data/source/evidence have a128MiB subcap. No full prediction arrays,
new GPU allocation, live model writes or existing-environment installation is
permitted.
