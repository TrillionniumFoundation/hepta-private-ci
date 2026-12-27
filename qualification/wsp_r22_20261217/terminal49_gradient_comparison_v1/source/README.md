# Frozen same49 GD/Adam comparison

**Constructed qualification PASS; actual gradient job not submitted.**

PROTOCOL_FROZEN.json is the unchanged6692-byte method preregistration
(SHA703ce2b2d304ad8f3c059113fc2123e6a4d9fc1d890ed2de8bdb8b41834d264c).
It was fixed after the dependency-import failure but before any actual direct49
QP result. Its historical not-yet-implemented field remains unchanged.
This source implementation follows the observed successful direct candidate;
no gradient result has been read or used to tune it.

## Fixed comparison

Both controls start independently at the original49 source words and use the
same64 frozen shared PUT/CALL targets, cached48-dimensional hidden features,
augmented bias, uniform class weights and exact squared radius16.

GD uses the feature-only step1/L, with L=sum ||x_i||²/64. Its exact Fraction
value is converted once to nearest F64. Adam uses learning rate1/32,
beta1=.9, beta2=.999 and epsilon1e-8, with zero moments and bias correction.
The loss is full-batch squared hinge with the same fixed proposal margin
1025/1073741824; its analytic gradient is explicitly counted as gradient
training. There is no RNG or warm start.

Each update is followed by exact serialized distance admission. An outside
iterate is numerically projected toward the original center and checked again,
with at most64 fixed inward nextafter adjustments. Failure is retained rather
than repaired with new hyperparameters. Every update records loss, gradient
norm, projection status and the SHA of the complete4324-word candidate image.

Both methods use4096 maximum updates and checkpoints1/4/16/64/256/1024/4096.
The first checkpoint passing exact radius and margin2^-20 is selected;
otherwise the final valid in-ball iterate is evaluated. Root outcomes never
select a step, method or candidate. Every checkpoint is retained privately.

## Physical and risk validation

All15066 old hidden rows use the original full4x48 F64 operation and original
clip/sigmoid/STOP route. Protected words and the other3 outputs must remain
identical. Original A prefix/Q behavior is preserved.

The new gradient validator intentionally evaluates all64 complete original
root laws even if some active targets mismatch. It reports original group,
lower-CVaR5 and negative-probability gates without lowering the baseline.
If all active targets match, exact whole-law equality with the frozen common
policy optimum is additionally required. Every candidate is applied only to
an owned private image and restored exactly, using the already qualified
synchronous rollback module. No original or live parameter file is writable.

The direct comparator remains the existing candidate
276828bf7b834c002ab186b8f70d084fb0b8174bb781c1755669f3ef829049c9.
Its already completed result/COMPLETE/manifest are read by fixed SHA; it is not
refitted or rerun. Its actual total wall/CPU and scalar-screening cost are
retained. Direct QP-only time was not measured and remains null. Gradient
method times and total pipeline times have different explicitly stated scopes.

The direct method solves a hard-halfspace minimum-norm problem, while these
controls use a projected squared-hinge feasibility loss. They share data,
coordinates, radius and final gates; this does not make their objectives
identical or isolate the causal effect of using gradients.

## Actual constructed qualification

Nine groups passed in7.3147883679994266 seconds. They exercised exact radius/one-ULP
projection, the nonzero source center, finite/overflow refusal, an independent
finite-difference gradient check, independent source initialization and first
checkpoint selection, both4096-step conflicting-label caps, numerical failure
retention, both matched and mismatched full15066-row/64-root paths, and -O
refusal. This used8194 constructed gradient updates,30132 constructed head
rows and192 calls to the original whole-law function. No actual scientific
target, hidden input or model was read in qualification.

QUALIFICATION.json is the exact new QUALIFICATION_ATTEMPT_1.json, binding all20
code/protocol members. The12 copied direct Python modules remain byte-identical
to the published version; only gradient_core.py, gradient_validation.py,
run_training.py and qualify_gradient.py are new.

## Scope

This is still exposed development data and cached final-head execution.
Fresh49 requires a separate model/candidate/source seal, full85→48→4 adapter
and new entropy after all comparison arms are frozen. Nothing here reads
fresh32 or treats an old hidden cache as a new-world forward. Neither this
comparison nor the separate full branch replay is HeptaTrader's BERT encoder.

No production adoption, all-network optimum, fresh-data gain or automatic
quality improvement is claimed before actual results. Complete original
failure logs and the separate centered-scalar development experiment remain
separate from this fixed comparison.
