//! A fixture-local one-interval proposal. No learner credit, publisher, migration or effects.
use super::*;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

const MEMORY: usize = 1;
const PLASTICITY: usize = 6;
type Trace = CellDefinitionV1<TemporalTraceConfigV1>;

fn current(
    parent: &MixedRun,
    slot: usize,
    input: &CellStepInputV1,
) -> Result<CellWitnessedCheckpointV1<Bound>, CellExecutionError> {
    let spec = &table(false)[slot];
    let key = canonical_cell_step_request_digest_v1(&spec.definition, input)?;
    let view = parent.witnessed_checkpoint(&spec.scope, &input.operation_id, key)?;
    assert_eq!(view.receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(view.partition_snapshot, parent.snapshot(&spec.scope)?);
    assert_eq!(parent.role_for(&spec.scope)?, Some(SLOTS[slot]));
    Ok(view)
}

// Estimate a time constant for half retention at the witnessed delay between
// the memory tick and its sparse peer. The owner verifies the two original
// operations afresh, including their scope, definition and current checkpoint.
fn observe(
    parent: &MixedRun,
    pair: &[CellStepInputV1; 2],
) -> Result<Option<(Vec<u8>, Trace)>, CellExecutionError> {
    let memory = current(parent, MEMORY, &pair[0])?;
    let peer = current(parent, PLASTICITY, &pair[1])?;
    assert_eq!(memory.journal_header_digest, peer.journal_header_digest);
    assert_eq!(memory.shared_frame_anchor, peer.shared_frame_anchor);
    if memory.receipt.source_frontier != peer.receipt.source_frontier {
        return Err(CellExecutionError::StaleSource);
    }
    let Some(CellMixedCheckpointV1::Temporal(t)) = &memory.partition_snapshot.checkpoint else {
        panic!("expected a committed temporal state");
    };
    let Some(CellMixedCheckpointV1::Sparse(s)) = &peer.partition_snapshot.checkpoint else {
        panic!("expected a committed sparse state");
    };
    let mut trace = temporal_definition();
    let Some(delta) = s.monotonic_micros().checked_sub(t.monotonic_micros()) else {
        return Ok(None);
    };
    if delta == 0 || delta == trace.native.time_constant_micros {
        return Ok(None);
    }
    let next = checked(Generation::new(trace.native.generation.get() + 1));
    trace.cell_id = memory.partition_snapshot.scope.cell_id;
    trace.runtime.encoder_digest = d("trace-input");
    trace.native.time_constant_micros = delta;
    trace.native.generation = next;
    trace.runtime.generation = next;
    trace.runtime.calibration.generation = next;
    trace.runtime.native_config_digest = trace.native.digest()?;

    // Fixed-width evidence, read back by exact re-derivation under the original
    // witness. This fixture artifact is neither a signed bundle nor a grant.
    let mut packet = b"test.mixed.delay.v1".to_vec();
    for digest in [
        memory.journal_header_digest,
        memory.shared_frame_anchor.checkpoint_digest,
        memory.receipt.source_frontier,
        memory.receipt.operation_digest,
        memory.receipt.checkpoint_after,
        peer.receipt.operation_digest,
        peer.receipt.checkpoint_after,
        trace.runtime.native_config_digest,
    ] {
        packet.extend_from_slice(digest.as_array());
    }
    packet.extend_from_slice(&memory.shared_frame_anchor.sequence.to_be_bytes());
    packet.extend_from_slice(&next.get().to_be_bytes());
    packet.extend_from_slice(&delta.to_be_bytes());
    trace.bundle_digest = Digest32::of_bytes(&packet);
    Ok(Some((packet, trace)))
}

fn receive(
    parent: &MixedRun,
    pair: &[CellStepInputV1; 2],
    packet: &[u8],
) -> Result<Option<Trace>, CellExecutionError> {
    Ok(observe(parent, pair)?
        .filter(|(expected, _)| expected == packet)
        .map(|(_, definition)| definition))
}

fn pair(time: u64) -> [CellStepInputV1; 2] {
    [
        step(MEMORY, "observe", /*time*/ 10, /*first*/ true),
        step(PLASTICITY, "peer", time, /*first*/ true),
    ]
}

struct Ports {
    control: BothControls,
    encoders: BothEncoders,
}

impl Ports {
    fn new() -> Self {
        Self {
            control: BothControls {
                sparse: RecordedControl::new(),
                trace: RecordedModel::default(),
            },
            encoders: BothEncoders {
                trace: TraceEncoder(Cell::new(/*value*/ 0)),
            },
        }
    }

    fn apply(&mut self, run: &mut MixedRun, query: &CellStepInputV1) -> CellDecisionReceiptV1 {
        let receipt = checked(run.step(
            &CellRoleEncoderV1(&self.encoders),
            &mut self.control,
            query.clone(),
            || query.monotonic_micros + 1,
        ));
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        receipt
    }

    fn counts(&self, trace: usize, sparse: usize) {
        assert_eq!(self.control.trace.calls, trace);
        assert_eq!(self.encoders.trace.0.get(), trace);
        assert_eq!(self.control.sparse.executions, sparse);
        assert_eq!(
            (self.control.trace.reads, self.control.sparse.reads),
            (0, 0)
        );
    }
}

fn observe_trace(run: &MixedRun, query: &CellStepInputV1, level: i64) {
    let state = checked(run.snapshot(&query.scope));
    let Some(CellMixedCheckpointV1::Temporal(t)) = state.checkpoint else {
        panic!("missing temporal state");
    };
    assert_eq!(t.sequence(), 2);
    assert_eq!(t.trace_q24()[0], level * Q);
}

#[test]
fn witnessed_mixed_delay_survives_reopen_and_only_changes_a_fresh_run() {
    let old = Fixture::new();
    let new = Fixture::new();
    let original = pair(/*time*/ 40);
    let mut ports = Ports::new();
    let mut parent = checked(open_mixed(&old, table(false)));
    let before = parent.version_vector().to_vec();
    let first = ports.apply(&mut parent, &original[0]);
    let peer = ports.apply(&mut parent, &original[1]);
    let bytes = checked(std::fs::read(old.0.join("mixed")));
    let (packet, proposed) = checked(checked(observe(&parent, &original)).ok_or("no proposal"));
    let path = old.0.join("proposal");
    checked(std::fs::write(&path, &packet));
    assert_eq!(parent.version_vector(), &before);
    drop(parent);

    // A replacement on the very same run is not a recovery operation.
    assert!(open_mixed(&old, table_for(false, "run1", Some(&proposed))).is_err());
    let mut parent = checked(open_mixed(&old, table(false)));
    let stored = checked(std::fs::read(path));
    let accepted = checked(checked(receive(&parent, &original, &stored)).ok_or("not received"));
    assert_eq!(accepted, proposed);
    assert_eq!(accepted.native.time_constant_micros, 30);
    assert_eq!(accepted.native.generation.get(), 2);
    assert_eq!(
        accepted.runtime.weights_digest,
        temporal_definition().runtime.weights_digest
    );
    assert_eq!(checked(std::fs::read(old.0.join("mixed"))), bytes);
    assert_eq!(first, ports.apply(&mut parent, &original[0]));
    assert_eq!(peer, ports.apply(&mut parent, &original[1]));
    ports.counts(/*trace*/ 1, /*sparse*/ 1);

    let candidate = || table_for(false, "run2", Some(&accepted));
    let mut child = checked(open_mixed(&new, candidate()));
    for (slot, (key, desc)) in child.bound_roles().enumerate() {
        assert_eq!(key.run_id, id("run2"));
        assert_eq!(desc.generation.get(), if slot == MEMORY { 2 } else { 1 });
        assert_eq!(desc.authority, AuthorityPosture::DENY_ALL);
        assert!(checked(child.snapshot(key)).checkpoint.is_none());
    }
    let mut resumed = original.clone();
    for input in &mut resumed {
        input.scope.run_id = id("run2");
    }
    let started = ports.apply(&mut child, &resumed[0]);
    let sparse = ports.apply(&mut child, &resumed[1]);
    assert_eq!(started.checkpoint_before, Digest32::ZERO);
    assert_eq!(started.bundle_digest, Digest32::of_bytes(&stored));
    assert_ne!(started.bundle_digest, first.bundle_digest);
    assert_eq!(sparse.bundle_digest, peer.bundle_digest);
    assert_eq!(sparse.representation, peer.representation);
    drop(child);

    let mut child = checked(open_mixed(&new, candidate()));
    assert_eq!(started, ports.apply(&mut child, &resumed[0]));
    assert_eq!(sparse, ports.apply(&mut child, &resumed[1]));
    ports.counts(/*trace*/ 2, /*sparse*/ 2);
    let next = step(MEMORY, "next", /*time*/ 40, /*first*/ false);
    let mut follow = next.clone();
    follow.scope.run_id = id("run2");
    let old_end = ports.apply(&mut parent, &next);
    let new_end = ports.apply(&mut child, &follow);
    assert_eq!(old_end.checkpoint_before, first.checkpoint_after);
    assert_eq!(new_end.checkpoint_before, started.checkpoint_after);
    assert_eq!(old_end.representation, new_end.representation);
    // The same 4 -> 0 drive at dt=30 retains 1/4 vs 1/2.
    observe_trace(&parent, &next, /*level*/ 1);
    observe_trace(&child, &follow, /*level*/ 2);
    drop(parent);
    drop(child);

    ports.counts(/*trace*/ 4, /*sparse*/ 2);
    drop(ports);
    let mut ports = Ports::new();
    let mut parent = checked(open_mixed(&old, table(false)));
    let mut child = checked(open_mixed(&new, candidate()));
    assert_eq!(first, ports.apply(&mut parent, &original[0]));
    assert_eq!(started, ports.apply(&mut child, &resumed[0]));
    assert_eq!(old_end, ports.apply(&mut parent, &next));
    assert_eq!(new_end, ports.apply(&mut child, &follow));
    observe_trace(&parent, &next, /*level*/ 1);
    observe_trace(&child, &follow, /*level*/ 2);
    assert_eq!(parent.version_vector(), &before);
    assert_eq!(
        receive(&parent, &original, &stored),
        Err(CellExecutionError::CommitConflict)
    );
    ports.counts(/*trace*/ 0, /*sparse*/ 0);

    // A new turn, with freshly constructed ports, consumes the reopened state
    // through the ordinary typed encoder. Only this recorded control is used.
    let consume = step(MEMORY, "consume", /*time*/ 70, /*first*/ false);
    let mut consume_new = consume.clone();
    consume_new.scope.run_id = id("run2");
    let a = ports.apply(&mut parent, &consume);
    let b = ports.apply(&mut child, &consume_new);
    assert_eq!(a.checkpoint_before, old_end.checkpoint_after);
    assert_eq!(b.checkpoint_before, new_end.checkpoint_after);
    assert_eq!(a.representation.drive_q24, vec![0, Q]);
    assert_eq!(b.representation.drive_q24, vec![0, 2 * Q]);
    ports.counts(/*trace*/ 2, /*sparse*/ 0);
    drop(parent);
    drop(child);
    let mut parent = checked(open_mixed(&old, table(false)));
    let mut child = checked(open_mixed(&new, candidate()));
    assert_eq!(a, ports.apply(&mut parent, &consume));
    assert_eq!(b, ports.apply(&mut child, &consume_new));
    ports.counts(/*trace*/ 2, /*sparse*/ 0);
}

#[test]
fn same_delay_holds_and_a_superseded_sparse_peer_cannot_supply_the_pair() {
    let old = Fixture::new();
    let mut owner = checked(open_mixed(&old, table(false)));
    let mut ports = Ports::new();
    let original = pair(/*time*/ 20);
    ports.apply(&mut owner, &original[0]);
    ports.apply(&mut owner, &original[1]);
    assert!(checked(observe(&owner, &original)).is_none());

    let mut other = pair(/*time*/ 40);
    other[1].operation_id = id("peer-next");
    ports.apply(&mut owner, &other[1]);
    let (packet, _) = checked(checked(observe(&owner, &other)).ok_or("no proposal"));
    let later = step(
        PLASTICITY,
        "peer-later",
        /*time*/ 50,
        /*first*/ false,
    );
    ports.apply(&mut owner, &later);
    drop(owner);

    let owner = checked(open_mixed(&old, table(false)));
    assert_eq!(
        receive(&owner, &other, &packet),
        Err(CellExecutionError::CommitConflict)
    );
    other[1] = later;
    assert!(checked(receive(&owner, &other, &packet)).is_none());
    ports.counts(/*trace*/ 1, /*sparse*/ 3);
}

#[test]
fn a_source_reset_separates_history_from_a_fresh_mixed_proposal() {
    let old = Fixture::new();
    let mut owner = checked(open_mixed(&old, table(false)));
    let mut ports = Ports::new();
    let original = pair(/*time*/ 40);
    ports.apply(&mut owner, &original[0]);
    ports.apply(&mut owner, &original[1]);
    let (packet, _) = checked(checked(observe(&owner, &original)).ok_or("no proposal"));
    let key = &original[0].scope;
    let prior = checked(owner.snapshot(key));
    let frontier = d("new-source");
    checked(owner.reset_at_frontier(key, frontier, /*writer_epoch*/ 2));
    drop(owner);

    let mut owner = checked(open_mixed(&old, table(false)));
    let reset = checked(owner.snapshot(key));
    assert_eq!(reset.writer_epoch, 2);
    assert_eq!(reset.source_frontier, frontier);
    assert_eq!(reset.revision, prior.revision + 1);
    assert!(reset.checkpoint.is_none());
    assert_eq!(
        receive(&owner, &original, &packet),
        Err(CellExecutionError::CommitConflict)
    );
    ports.counts(/*trace*/ 1, /*sparse*/ 1);

    let mut renewed = original.clone();
    renewed[0] = step(MEMORY, "new-observe", /*time*/ 50, /*first*/ true);
    renewed[0].source_frontier = frontier;
    let started = ports.apply(&mut owner, &renewed[0]);
    assert_eq!(started.checkpoint_before, Digest32::ZERO);
    assert_eq!(
        receive(&owner, &renewed, &packet),
        Err(CellExecutionError::StaleSource)
    );
    checked(owner.reset_at_frontier(&renewed[1].scope, frontier, /*writer_epoch*/ 2));
    renewed[1] = step(
        PLASTICITY, "new-peer", /*time*/ 80, /*first*/ true,
    );
    renewed[1].source_frontier = frontier;
    let second = ports.apply(&mut owner, &renewed[1]);
    assert_eq!(second.checkpoint_before, Digest32::ZERO);
    drop(owner);

    let owner = checked(open_mixed(&old, table(false)));
    assert!(checked(receive(&owner, &renewed, &packet)).is_none());
    let (fresh, proposed) = checked(checked(observe(&owner, &renewed)).ok_or("no renewal"));
    assert_ne!(fresh, packet);
    assert_eq!(proposed.native.time_constant_micros, 30);
    assert_eq!(checked(receive(&owner, &renewed, &fresh)), Some(proposed));
    ports.counts(/*trace*/ 2, /*sparse*/ 2);
}

#[path = "cell_mixed_process_tests.rs"]
mod process;
