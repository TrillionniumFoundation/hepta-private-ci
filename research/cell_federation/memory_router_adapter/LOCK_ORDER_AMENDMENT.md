# Stage / builder lock-order amendment

The previous source version could acquire the builder lock from inside the
registry guard: stage's `verdict()` called `builder.owns_proposal()`.
A concurrent build acquires builder then registry, so that reverse edge
could deadlock. This defect was found by independent source review before
any new Memory or Cell control was executed.

Stage now obtains one immutable ownership observation and the fixed proposal
identity while holding the owner lock, before entering a registry guard.
Every verdict uses those stored values and acquires no builder lock.
The factory owns immutable proposal objects; it does not revoke issuance or
mutate an issued proposal during ordinary operation. Current source authority
is still rechecked under the registry guard. Snapshot CAS, active anchoring,
functional drift, aliases, pending state and all numerical thresholds are
unchanged.

The lock paths are now:

- Stage: owner, then a brief builder ownership lookup; release builder; then
  registry through refusal or pending publication.
- Advance: owner then registry; no builder lookup inside the guard.
- Build: builder then registry; it never acquires an owner lock.
- Registry revocation: registry only.

The existing concurrency obligation will explicitly coordinate this
interleaving with Events and finite joins: stage holds registry; a second
build owns builder and reaches registry entry; stage completes its verdict
and publication without requesting builder again; build can then finish.
The control must preserve actual build requests/returns and treat timeout
as failure. No sleeps, extra mathematical samples or previous experiment
replays are introduced. This file records a source fix, not an executed
concurrency result.
