# Compile the existing analytic belief input without changing continuation timing

## What is new

The original fit53 Renewal checkpoint already computes the relevant own-law
probability before its learned head. Reconstructing all 59,256 retained states
from the checkpoint, public schedule and completed observation history confirms
that `X85[83]` is the deadline probability of the strict positive event. The
reconstructed H49 matches every saved word. Source probability and the saved
reference posterior differ by at most 3.330669074e-16 and have identical signs
relative to one half on this disclosed dataset.

The scalar is then passed through `H=tanh(W1 X+b1)` and
`belief=sigmoid(B49 dot H)`. Thus the learned terminal readout can discard a
direction that the existing analytic path already supplies. There are 6,084
retained states with opposite source-probability and learned-logit signs, both
separated from their boundary by more than 2^-20.

This result is conditional on the declared Renewal table model and task. The
complete future *public schedule* is an input in this task; the program does not
read a future realized packet or label. It is not a claim that future market
drives or the true market law are known.

The earlier 160-world SIGN ablation already showed the value of correcting a
terminal direction while retaining confidence. Repeating that counterfactual
would not establish a new repair. This directory adds three different pieces:

1. A source trace from the real checkpoint and legal prediction inputs, without
   using the reference posterior to construct a deployment feature.
2. An exact protected-span obstruction to implementing the full sign correction
   with a B49-only edit under a fixed H49 representation.
3. An executed Rust interval forecaster and terminal-channel permutation program,
   plus a serialized alternative affine probability head. Their expanded
   architecture and control scope are explicit.

## Fixed B49 cannot satisfy this exact preservation contract

To change only the terminal sign while retaining confidence, the desired logit
is `sign(p-1/2) * abs(old_logit)` where the source probability has a strict sign.
On a state whose old sign is already correct, exact confidence preservation
requires `H dot delta_B = 0`: sigmoid is injective and the logit sign is fixed.

From the 53,172 eligible correct-sign states, deterministic pivoted QR selects
49 rows. QR is only a row-selection procedure. After converting the original
binary64 words to dyadic integers, an exact Bareiss determinant is nonzero.
These protected rows span all 49 B49 coordinates, so `delta_B=0` is forced.
One additional wrong-sign, nonzero-logit state requires a nonzero change and
contradicts that result.

An independent verifier reloads the original rows and uses modular elimination,
without QR or Bareiss. The determinant modulo the prime 2,147,483,647 is
1,723,215,899, proving full rank independently. It verifies the contradicting
state's exact dyadic logit as well. This proves impossibility of the stated
*exact* protected-confidence target for B49-only editing at any radius. It does
not exclude approximate preservation, a different state subset, H/body edits,
or an expanded readout.

## Native sign program

`native_belief.rs` receives only stored positive transition/decoder parameters,
the public schedule, the initial prior, completed observations and the original
six learned scores. It performs interval propagation with outward binary64
rounding, includes Bayes normalization for completed observations only, and
integrates the remaining public schedule to the deadline. The input format
contains neither the saved graph posterior nor an evaluator label.

For an interval `[p_lo,p_hi]`, the program applies one of two fixed 2-by-2
permutation matrices to the terminal channels:

| Condition | Terminal operation |
|---|---|
| `p_lo > 1/2`, old SUBMIT_0 score is larger | Swap SUBMIT_0 and SUBMIT_1 |
| `p_hi < 1/2`, old SUBMIT_1 score is larger | Swap SUBMIT_0 and SUBMIT_1 |
| Otherwise, including an uncertain sign | Keep the original words |

The implementation swaps the original score words directly. It does not
re-encode a probability through `1-b`, sigmoid or an arithmetic matrix blend.
STOP and all three continuation scores are bitwise protected. Signed zeros and
terminal ties are also preserved.

This is an explicit native control program with fixed permutation weights and a
supplied-model interval computation. It is an expanded inference component,
not an edit to the original B49 sigmoid head and not an already integrated
HeptaRuntime backend. The full serialized program checkpoint keeps the complete
base model unchanged and declares that distinction in its schema.

The standalone reader is a research prototype. It bounds the input and accepts
finite nonnegative parameter points, but it does not establish a strict simplex
or normalization contract for arbitrary supplied priors and transition tables;
malformed shapes can trigger assertions. Production integration requires typed
model-law admission and parser/error contracts. Its probability interval covers
numerical evaluation of the fixed supplied law, not uncertainty in that law's
estimated transitions or observation likelihoods.

### Noninferiority theorem

Assume that the interval contains the terminal-event probability under the law
being evaluated. Swapping the terminal pair preserves its maximum score. STOP
and continuation scores remain identical, so the original continuation choice
and termination time are unchanged, including ties with a continuation action.
At a changed terminal action, the chosen submission changes from the lower
expected reward to the higher expected reward. At an uncertain sign, nothing
changes.

On a finite nonnegative DAG, these statements imply `V_new(s) >= V_keep(s)` at
every state by backward induction. Equivalently, the initial gain is the original
terminal occupancy weighted by the terminal reward improvements. The prototype
checks that identity with exact Fraction arithmetic. Strict gain requires a
positive-occupancy wrong terminal decision whose sign the interval resolves.

The theorem is conditional on the probability enclosure. An interval enclosing
the checkpoint's own law is not an uncertainty set for an unknown real market.

## An actual affine probability-head compilation

The second complete program checkpoint appends the already available source
probability to the readout interface and uses terminal weights

`[[-2, 1], [2, -1]]` on `[p_source, 1]`.

It produces direct terminal values `[1-2*p_source, 2*p_source-1]`, with the
original Q147 path and model body preserved. The output is a probability/value
head, not a logit for the old sigmoid. This is an architecture and edit-domain
change. Feeding a probability directly into the original sigmoid would be a
semantic error.

The weights are compiled analytically and the complete checkpoint is saved and
reloaded. Its outputs match the direct source-probability no-edit control word
for word. Compilation adds no predictive information relative to that control.
Unlike the sign program, it can change terminal confidence, continuation choices,
costs and stopping time. The observed failures below make that distinction
consequential.

## Disclosed-data comparison

All 128 worlds are the already revealed confirmation data from the preceding
failed Q147 repair. They are now diagnostic data. No new random worlds or
training steps occur here, and no independent quality or production-adoption
claim is made.

| Program/control | IID mean gain | IID wins / ties / losses | OOD mean gain | OOD wins / ties / losses |
|---|---:|---:|---:|---:|
| KEEP | 0 | 0 / 64 / 0 | 0 | 0 / 64 / 0 |
| Native interval SIGN | +0.0007690029 | 11 / 53 / 0 | +0.0506858304 | 21 / 43 / 0 |
| Reference-posterior SIGN counterfactual | +0.0007690029 | 11 / 53 / 0 | +0.0506858304 | 21 / 43 / 0 |
| Compiled probability head | +0.0059549512 | 15 / 38 / 11 | +0.0520467612 | 22 / 38 / 4 |
| Direct source-probability no-edit control | +0.0059549512 | 15 / 38 / 11 | +0.0520467612 | 22 / 38 / 4 |
| Reference-posterior FULL counterfactual | +0.0059549512 | 15 / 38 / 11 | +0.0520467612 | 22 / 38 / 4 |
| Constant STOP | -0.2158785914 | 3 / 0 / 61 | -0.1104765711 | 21 / 0 / 43 |
| Constant SUBMIT_0 | -0.2094862417 | 8 / 0 / 56 | -0.1223620269 | 5 / 37 / 22 |
| Constant SUBMIT_1 | -0.2222709412 | 8 / 1 / 55 | -0.0985911154 | 21 / 12 / 31 |

The native sign program is noninferior at all 59,256 states, preserves every
continuation decision and stopping event, and matches the old SIGN
counterfactual's complete score words. Both the reconstructed source probability
and saved reference posterior fall inside every native interval. The largest
interval width is 2.128297538e-13; this retained dataset has no ambiguous rows.
The explicit ambiguous-sign unit test exercises KEEP fallback.

The full probability head has a worst OOD decline of -0.2037621884 despite a
positive mean. Thus replacing an approximate belief with an analytic one is
insufficient if it also changes the relationship between terminal confidence and
continuation Q. The sign-only proof avoids that failure by protecting the
stopping boundary.

These supplied-model utility changes are not financial returns. The historical
Q147 gradient and direct-edit comparisons remain separate, with their original
failed gates. This new scope has not been compared against equal-compute
retraining of an equally expressive architecture; no such superiority is claimed.

## Execution, formatting and reproducibility

Source reconstruction performs 128 hidden forwards over 59,256 states and 20,674
physical-feature calls, costing 11.753001 CPU seconds. The Rust kernel processes
135,083,916 interval dot-product terms over those 20,674 physical keys in 0.843055
CPU seconds. Three focused controls pass: score-word protection, uncertain/tied
KEEP behavior, and conditioning only on completed observations. The complete
nine-arm diagnostic uses 1,152 exact policy-value passes and 3.232316 CPU seconds.
These are distinct measured stages, not an equal-budget training comparison.

The first local compiler attempt lacked the standard-library target and failed
with E0463. The official Rust 1.96.0 standard-library archive was then obtained
using the existing official channel manifest and its SHA-256 was verified before
isolated extraction. Compilation, three tests and the full input execution pass
with that toolchain. The prototype has not been qualified against a production
hardware kernel or a different Rust build configuration.

The first `just fmt` attempt could not find `just` on PATH. After locating the
existing task tool and materializing the repository's pinned formatter scripts,
`just fmt` ran successfully from `codex-rs` with exit code 0. The new native source
was unchanged; the earlier sparse DAG guard received formatting only. No tests
were repeated after that final formatter run.

Run `extract_source.py ORIGINAL CANDIDATES CONFIRMATION OUTPUT`, compile and run
`native_belief.rs OUTPUT/NATIVE_INPUT.private.bin OUTPUT/NATIVE_OUTPUT.private.bin`,
then run `verify_protection.py CANDIDATES CONFIRMATION OUTPUT` and
`diagnose_programs.py CANDIDATES CONFIRMATION OUTPUT`. Private inputs, reconstructed
X85, program checkpoints, original-order output, exact proofs and full per-world
comparisons are retained in a separate evidence package. This directory contains
source, protocols, aggregate results and hashes.
