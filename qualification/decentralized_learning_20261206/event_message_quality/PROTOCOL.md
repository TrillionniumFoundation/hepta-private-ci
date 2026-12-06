# Event-message timing, deployment precision, and actual task quality

## Question and evidence boundary

The earlier late-message probe showed a causal counterexample: stride-8 messages
can make a late source value invisible to the sink. Adding a marker-triggered
message made the FP32 sink state respond, but did not establish prediction
accuracy and some responses were smaller than one Q24 quantum. This follow-up
tests actual held-out task error after deployment-matched head calibration.

The experiment keeps the original pinned HCSN recurrence, eight cells, 28 state
coordinates per cell, fixed two source-to-sink edges, and 40 simulation steps.
It learns a **finite causal message-timing policy**, not a new graph, a language
representation, or a foundation model. It is a NumPy simulation, not native
distributed execution, WAN performance, authorized user training, or PoUW.

Before any fit: publish this protocol, both source modules, the meaningful
boundary tests, and PARENT.json; verify their Git blob identities. Then run one
fit phase with all predeclared candidates. Publish every candidate, development
dataset, selection decision, source manifest, failure, and execution receipt.
Only after independently verifying that publication may a separate process
generate the fresh datasets and run the evaluation phase. No fresh row may
change a policy, head, normalizer, split, or subsequent fresh dataset.

## Fixed parents and costs

Parent source commit: 4b5dc247e6e5eebe2e39fb84a876ed8f48a21012.
Parent fit publication: 5b6aec2971b1a75e3132296e32867f23453e79c4.
Use all six template seeds 65201,65203,65209,65311,65317,65323.
For each use the exact cached `frozen` parameters and the exact cached
`program16_11` parameters. The program index was already explicitly used by the
prior late-message probe; it is frozen here for every seed, not selected using
the new development or fresh samples. Verify the complete parent candidate
manifest, parent archive, source manifest and all seven upstream source files.

No hidden parameter changes, hidden BP/adjoint calls, FP64 network forward,
external teacher call, or GPU use is permitted. The parent search is not free:
its original 102 backward calls, 474 FP64 forwards, 324 FP32 forwards, 468 head
fits, reference checks, and 65.127324447-second outer process remain inherited
costs. This follow-up reports its incremental cost separately. It does not
establish an end-to-end training speedup over BP.

## Tasks and data

Both source values are independently sampled, rounded to FP32 before delivery,
and delivered with a source-local nonzero marker. The sink receives only the
existing query channel, from step 30 onward, selecting source A or source B.
Targets are the exact values actually delivered to the respective source,
represented in FP64 for squared-error reporting. Queries are exactly balanced
and shuffled. Each arm uses identical examples for a template and split.

Development has 256 training and 256 validation examples per template. For both,
source onsets are independently uniform integers 0..35, pulse lengths uniform
integers 2..5 and clipped at the 40-step end, and values uniform [-1,1].
Training seeds in template order are 317201,317203,317209,317311,317317,317323;
validation seeds are 327201,327203,327209,327311,327317,327323.

Fresh datasets each contain 1,024 examples per template:

| Distribution | Seeds in template order | Onsets, widths, amplitude |
|---|---|---|
| wide | 337201,337203,337209,337311,337317,337323 | Same generating law as development |
| late | 347201,347203,347209,347311,347317,347323 | A onset 35..36; B onset 16..18; widths 2..3; values [-1.5,1.5] |

The late distribution tests the already identified weakness and amplitude shift;
it is not an independently discovered hypothesis. Its fresh random values and
examples remain sealed until fit publication. Six template seeds, not the many
examples sharing a template, are the replication units.

## Seven policies and two deployment precisions

All policies send the current three-coordinate source summary before the step
update. Local self-feedback remains current. The sink reduction order matches
the previous engine. Only the two cross-cell summaries use the held cache.

1. `dense`: both sources refresh at every step (80 packets, 960 payload bytes).
2. `periodic8`: refresh at t=0,8,16,24,32 (10 packets, 120 payload bytes).
3. `rise1`,`rise2`,`rise3`,`rise4`: periodic8 plus at most one extra message per
   source. Detect the first rising marker using only observations up to t-1;
   schedule its refresh d-1 steps later. Thus d=1 sends at onset+1, after the
   source has incorporated the onset observation. A scheduled refresh coinciding
   with a periodic refresh counts once. Events past the deadline are not sent.
4. `fall1`: periodic8 plus at most one refresh per source after the first
   observed falling edge, also using only observations up to t-1.

No marker content, query, target, future onset/width, or future sender state is
available to the event gate. The gate sees the local marker history and current
simulation time. All five event candidates have at most 12 packets = 144 bytes
of logical cross-cell payload per episode. Timing conveys information; it is
part of the declared protocol, not a free uncounted data channel in an entropy
claim. Packet counts and actual send masks are saved for every sample.

Two precisions are each calibrated and evaluated independently:

- `fp32`: three FP32 coordinates per packet.
- `q24_message`: round each already-FP32 coordinate to signed i32 Q24 using
  nearest ties away from zero, reject overflow rather than saturate, then decode
  into FP32 for the original recurrence. Other computation remains FP32. This is
  an explicit message-codec simulation, not a claim that the full native Q24
  Neuron or HIA backend has been executed.

Both use 12-byte logical payload packets. Real serialization, timestamps,
headers, cryptography, synchronization, retransmission, and WAN costs are not
measured. Reports may show clearly labelled hypothetical header sensitivity,
but may not call those numbers measured network traffic or latency.

## Matched head calibration and selection

For each of 12 parent configurations, run its dense FP32 training forward first.
Compute one query-conditional FP32 center/scale from those training features,
using the existing normalizer and minimum scale 1e-6. Freeze this same
normalizer for all seven policies and both message precisions of that parent.
Reuse that first forward for the dense FP32 candidate; no uncounted forward.

For every candidate construct the eight-column design in FP32, then cast the
training design to FP64 for the original augmented SVD Ridge solve. Preserve
RIDGE=1e-6, penalized slopes and unpenalized per-query intercepts. Cast the solved
weights to FP32 before validation. Save both precisions, designs, features,
predictions, targets, sender masks, hidden parameters and invariants. No model
is omitted after an unattractive validation score.

There are exactly 12 parents x 7 policies x 2 precisions = 168 head fits,
336 FP32 forwards and 86,016 development episode forwards. The normalizer
forward is included in that total. Selection is separate for each parent and
precision. Begin with periodic8. In the fixed order rise1,rise2,rise3,rise4,fall1,
allow a candidate only if validation B MSE <= periodic8 B MSE + 0.005, and
replace the current selection only for a strictly smaller combined MSE. Ties
retain the earlier candidate. Dense is a quality reference, never a candidate
inside the 144-byte budget. Record all 24 final selections and every rejection.

## Fresh evaluation and a falsifiable acceptance gate

For each parent, precision and fresh distribution evaluate exactly three arms:
matched dense head, matched periodic8 head, and the frozen selected policy/head.
This is 144 evaluation rows, 144 forwards, 147,456 episode forwards and zero
head fits. A selected periodic8 duplicates that control by design; preserve the
duplicate evidence rather than deleting the failed selection case.

Report all paired template results, A/B/combined MSE, actual packet counts,
maximum mass error, minimum state and codec error. A limited positive result
requires all of the following, separately for each precision and parent family:
selected mean MSE strictly improves over periodic8 in both fresh distributions;
no template's B error exceeds its periodic8 control by more than 0.005; all
selected episodes use <=144 payload bytes. Closing a stronger 'retains dense
task quality' claim additionally requires every template's A and B MSE to be
within +0.005 of dense on both distributions. Report a separate absolute-quality
gate of MSE <=0.05 for each branch and template; a small relative improvement
over a poor model must not be described as solved task performance.

No output should claim topology emergence, foundation-model learning, or complete
BP replacement from this finite timing-policy selection. Failure is a useful
result: it distinguishes merely delivering a causal perturbation from preserving
task information in the original nonlinear summaries, precision, and readout.

## Execution discipline

Use OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1, MKL_NUM_THREADS=1 and
NUMEXPR_NUM_THREADS=1. The outer launcher records complete command, exact source
commit, exit code, stdout/stderr, wall/user/system time and peak RSS. Inner
timers are nested and must not be added to outer time. Retain original partial
attempts; corrections need a new source publication and attempt. Successful fit
produces a checksummed closure manifest, verified before fresh generation and
again after evaluation. No rerun or reselection until a favourable result.
