# Next online head owner: clock and uniform-drift design V2

Status: prospective design only, outside all frozen experiment source trees.
No new model, numeric control, state transition, source grant or risk action.
V1 remains unchanged. This revision makes its proposed map clock and residual
materialization contract explicit; it is not an implemented or executed owner.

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

Set S=4096 and Q=S^2=2^24. The feedback drive is exactly the selected raw
Memory logit clamped to [-Q,Q] and divided by Q, so its domain is [-1,1].
The generic Memory port's wider drive clamp is not this feedback profile.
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
must include the old three-input materialization discrepancy, that old update's
physical error, and accumulated uniform full-map drift from q to current t.
This is a residual for the continuous proxy. A comparison against a newly
executed physical update would additionally charge the new update's error;
quantization is not assumed Lipschitz. Reusing the fixed-map residual gate
without the drift term is invalid. Latest real records remain retained beyond
ordinary D history; initialization is not one.

## 6. Authority and completion

Authority must cover the actual anchor, current active artifact even if not
yet executed, the actual old artifact selected for this transition, the pending
artifact to be adopted, and all models present in retained state lineage.
At clock2 in the proposed sequence, active4093 and executed4090 are therefore
two distinct authority obligations; executed lineage does not imply active
artifact authority. Leaving the P window does not erase a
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


## 7. Exact cumulative drift clock for implementation

The following defines an implementation obligation, not an execution receipt.
Let theta_t denote the entire map at the published prestate clock t. For each
successful publication t to t+1, the owner records an integer N_t >= 0 with

    sup_C^3 ||F_(theta_(t+1)) - F_(theta_t)||_infinity <= N_t/(256Q).

For the fixed-profile head-only path, invoke the actual native head_edit_bound
between the complete active and candidate artifacts. Use its raw selected-head
bounds B_i, not its generic port-drive bound. Define

    N_t = 3 max_(i=0..3) min(2Q, B_i).

Both endpoint gain/noise reports must already bind their actual immutable
artifacts and the same coefficients, outer encoder, supports, feature profile,
temperature, lambda and anchor. The native head-only check must establish
equal dimensions and identical first-layer words including biases. A returned
vector supplied by a caller is not evidence that this native call occurred.

For the prospective budget delta=200/Q, admission uses the exact integer
comparison N_t <= 51200. The +3 endpoint has N=36864 and the aggregate +6
endpoint N=73728. Both compare against the same complete active endpoint until
a successful publication adopts the pending endpoint. No candidate check,
native readout, elapsed time, failed publication, or alias can replace this
baseline. A normal state transition that adopts no new map does not replace it.

An equal selected-function candidate returns the alias outcome and leaves the
active artifact and existing pending candidate intact. It supplies no silent
authority or source replacement. A conflicting pending provenance is refused
against the exact stored pending identity; it is not overwritten by a content
label that happens to look equal.

Maintain an exact integer prefix:

    C_0 = 0,
    C_(t+1) = C_t + N_t.

C_0=0 applies only to the first creation of this map history. An existing
owner must carry its retained prefix offset forward; all differences above
are invariant to that offset. Restart, query relabeling and a new request
identity cannot reset an existing prefix or turn a large edit into a new zero.

N_t is zero when there is no map adoption. This prefix is charged only inside
the same successful atomic publication as x^(t+1), theta_(t+1), generation,
clock, parameter history and latest update records. A post-publication failure
retains the new prefix with the new state and poisons. A pre-publication failure
retains the complete old prefix/state/pending record. The new owner must use
checked bounded integers, reject an unavailable next clock/prefix before
dispatch, and never wrap, reset or refund the prefix.

A selected historical map is pinned by its actual parameter clock q, complete
map identity and stored C_q. Identical artifact bytes at two different clocks
do not allow exchanging their prefixes: a path that changed and later returned
to the same map has still accumulated its conservative drift bound. The
bound between that actual old execution and current map is

    Delta_(q,t) = (C_t-C_q)/(256Q).

No inference from the number of model requests or proposal generations is used.
P bounds which map may be dispatched now; it does not erase the influence of
a formerly used map in current state. A latest real record can outlive P and D
and therefore retains its own q, C_q, exact materialized value/feature/Memory
inputs, returned Q24 pair, publication identity and source lineage.

## 8. Current-proxy residual using those actual records

For each current Cell component, take its latest successful actual update,
whose stored output is still that component of x^t. Let Dv, Df and Dm be
nonnegative integer Q24 infinity distances from current x^t to that record's
actual value, feature and Memory materializations. The full-vector feature
distance is always conservative; the reduced own-ready distance is valid only
for this fixed registered +/-own-ready feature profile.

Let q and C_q be the actual old map clock/prefix from that same record. The
continuous current-map residual is at most

    rho_i <= (96 Dv + 12 Df + 3 Dm + 6304)/(128Q)
             + (C_t-C_q)/(256Q).

The first numerator includes the old physical update error 197/(4Q).
Define A_i=96 Dv+12 Df+3 Dm+6304. Dividing by 1-kappa=17/128 gives
a sufficient bound on distance to the current continuous fixed point:

    E <= max_i [2 A_i + C_t-C_q(i)]/(34Q).

Thus the exact sufficient 1/16 gate is

    max_i [2 A_i + C_t-C_q(i)] <= 17 * 2^21.

This diagnostic needs a latest actual record for every component, all bound
to the same current published snapshot and corresponding historical maps.
The cold center supplies no such records. The first four-transition control
does not claim this gate passes, and it must not fabricate records to force it.

Using only the registered worst-case delta gives
C_t-C_q <= 51200(t-q), hence the more conservative integer gate
96Dv+12Df+3Dm+6304+25600(t-q) <= 17*2^20 for every component.
The exact prefix permits zero-drift state transitions without charging a
fictitious edit. A fresh physical comparison would charge an additional
physical error; neither formula claims contraction of the quantized program.

## 9. Bounded owner and lineage obligations

Each stage/advance request carries the expected owner frontier. The owner
serializes that check, native source-bound results, pending decision, all
required authority, and publication. It must not trust a caller's active
artifact, self-reported drive, prefix, or generation. Unknown process or thread
completion remains poisoned and cannot become a retryable owner by relabeling.

The finite protocol must fix explicit capacities for retained parameter maps,
latest records, pending provenance and distinct state-lineage sources.
Capacity exhaustion is a pre-dispatch refusal, never an implicit deletion.
Historical map records may leave the ordinary P window only when no required
latest record or source-lineage obligation would be lost. This fixed-context
owner has no automatic state-clearing or source-forgetting path.

An eventual explicit cold-context operation would require confirmed old-worker
quiescence and separately specified lineage clearing while preserving global
claims, consumed origins, exposure and risk history. It is not part of this
four-transition draft. No new statistical trial, reservation or reward is
created by this numerical owner.
