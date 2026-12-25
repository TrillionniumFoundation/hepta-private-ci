# CellSplit migration owner

`cell_split.rs` is the small state-owner implementation behind the existing
`OrganStateMigrationV1` runtime seam. It accepts an already committed parent
checkpoint and a bounded, independently selected candidate list. It prepares
all children before publishing any child state.

The parent recurrent state, eligibility state, optimizer state, cache and
in-flight message inventory are included in the snapshot. The snapshot refuses
to start while messages remain in flight, and each child must return the exact
parent selected-weight digest plus a candidate-generation-bound cache and
message fence. The owner never changes the selected digest and has no selected
child or activation field.

Persistent owners use a logically append-only JSON journal envelope with a
hash-chain head and a witness digest. Each envelope is replaced atomically
after writing a temporary file, calling `sync_all`, and renaming. Writers hold
the adjacent journal lock while comparing the current head and replacing the
envelope. An existing writer never recreates a missing journal. A prepared,
migrating or failed envelope is quarantined on restart; it is never inferred to
have committed. Child failure leaves the predecessor available for the seam's
rollback callback. Rollback restores the complete parent state, while an
uncertain rollback quarantines the owner.

Journal V2 binds the complete ordered split plan and the independently supplied
writer-handoff identity in both the hash-chain record and the envelope witness.
Reopen and every journal compare-and-swap verify those identities before using
the retained state. A different child transform, candidate weight, migration,
rollback, child order or handoff cannot reinterpret an existing journal.
Parent generations must have a representable strict successor; the final
transition from `u64::MAX - 1` to `u64::MAX` is valid, but a saturated self-transition
is rejected.

Journal V1 has no retained plan/handoff identity and is rejected without changing
its bytes. It cannot be automatically upgraded from caller-supplied identities.
Recovery requires independently established original state and a separately
authorized new generation, while preserving the original journal. The transient
in-memory snapshot format remains V1.

On Unix, a successful persistent write also synchronizes the containing
directory. Creation and reopening synchronize its full ancestry to cover
directories that `lock_journal` creates automatically. Once this directory
chain is established, later writes by the same live owner synchronize only
the parent changed by the rename. Sequence 1 is acknowledged only after the
initial full synchronization; reopening establishes the full chain before
returning an owner regardless of the retained sequence. The state directory
and the path to it must remain stable while an owner is live; adjacent file
locks also require this to identify the same writer domain. The filesystem and device must
honor their synchronization contract. Non-Unix publication retains its existing
atomic-file behavior; this implementation does not claim directory durability
on those platforms.

If synchronization fails after rename, publication is indeterminate: the new
envelope may already be visible. `JournalDurabilityUnknown` refuses the success
acknowledgement, quarantines an existing in-memory owner, and prevents its
error/rollback path from rewriting the uncertain result. Reopening holds the
journal lock and synchronizes the visible entry before returning. A remaining
storage error refuses reopening; a successful reopen reads the same complete
envelope without creating a second attempt. Prepared and migrating envelopes
still reopen quarantined. An already committed visible envelope can be
reconciled as committed once synchronization succeeds.

This is a deterministic state-transfer reference. It does not execute a model,
publish topology, select candidates, or provide target-host durability evidence.

## Parameter-bundle seam

`CellSplitParameterBundleSetMigrationOwnerV1` binds the migration owner to one
`learning.artifacts` CAS owner per child. The selector supplies the child
bundles. The bridge validates their shape, lineage and owner scope, stages
every CAS append on cloned owners, and swaps the complete in-memory owner map
only after all child transforms pass. It does not persist that map or create a
durable transaction across child owners. A receipt or lineage mismatch leaves
the map unchanged; the runtime seam then owns the rollback/quarantine decision.
The underlying migration journal may already contain its committed state at
that boundary, so the map alone is not restart or external-activation evidence.

The separate optional single-lineage API supports one child. It persists that
one bundle owner in the same journal envelope as the migration state. The
existing V2 plan/handoff binding, lock, compare-and-swap, synchronization and
indeterminate-publication handling remain in force. When the optional owner is
absent, serialization omits the new field and preserves existing journal and
snapshot bytes. Sibling bundles at one candidate generation require the
per-child bridge, not repeated appends to a single linear CAS lineage.

`CellParameterBundleOwnerV1::snapshot_wire` and `reopen_wire` rebuild the
complete canonical record and receipt chain and compare its resulting head.
These checks establish internal consistency, not authenticated origin,
selection authority or a signed CURRENT. The bridge does not compare a bundle's
generation or artifact digests with the runtime plan's generations or weight
digests. The historical fixture uses bundle generations 1 to 2 and runtime
generations 7 to 8, but that example is not a normative mapping or a verifier.
The independent selector must establish the intended correspondence before
using this candidate-data adapter in a production route; this implementation
does not establish that correspondence or provide production admission.

Prepared snapshots also have an HPTA V2 transport DTO
(`hepta.runtime.cell-split-snapshot.v1`) with strict outer-field rejection,
representable successor generations and envelope-generation binding. The
migration owner still compares the exact prepared snapshot bytes. The frame's
digest and public producer identifier are not a signature or a verifier result.

This remains a host-local integration seam. A real target host still must
provide independently verified candidate selection, physical CAS durability,
writer lease/stop acknowledgements, restart evidence, and external lifecycle
qualification before any production activation is admissible.

## Explicit Source16d profile

The source16d_v1::CellSplitMigrationOwnerV1 preserves the Source16d V1 journal.
It is a candidate state-transfer reference, with separate Rust owner/request types.
It neither upgrades V1 to the Current V2 format nor admits public topology effects.
The Source16d HeptaRuntime keeps its original unconditional Control lifecycle
admission hold. The default HeptaRuntime retains all Current guards, including
rejection of typed Split before final-use binding. The shared lifecycle journal
records independently authenticated observations but does not lift either gate.

The complete original Source16d migration description below applies only to
src/source16d_v1/cell_split.rs; the Current description above remains in force.

# CellSplit migration owner

`cell_split.rs` is the small state-owner implementation behind the existing
`OrganStateMigrationV1` runtime seam. It accepts an already committed parent
checkpoint and a bounded, independently selected candidate list. It prepares
all children before publishing any child state.

The parent recurrent state, eligibility state, optimizer state, cache and
in-flight message inventory are included in the snapshot. The snapshot refuses
to start while messages remain in flight, and each child must return the exact
parent selected-weight digest plus a candidate-generation-bound cache and
message fence. The owner never changes the selected digest and has no selected
child or activation field.

Persistent owners use a logically append-only JSON journal envelope with a
hash-chain head and a witness digest. Each envelope is replaced atomically
after writing a temporary file, calling `sync_all`, and renaming while holding
a stable sibling lock. Concurrent writers compare the journal head under the
same lock; a stale writer cannot replace a journal that changed or disappeared. A prepared,
migrating or failed envelope is quarantined on restart; it is never inferred to
have committed. Child failure leaves the predecessor available for the seam's
rollback callback. Rollback restores the complete parent state, while an
uncertain rollback quarantines the owner.

This is a deterministic state-transfer reference. It does not execute a model,
publish topology, select candidates, or provide target-host durability evidence.
