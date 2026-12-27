# Reusable validated router group: frozen follow-up protocol

This fourth study is declared before production edits, builds, or timing. The
previous three studies, all 126 driver invocations, source snapshots, binaries,
and raw artifacts remain intact. Their publication manifest and code/docs are
also frozen in `PRIOR_PUBLICATION_MANIFEST.json` and `PRIOR_SOURCE_DOCS.tar.gz`.

## Question and unchanged scientific choices

Can validating a private immutable policy group once reduce repeated routing
cost compared with the one-shot shared-router API? Both variants perform one
native router forward per learned request and construct all original policy
decisions. There is no model, fold, training, calibration, input ordering,
label, action-space, or adoption change. The pooled development choice remains
the deployed comparator. The public reused test fixture is neither a fresh
hidden test nor independent real users. The original cloned-Arc router
construction remains identical; no artificially expensive parameter copies
are introduced into the repeated validation baseline.

## Paired execution

Build the same instrumented driver twice against the same qualified native
source and Cargo libraries: one-shot shared-router and reusable-group. Both
retain the 65,536-byte buffered journal, explicit flush, file sync, directory
sync, and route-before-child ordering. A reusable group consumes the already
constructed policy vector once. Its elapsed constructor time is recorded
separately, including validation and boxing; static pooled mode creates no
group. Common policy construction is unchanged.

Use deterministic query-list prefixes N = [1, 16, 256, 2318], chosen only by
position in the frozen request. For each N the base order is one-shot pooled,
reusable pooled, one-shot learned lazy, reusable learned lazy, one-shot learned
eager, reusable learned eager. Run one warmup and five measured repetitions.
Measured repetition r rotates the six configurations by r places. Complete
prefix sizes in ascending order. This is 144 benchmark processes plus the
same six controls, for 150 new invocations. No compiler is scheduled during
measurement; record the environment without claiming CPU isolation.

Measure each native route API call immediately before and after, identically
in both builds, summing nanoseconds. These measurements exclude encoding,
journal I/O, selected-child evaluation, and JSON, but include timer overhead.
Retain constructor attempts/completions, route attempts/completions, complete
policy-decision counts, child calls, bytes, total parent-measured wall time,
and child-process CPU time. Both learned variants must perform one router per
request. Construction is reported separately and included in process totals.

## Correctness gates

First qualify the minimal native change in the actual full Cargo workspace
using the existing intelligence package gate (110 prior tests plus the new
group tests), scoped fix, and final format. Preserve tested/final source
identity without rerunning tests after fix/format. No dependency changes.

The six controls retain unselected poison success, eager poison failure,
selected poison failure, wrong expected head digest, changed request, and
changed feature. All output rows and action digests must equal the matching
prefix of the original integer-verified primary result. Paired journals must
be byte-identical; full-N journals must equal the primary journal. Counter
changes are limited to constructor instrumentation; native router, encoder,
and child counts otherwise match the one-shot shared study.

## Analysis and stopping rule

For each N and configuration report all five observations, wall/CPU medians
and ranges, route API elapsed, constructor cost, calls, and bytes. The primary
route-cost delta is median one-shot per-request route elapsed minus median
reusable per-request route elapsed at N=2318, separately for lazy and eager.
If this delta is positive, report the conditional measured break-even query
count as floor(median constructor nanoseconds / delta nanoseconds per query)
+ 1. If it is zero or negative, report no measured break-even. This estimate
is conditional on this process, fixture and timing distribution; it is not a
guaranteed service speedup. Small-N results and complete process costs must be
shown even when they contradict the inner-loop estimate.

Do not infer wall speed from removed validation calls, select favorable
repetitions, refit any model, or expand this timing task after seeing results.
Keep failures and noise. Update the exact-byte evidence pack and publication
manifest only after this follow-up is complete, retaining the frozen prior
stage.
