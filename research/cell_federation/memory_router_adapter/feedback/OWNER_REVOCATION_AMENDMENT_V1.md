# Actual revocation-lock observation amendment V1

This is a prospective observation correction to L04. It preserves the complete
unexecuted 10e68bcd947ca3756c3a0ac0b22cd378aa2bb3d2 source and
memory-feedback-live-plan-v1 package. OWNER_PROTOCOL_V1.json remains unchanged;
this supplement strengthens its coordination observation before any execution.

## Static observation gap

The old revoke_entered Event was set before calling inputs.revoke. A scheduler
could pause that thread immediately after the signal. The main thread could
then release the held publication guard before revoke actually reached its
registry. That schedule could pass even if revoke did not acquire the lock.
It establishes a requested call, not observed contention on the actual lock.

No L04 control or live feedback run executed under that source. This is not
an observed model failure or a successful revoked-use experiment.

## Stronger control

Only the selected input registry's _lock reference is wrapped. The wrapper
retains the exact original Lock and forwards acquire, release, locked and
context-manager exit. Every non-revoker context entry forwards unchanged.
The actual original registry.revoke function is called exactly once.

On that revoker thread's first actual __enter__ for this same lock, the wrapper
makes one nonblocking acquire on the original Lock. It must return False.
Only after that actual contention is recorded does it set revoke_blocked.
It then proceeds with the original blocking context entry and release.

If the original revoke never enters this lock, the Event is never emitted
and the registered finite handshake fails. If the nonblocking acquire
unexpectedly succeeds, the wrapper releases it and refuses the control.
There is no alternative lock, simulated blocked flag, sleep or busy-work.

The main thread verifies that exact failed probe and the still-held original
Lock before releasing the publication pause. After both real threads join,
the complete probe identity/time/result is retained alongside original
thread results. This observes failed acquisition while the lock is held; it
does not measure an operating-system blocked interval or claim native overlap.

## Preserved scope and failure behavior

L04 still performs at most two real Rust predictions, two host pairs and one
state-transition publication. All four live case budgets, inputs, read ages,
gains, thresholds, horizons and actual publication ordering are unchanged.
The one structural nonblocking probe is separately reported as a lock probe.

Both local patches start inside the bounded cleanup scope. Each is restored
separately only after confirmed joins. If any thread remains alive or its
liveness is unknown, the independent create-only unknown file is retained;
no shared owner/registry/journal/global-counter access or patch restoration
is attempted and no owner reuse is authorized.

The original 102 sources, original numeric protocol and all earlier actual
evidence remain byte-identical. This amendment adds no new numerical case,
model retry, HIA call, training update or risk allocation.
