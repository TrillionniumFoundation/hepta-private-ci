# Next online head owner: clock and uniform-drift design V1

Status: prospective design only, outside all frozen experiment source trees.
No new model, numeric control, state transition, source grant or risk action.

## 1. Remaining interface

The native gain extractor binds actual HMCELL3 tensors, coefficients, anchor
and the complete registered route profile. A new editable owner must bind that
result to the actual artifact executed, retain the actual old version, and
publish once. An external success boolean alone is not an adoption ticket.

The owner, global claims/exposures, authority registries and risk process
continue across edits. The external-query anchor remains its actual earlier
readout, with that origin retained in source lineage. Recomputing the anchor
under a new head would change another part of the full map and is not covered.

Synthetic head-word candidates are legitimate finite version controls but are
not learned weights. If the existing native QR head-edit compiler is used as a
proposal generator, its target source and every hidden/readout/solve/quantize
call need a separately frozen cost budget. No fitting or utility claim follows
from the adoption gate alone.

## 2. One unambiguous actual execution clock

At prestate clock t, x^t is the published state and theta_t is its active full
map. stage compares the complete candidate to theta_t, never only to pending.

advance selects the complete old theta_(t-p), with0<=p<=min(t,P), and independent
value/feature/Memory coordinate ages <=min(t,D). Both Cell updates use the same
immutable prestate materializations and actual Memory readout under that map.
The future pending artifact cannot be dispatched under this convention.

Only one successful publication assigns x^(t+1), clock t+1, and theta_(t+1)
equal to the valid pending candidate or theta_t when no adoption is pending.
A new Memory execution identity is a materialization, not a parameter edit.
Actual old maps and parameter clocks are retained through P.

A failure before publication preserves the old state, clock, maps, pending,
history and latest records. Unknown completion poisons the owner and cannot
be retried. A post-publication failure preserves the new state/map/clock and
poisons; it cannot undo an actual publication. A numerical candidate refusal
preserves an existing valid pending candidate.

## 3. Whole-map drift from actual head words

Fix first-layer tensors, outer encoder, anchor, coefficients, supports, features,
temperature and lambda=1/4. The actual same-input native head bound includes
the head bias row:

    B_i =4096 sum_h |Delta B_hi|,
    U_i <=min(2,B_i/Q),
    sup_(v,f,m)||F_candidate-F_active||_infinity <=3 max_i U_i/256.

This is complete-map drift, not fixed-point drift. The latter adds a factor
1/(1-kappa). A small observed query difference or a pending-relative edit
distance is not a substitute for the same-input uniform bound.

Use the exact U fixture frozen in the eight extractor controls: eight inputs,
one hidden unit selecting coordinate one with word4096, four output words
[head0,-4096,2048,-2048], and all biases zero. The proposed endpoints change
only head0 from4090 to4093 to4096. All endpoints must pass actual native
gain/noise/matrix checks.

For a prospective delta=200/Q, +3 words give a sufficient drift144/Q and are
admissible. The aggregate+6 words give288/Q and must refuse relative to the
original active4090, retaining pending4093. Repeated active or proved zero
selected-function changes are aliases: they cannot create a generation or
discard pending. Unsupported encoder/first-layer changes refuse the head-only
bound instead of falling back to a point comparison.

## 4. A minimal new actual-old-map sequence

One potential new control uses four two-Cell transitions, H=2,D=2,P=1:

- Obtain one actual external-query anchor under theta_0=4090 and publish the
  honest cold center with no fabricated latest-update records.
- Execute transition0 with theta_0. At clock1, stage4093 against active4090,
  then require aggregate4096 refusal with pending4093 preserved.
- Execute transition1 under theta_1=4090. Its publication adopts theta_2=4093.
- Execute transition2 with parameter age1, meaning actual theta_1=4090 despite
  active4093. Preserve that real old-artifact request and result.
- Execute transition3 with age0, now actually reading the4093 artifact.

This is one anchor plus four real feedback predictions and eight host pairs.
Candidate decode/gain/drift calls are additional real work to freeze separately.
The exact age vectors, source permits, compiled backend/JSON operation, origins,
full logits, PIDs, call prefixes and failure controls are not yet frozen.
This note is not permission to launch the proposed sequence or a claim that
the editable owner exists.

## 5. Tracking and diagnostics

The existing dynamic-map theorem applies only after its coverage, age, common
norm, domain, numerical error and complete-map drift conditions are actually met.
For kappa=111/128, epsilon=197/(4Q), H=2,D=2,P=1 and delta=200/Q, B=4 gives

    R=epsilon/(1-kappa)+(B+P)delta/(1-kappa)+B delta/(1-kappa)^2
     =15390368/(289Q).

This is a sufficient radius, not a measured error. The four-transition sequence
does not by itself establish the original sixty-transition1/16 target.

A current-map residual derived from a latest actual Cell update under theta_q
must include the old three-input materialization discrepancy, physical error,
and accumulated uniform full-map drift from q to current t. Reusing the
fixed-map residual gate without this last term would be invalid. Latest real
records remain retained beyond ordinary D history; initialization is not one.

## 6. Authority and completion

Authority must cover actual anchor, executed artifacts, pending source, and all
models present in retained state lineage. Leaving the P window does not erase a
model's influence in mixed state. Source loss cannot be repaired by renaming a
generation. An explicit state-clearing context operation remains separate, with
global claims/exposures/risk history monotone.

All participants follow the existing total order on actual registry objects.
Authority is held before source use through confirmed Memory completion, both
pair calls, final validation and one publication. The implementation must not
call a builder that reacquires a nonreentrant registry held by its lease.
An ordinary process error is not confirmed quiescence.

Risk-prefix observation stays read-only; there is no reserve/refund/reward.
Complete costs include validation, native process startup, real readouts,
routing, host arithmetic, waiting and publication. Logical batching is not a
claim of physical parallelism or training acceleration.
