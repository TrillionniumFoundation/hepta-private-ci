# T8: online whole-box Armijo-A stopping guard

## Question and scope

This is one bounded online comparison on fresh draws of the same 24 constructed
T7 interior families. It is not a new task-family benchmark. Seeds are fixed to
278001 through 278024 before generation; the complete catalog and three-point
jitter support are unchanged. Repeated exact world coefficients are expected and
retain their actual twelve-observation weights.

The primary contrast is original monotone_backtracking versus
armijo_a_guarded_backtracking. The original fixed_monotone_gate is a third,
secondary control. Every fit starts at Q32 [0,0], uses the same maximum of 48
candidates, and retains the original objective, numerical gradient, maxabs
normalization, projection, native update, acceptance rule, and step schedule.

The question is exact accepted-path/final-Q32 preservation and actual cost, not
improved task quality. All 24 families and 72 fits are retained. No replacement
seed, outcome-based filtering, extra split, rerun, or assessment-driven tuning is
allowed. A slower or ineffective guard is a valid retained result. These finite
known-model results do not establish agent quality, lifecycle benefit, or RSI.

## Independent new arithmetic implementation

The original temporary static-analysis helper is no longer accessible after the
local environment reset. guard_curvature.py is an independently authored new
implementation from the stated recurrence; it is not claimed to reproduce the
unavailable historical file bytes or its execution identity.

The existing T7 source was recovered from a separately retained, exact bundle:
119694 bytes, SHA256
00f48921842e6c535997f6786d850ddf4c2ac53b8e3da7dc8313dbe291def13c.
Only literal AST constants were read. All 37 payload members were verified before
extraction; the old bundle/main/fit was not executed during source preparation.

For the actual binary64 input constants, define exact rational coefficients

- c0 = (reward_minus + reward_plus)/2;
- c1 = (reward_plus - reward_minus)/2;
- z0 = (terminal_minus + terminal_plus)/2;
- z1 = (terminal_plus - terminal_minus)/4.

Both reward rows must be identical, transition rows must be
[[.75,.25],[.25,.75]], and the initial distribution is [.5,.5].
Every consumed value must be an actual finite float, excluding bool and int.
With the tied policy parameter t, the actual real target reduces to

    y0 = z0 + z1*t
    y_next = c0 + c1*t + beta*y + gamma*y*y.

The first transition expectation gives y0; after the first Bellman layer both
state values coincide, so the remaining layers use the same scalar recursion.
Ten layers give the frozen model's tied-policy objective.

At each layer, kappa = beta + 2*gamma*y and

    d_next = c1 + kappa*d
    e_next = 2*gamma*d*d + kappa*e.

The whole exact Q32 containing interval is
[-3865470566/2**32, 3865470566/2**32]. Dedicated Decimal contexts with precision 80
round lower endpoints toward minus infinity and upper endpoints toward plus
infinity. They never change the process-wide Decimal context or floating-point
rounding mode. Multiplication considers all four endpoint products; a square
crossing zero has lower endpoint zero. Every resulting interval must be finite
and ordered.

A negative upper bound for the final second derivative gives a positive mu_AD.
If every kappa lower bound is positive, the first nonzero negative-curvature term
also gives

    mu_product = lower((-2*gamma)*z1**2) * product(kappa_lower[1:]).

The stronger valid positive lower bound is retained per actual distinct world.
Every distinct world must have a positive proved bound; an unproved world is
never silently assigned zero curvature and averaged with successful worlds.
Only then is the family lower bound the directed-down mean with the actual
twelve-world order/multiplicity. If a positive family bound is unavailable, the
guard continues the original algorithm. Malformed or nonfinite input is an
integrity failure, not an ordinary proof miss.

Only the full box is propagated. There are no subdivisions. Proof deduplication
uses exact scalar coefficients inside one fit, not old observations or outcomes;
training and original per-world evaluations retain all repeated observations.

## Strict Armijo-aware stopping proof

Let g be the exact tied derivative at the current t, d=s-t, alpha=1/4 and the
floor epsilon=1/10**12 exactly. Original acceptance entails

    U(s)-U(t)-alpha*g*d >= epsilon.

If U'' <= -mu < 0 throughout the box, then for every feasible s,

    U(s)-U(t)-alpha*g*d
      <= (1-alpha)*g*d - mu*d*d/2
      <= (1-alpha)**2*g*g/(2*mu).

The existing current_bound.tied_derivative encloses the sum of both partial
derivatives. Set M=max(abs(G_lower),abs(G_upper)). Stop only when the exact
Fraction comparison

    (9/16)*M*M/(2*mu) < epsilon

holds. Equality continues. Both G endpoints denote their exact binary64 values;
the finite directed-down Decimal mu denotes its exact rational value. This is a
global bound over the box and does not require an interior optimizer. It does
not assert a stationary point or a one-grid-step optimum.

Once true, no further candidate at the held state can pass the original gate.
Rejected updates keep that state, so later step halvings cannot change this
conclusion. The baseline suffix is nevertheless retained and checked after the
online run; this theoretical implication is not substituted for observed
path equality.

## Preserving the original numerical algorithm

Baseline and fixed gate call the frozen T7 fit function directly with the original
algorithm arm. The guarded fit is a concrete source copy with disclosed additions:
one guard setup, one loop-entry guard check before diagnostics, report-only label
changes, and guard summary metadata. The preflight removes precisely those
disclosed AST additions and requires exact equality with the original fit AST.
It also checks every numerical function alias and the direct dispatcher.

The guarded algorithm arm remains the string monotone_backtracking. The report
label is armijo_a_guarded_backtracking. This preserves the original rejection
halving and minimum-step branches. There is no runtime code rewriting, monkey
patch, fake native provider, or replacement numerical gradient.

A false guard continues the same floating-point diagnostics, training mean,
normalization, native inputs, projection, interval acceptance, and update order.
There is no added gradient cache. Only same-fit identical Q32/G guard checks can
reuse their proof comparison. Every loop entry still produces a guard record.
The original current bound is updated only after acceptance and kept on rejection.

The first guard helper import occurs after the guarded fit clock starts. The
runner rejects an already imported helper, so arithmetic initialization cannot
quietly disappear from measured guard cost. The new module has no RNG, original
model, fit, or native imports.

## Counts, journals, and actual costs

Methods rotate by family index modulo three. Limits are:

- 72 fits and at most 3456 candidates / 6912 native scalar calls;
- at most 1152 online guard checks;
- at most 72 distinct whole-box world propagations / 720 second-AD layers;
- CPU 240 seconds, child wall 300 seconds, external outer limit 360 seconds;
- address space 1 GiB and single output file 32 MiB.

Every native invocation retains the original durable intent and validated-return
journal. Per-fit start/end sequence ranges and candidate ranges map the unchanged
journal to the report arm, including explicit empty ranges. An unresolved intent
aborts without retry. Actual calls are never inferred from an assumed proposal.

The original engine timer remains available. An outer per-fit clock includes
dispatch, proof/guard operations, candidate and native log flush/fsync, proof and
guard durability, and completed-fit summary persistence. FIT_COSTS.jsonl records
that measured duration. Its own serialization/fsync is measured separately, and
FIT_COSTS_FINAL.json records the complete fit duration through that write.
These complete per-fit values are the primary paired CPU/wall comparison.

Guard initialization, whole-box proof, trace serialization, and every check/log
are nested in those fit times. Do not add nested guard components a second time.
The final guard stream close is separately measured and attributed to the guard
arm. Training generation, native initialization, final reports, barriers and
assessment are separately identified common work. Complete supervisor child
CPU/wall through exit is the overall reference, including imports and final IO
that cannot be self-included in a report written earlier.

All completed fits and their cost records are appended, flushed and fsynced
before the next fit. All guard/proof records are also durable before proceeding.
On interruption, retain all partial journals and results. No replacement attempt
is automatic.

## Evaluation barrier and reporting

Only after exact coverage of all 72 (seed,arm) pairs, durable fit/cost/proof logs,
the complete native receipt, and the training-path comparison does the runner
write PREASSESSMENT_BARRIER.json. The barrier pins all those bytes and records
that assessment has not yet been generated. Then and only then are the 32
assessment observations per family generated. Assessment is produced regardless
of whether the primary method succeeds; no selection uses its outcome.

For every family, report exact final Q32 equality, full accepted-state sequence
equality, and the numerical candidate-prefix comparison. A true guard must have
an independently checked bound, and the observed baseline suffix must have zero
acceptances and the same endpoint. Final step sizes and stop labels may differ.

Report all actual calls, unused budgets, every rejection, all proof work, paired
CPU/wall costs, all assessment signs and magnitudes, and failures. Equal endpoints
imply equal primary-arm assessment; this is consistency, not improved quality.
One bounded run does not justify a population-level speedup claim. Posterior
saved-call calculations from T7 are neither targets nor measured T8 outcomes.

## Preexecution and independent review

The only allowed preparation executions are syntax/AST checks and fixed finite
rational algebra: twelve scalar AD cases, strict-floor equality/inequality and
sign cases, a cross-zero square, duplicate weights, and input-type rejection.
They generate no study draw, fit, or native call and retain their own identities.

The new source, protocol, dependency lock, builder and cloud template must pass
independent review and be pushed to GitHub by root before any scientific run.
Use a new owned HeptaRuntime Colab/Kaggle request where available. Source building
does not claim allocation or execution. Local fallback must record its true
identity and the actual resource-selection evidence.

The independent post-run checker reads saved artifacts only. It must verify
source identities, actual-data construction, directed proof inclusion, strict
guard decisions, native integer oracle and journal pairing, actual cost counts,
all trajectories, and every assessment. Review costs are separate from study
costs, and no new fit/native execution is part of that review.

## Supervisor and collection cost windows

The local supervisor records child launch/wait wall and its own CPU until report
construction. The external job receipt observes final lifecycle completion.
The cloud artifact's CLOUD_EXECUTION.json records the documented pre-packaging
window. Final stdout and t8-CLOUD_FINALIZATION.json separately retain packaging
plus hash CPU/wall, launcher CPU through packaging and the actual artifact hash.
Collect finalization/stdout together with the artifact. Finalization's own write,
stdout delivery and remote collection finish later; they belong to the external
lifecycle and are not reported as zero. Failure preserves the artifact before
returning nonzero; success requires RESULT.json. These outer measurements do not
replace the paired complete-fit CPU/wall values.
