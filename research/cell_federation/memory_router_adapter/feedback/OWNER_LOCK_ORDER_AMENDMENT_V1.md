# Shared-registry lock-order amendment V1

This prospectively corrects owner_port.py at
8eff1d05ff933010bf01eeae62722208f82c7aa7. The old source and its independent
static review remain preserved. No live feedback model qualification had
executed when the defect was identified.

## Actual source defect

The original port acquired input_registry before model_registry.
Two ports could share registries with swapped roles: A uses input R1/model
R2, while B uses input R2/model R1. A can hold R1 while B holds R2 and each
can wait for the other. Private per-port ownership does not prevent this.

The 30-second readout deadline starts after acquisition and cannot resolve
this earlier deadlock window. This is a static finding, not an executed
deadlocked model experiment.

## Replacement rule

After owner and port acquisition, the new port groups actual registry objects
by Python id, unions keys and remembers their logical roles. Strong references
are retained. Each actual object is acquired once, in ascending id order,
through ExitStack. The resulting guards are then mapped to input/model roles.
Both remain held through the original actual-use and publication boundary.
Release follows the reverse acquisition order.

The current public precondition still rejects identical input/model registry
objects and identical registry identities. Grouping nevertheless uses actual
objects and never assumes two role names imply two lock acquisitions.
This amendment does not widen the owner's separate-authority contract.

Distinct live objects have distinct ids which remain stable while the strong
references exist. A wait chain among these participating registry locks
strictly increases in one total order, so these registry-order edges cannot
form a cycle. A one-registry revoker or builder creates no inverse pair edge.

This only excludes that class of registry-order cycle. It is not a claim of
whole-system deadlock freedom, fairness, a distributed lock, crash recovery
or a persistent permission ticket. All concurrent two-registry consumers
sharing these same objects must follow the same order. The frozen legacy
two-registry owners have not been adapted; sharing their objects across
opposite conventions remains outside the supported composition.
The new owner never invokes a second port from inside a held lease.
Nested shared-registry leases and mutation of private lock fields are excluded.

This replaces only the input-before-model clause in OWNER_PROFILE_V1.md
section 7 and OWNER_IMPLEMENTATION_V1.md. The function, three read ages,
cold states, gains, rounding, error/deadline budgets, four live cases and
128-readout limit remain unchanged. Original 102 sources remain fixed.

## Separate structural control

OWNER_LEASE_ORDER_PROTOCOL_V1.json registers one crossed-role Event control.
Two real ports and two real registries are constructed. No Memory readout,
Cell pair, HIA call, compile, risk snapshot, ledger write or training occurs.

A pauses after entry to the lower-ordered registry. B has reversed roles
and is observed attempting that same lower registry. The higher registry
must still be unlocked. Release must let both scopes finish with their
correct logical input/model guards and no unresolved dispatch.

There is no sleep, busy-work, old-source deadlock execution or success retry.
Unknown completion uses independent create-only evidence; it cannot acquire
shared state locks, restore a still-used patch, or authorize owner reuse.
Its result and costs are separate from the four live numerical controls.
