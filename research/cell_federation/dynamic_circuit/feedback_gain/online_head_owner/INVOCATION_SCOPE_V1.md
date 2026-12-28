# Actual native invocation and non-retryable completion

The invocation uses the already reviewed exact-owned-PID wait4 process runner.
Both input and model dispatches remain unresolved until actual process completion
is confirmed; a missing or unverifiable tail stays unknown. Original inputs,
child stdout/stderr, API prefix, attachments, RESULT and complete call counters
are read back before private evidence is issued. Result publication followed
by pipe, verification, deadline or private-issuance failure never permits a
new call under the consumed label. Partial private issuance is retained.

The deadline is checked before dispatch, after validation, immediately before
private issuance and before return. It is a logical clock guard, not a promise
of hard-real-time lock acquisition or scheduling. Owner publication retains its
separate final clock guard and exact Live-pointer failure semantics.

A usable owner journal can be sealed after its controlled writer/host workers
are quiet. Sealing prevents future operations and does not move C, adopt a map,
create a model call or reserve a utility trial. A failed seal stays closed and
poisoned. Poisoned owners reject enter, stage, advance, diagnose and seal; their
read-only snapshot/history/event methods remain available for retaining the
original unsealed prefix. No unknown native tail is described as completed.

The new owner/port path is now source-complete, subject to compilation and the
prospective finite controls still to be frozen and independently reviewed.
This commit itself performs no import, control, model or compilation.
