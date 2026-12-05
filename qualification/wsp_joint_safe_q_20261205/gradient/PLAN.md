# Matched joint-constraint gradient comparison: prospective successor

This comparison is designed after the completed joint91 LP experiment and before
either gradient run. It is not a blind algorithm-selection exercise. Two existing,
fixed algorithms are reused without hyperparameter search: projected FISTA and
projected Adam (learning rate .01, beta1 .9, beta2 .999, epsilon 1e-8). The exact
legacy training functions are retained byte-for-byte in prior_train_once.py.

Both runs start at zero displacement from the true trained608e Q heads. They do
not read any LP solution, dual, candidate checkpoint, exact candidate slack,
native candidate score, old fresh64 result or blind256 result. The fixed target
is ordinal7 / state3164 / action4, identical to the selected joint91 target.
The input is the same 31,795 joint linear-and-NDU preservation halfspaces plus
the two variable target comparisons, on the same 147 interleaved Q coordinates.
The 38,210 fixed preservation comparisons and two fixed target comparisons are
checked separately. The encoder, Belief, physics, decoder and 4,177 other words
remain fixed. Original delta=2^-20, internal delta=2^-19, each-Q rounding bound
2^-35, displacement Linf<=16 and L1<=128 are unchanged.

The loss is squared positive halfspace violation, summed and divided by 2M.
FISTA uses the existing induced-norm product step bound and momentum recurrence;
Adam uses the fixed settings above. Projection is the same finite-iteration
box-plus-L1-ball numerical proposal. Each method has at most 50,000 steps,
180 CPU seconds and 240 wall seconds. Every 250 steps the unchanged, predeclared
training criterion max internal violation<=delta/4 may stop that method. Only
that final iterate is serialized and evaluated; no checkpoint is selected by
native quality. Approximate projection and step arithmetic are not advertised as
an exact convergence-rate proof. This is the same stopping rule as the prior
linear comparator, including its resource stops.

Before the first step, all coefficients and downward-rounded internal right-hand
sides are independently reconstructed from the original model, retained F64
hidden states, actual original terminal score words and constraint descriptions.
The target matrix comes from the already frozen 01.TARGET.json, not the selected
LP solution. The retained common LP matrix contributes only its first 31,795
action rows and first 147 columns. The new target adds exactly two rows.

After each final candidate is serialized and reloaded, exact rational checks
cover every original-delta halfspace, the word and field preservation domains,
L1/Linf/native admissible absolute weights and the actual squared hinge loss of
the serialized displacement. A zero lower bound gives an objective-gap upper
bound only for a budget-feasible candidate. LP feasibility and minimum-L1
selection differ from this soft penalty objective; a finite-budget gradient
failure cannot establish that gradient training is intrinsically unable to fit.

No new model forward occurs in this training job. Both final budget-feasible
candidates, including margin failures, are retained for one separately sealed
complete dual-objective native comparison. Neither is discarded or replaced
based on TRAIN quality. Their complete hashes must be fixed before any genuinely
new held-out schedules are drawn by the parent agent.

Use the already qualified ROG /usr/bin/python3, NumPy2.3.5 and SciPy1.16.3, one CPU,
2 GiB memory, nice19, outer630 seconds. Overall CPU soft450/hard465 seconds and
wall600 seconds include construction and exact checks; each method retains its
own original cap. At least256MiB free is required before science. Provider
allocation/submit is not retried: previously unresolved provider ledgers remain
unchanged under the existing bounded-CPU fallback. Source/input identities are
rechecked even on failure. No candidate hot start, new labels, new optimizer
settings, model search or new schedule is allowed.
