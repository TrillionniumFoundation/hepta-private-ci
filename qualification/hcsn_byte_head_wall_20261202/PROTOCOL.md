# Frozen development replication: byte-head wall-time and complete measured costs

This is a development replication, not a new held-out confirmation. The three
parent models, original task, and test segment were already inspected in the
source study. This protocol is frozen before any new fitted outcome. No change
to the existing 24-hour WSP campaign is authorized or needed by this study.

Revision 2 supersedes local source freeze `045fa621ca473114925765fe5861c1469c8141c9`
before any fit or remote execution. Independent review moved common array
archiving out of the first arm's charged latency and required memory admission
for retained workers. The unexecuted revision remains in Git history.

## Fixed inputs and estimand

- Source: `e14631a1abba66434739007e3de8526462eb7e8f`, particularly
  `qualification/hcsn_boundary_telemetry_20261201/byte_lm/adapter.py`.
- Parents: the native-phase `s512` models for seeds 25013, 25031, 25057.
  Verify their original run-record SHA-256 values before every load.
- Corpus: the exact 1,115,394-byte Tiny Shakespeare file at char-rnn commit
  `6f9487a6fe5b420b7ca9afb0d7c078e37c1d1b4e`; SHA-256
  `86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed`.
- Reuse the original split, 256 disjoint blocks selected with seed 771913,
  8,192 labels, eight training-only whitened principal components plus a bias,
  zero adapter, 9 by 256 free coefficients, and mean cross-entropy plus
  0.01/2 times the squared norm of every coefficient, including the bias.
- No representation, parent weight, target, ridge, rank or learning-rate
  search. All methods receive the same unique labels and features. Different
  repeated visits to those labels are counted; equal information does not mean
  equal sample exposure. Materialize actual training arrays for replay.
- This tests an incremental edit on an already BP-trained parent. Original
  pretraining costs are retained separately. It does not test elimination of
  parent pretraining, WSP discovery, hidden representation learning or circuits.

## Methods and deadlines

MM uses the original curvature-majorization direction from `Objective.major`,
with unit step and the original 9 by 9 solve at every update. Adam uses the
original float64 reverse-mode PyTorch head and learning rate .03. L-BFGS uses
the same analytical objective, maxiter 80, gtol 1e-8, ftol 1e-13, maxcor 10.
No hand-written approximation replaces Adam or the parent forward operation.

Each seed has three methods, two operating modes and three predeclared cases:

| Mode | Equal candidate-time cases | Quality-run limit |
|---|---|---|
| cold process | 5 and 10 seconds from immediately before process launch | 16 seconds |
| resident service | .5 and 2 seconds from before feature extraction | 8 seconds |

Cold time includes interpreter and imports, native library loading, corpus
read/verification, original parent construction/load, feature extraction,
objective construction, optimizer construction and fitting. Resident time
begins with the same parent already loaded, after a method-independent warm-up
of all three numerical backends on fixed synthetic arrays. Resident bootstrap
is measured and retained; it is not erased. The real new-label feature
extraction is inside every resident update window.

Methods are sequential on one CPU thread. Rotate method order by seed, mode
and case; there is no always-first Adam arm. There is one observation per cell,
54 fits in total. These are descriptive paired measurements, not a timing
confidence interval. Record CPU affinity, CPU identity, load averages, wall
and process times, versions and memory. Do not run concurrent fitting jobs.

Before fitting, run the real-parent zero-gradient preflight, warm all numerical
backends, archive each seed's actual training arrays once, and charge this to
common provisioning. No individual arm is charged this research archive.
Let R be 1.25 times the largest preflight peak RSS plus 128 MiB. Admit retained
workers only if MemAvailable exceeds 18R plus 8 GiB. Before each new worker,
require at least R plus 8 GiB available; after its fit require 8 GiB remaining
and zero swapped pages in that worker. Record memory and swap in every cell.
If this conservative plan fails, stop before fitting or preserve the partial
failure; do not treat memory-pressured measurements as a timing advantage.

For a deadline case, preserve the best objective among finite evaluations
completed before its deadline. Log evaluations that complete after the
deadline, and charge their entire cost. An individual numerical call is not
preemptible: actual overshoot is reported, never silently relabelled as an
exact hard budget. If preparation consumes the whole budget, report no fitted
candidate, including the unchanged parent and the exhausted budget. Do not
restart, replace or omit an unsuccessful cell.

For a quality run, MM and Adam may stop when the current training gradient
certifies an objective gap at most .0005:

`gap_upper_bound = ||gradient||_F**2 / (2 * .01) <= .0005`.

The regularized objective is .01-strongly convex. This stopping rule uses only
training data and does not require an oracle L-BFGS solution. MM checks its
analytical gradient; Adam checks the gradient it actually computes by reverse
mode, at the current coefficients before an optimizer step. Initial equality
of these gradients is independently checked. L-BFGS keeps its stronger
original convergence rule, rather than being deliberately weakened. Reaching
the certificate does not imply a test-quality or speed pass. Deadline stops
and unavailable certificates remain explicit.

## Sealing, original quality gate and measured downstream costs

Seal every candidate for one seed, with source/protocol/input/parameter
digests, before reading that seed's dev or test labels for scoring. The
complete run order and protocol are fixed for all seeds and are not adapted
after scoring an earlier seed. Every original test target is scored once per
candidate, using the original 32-token/16-stride evaluation. Preserve the
unchanged parent result alongside each edit.

The original joint gate is retained: regularized training objective no more
than .0005 nats above that seed/mode's quality-run L-BFGS solution; absolute
test BPC difference at most .01; and strictly lower measured optimizer wall
time. Report each component separately. If the strong reference fails, the
comparison is unknown, not passed. Additionally report end-to-end cost
comparisons using all measured components; a hot-fit gate does not establish
an end-to-end gate. Validation and test never select a new hyperparameter or
alter fitting. These previously exposed segments remain development data.

After sealing, score in the retained fit process so both cold and resident
pipelines have directly measured held-scoring costs. Waiting for the seal is
reported separately and excluded from service latency, since it is research
orchestration, not computation. Save and hash the adapter, then start a fresh
independent process that reloads the original parent and adapter and predicts
a fixed training-prefix probe. Compare its logits with the sealed producer's
logits; cold recovery/next-use cost is separately measured and also included
in the conservative complete measured pipeline total.

Report parent loading, feature preparation, optimization, certificate/final
checks, held evaluation, serialization, cold replay, and complete measured
pipeline time. Held evaluation measures same-corpus preservation only. Unseen
domains, sequential edits, reward validation, distributed transfer, energy and
discovery costs are unknown, not zero. Download/transfer and one-time native
kernel compilation are separately timed provisioning costs, not silently
charged repeatedly or omitted from the ledger.

## Failure policy and provenance

No hidden retries. A crash, unavailable dependency, hash mismatch, numerical
failure, reference failure, deadline overrun or replay mismatch is retained.
A corrected implementation requires a new source freeze and an explicit
supersession note; old logs remain. Do not lower any original quality gate.
Successful execution of a numerical comparison is not a claim that direct
editing wins. A measured negative result is a valid completed outcome.

Freeze the protocol and implementation hashes before fitting. Publish the
actual protocol, source, environment, input hashes, all candidates, traces,
per-cell raw measurements, sealing records and a machine-readable analysis.
Do not export unrelated host configuration or credentials.
