//! Binding and provenance refusals through the live Pair owner.
use super::*;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleMetricProfileV1;
use pretty_assertions::assert_eq;

fn edit_role(
    mut target: Spec,
    edit: impl FnOnce(&mut CellDefinitionV2, &mut CellRoleMetricProfileV1),
) -> Spec {
    let base = &target.definition;
    let mut role = base.native.role().clone();
    let mut metrics = base.native.metric_profile().clone();
    edit(&mut role, &mut metrics);
    let definition = CellDefinitionV1 {
        cell_id: base.cell_id.clone(),
        bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        runtime: base.runtime.clone(),
        native: base.native.kernel().clone(),
        candidates: base.candidates.clone(),
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    };
    target.definition =
        checked(definition.bind_role(base.native.family(), &target.scope, role, metrics));
    target
}

#[test]
fn phase_pair_clone_rejects_changed_targets_before_any_child_state() {
    let fixture = Fixture::new();
    let source = source_spec();
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = open_parent(&fixture, &source);
    let receipt = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("source", START, [2, 0], Goal::Slow),
    );
    let snapshot = checked(parent.snapshot(&source.scope));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing source"))
        .digest();
    let left = child(&source, "left", checkpoint);
    let right = child(&source, "right", checkpoint);
    let mut numeric: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    numeric["rate_bits"][0] = 2.0_f32.to_bits().into();
    let changed = checked(serde_json::to_vec(&numeric));
    let mut invalid = Vec::new();
    for (label, generation, bytes, clock, runtime, normalization) in [
        (
            "generation",
            1,
            NUMERIC,
            d("pair-clock"),
            d("runtime"),
            source.definition.runtime.normalization_digest,
        ),
        (
            "phase-law",
            2,
            changed.as_slice(),
            d("pair-clock"),
            d("runtime"),
            source.definition.runtime.normalization_digest,
        ),
        (
            "clock",
            2,
            NUMERIC,
            d("other-clock"),
            d("runtime"),
            source.definition.runtime.normalization_digest,
        ),
        (
            "runtime",
            2,
            NUMERIC,
            d("pair-clock"),
            d("other-runtime"),
            source.definition.runtime.normalization_digest,
        ),
        (
            "normalization",
            2,
            NUMERIC,
            d("pair-clock"),
            d("runtime"),
            d("other-normalization"),
        ),
    ] {
        let mut template = source.clone();
        template.definition.runtime.runtime_digest = runtime;
        template.definition.runtime.normalization_digest = normalization;
        let native = checked(PhasePairProgramConfigV1::parse_numeric(
            bytes,
            SELECTOR,
            normalization,
            checked(Generation::new(generation)),
            runtime,
            clock,
        ));
        invalid.push((
            label,
            vec![
                left.clone(),
                target_with(&template, "right", generation, native, checkpoint),
            ],
        ));
    }
    let mut frontier = right.clone();
    frontier.source_frontier = d("changed-frontier");
    invalid.push(("frontier", vec![left.clone(), frontier]));
    let mut epoch = right.clone();
    epoch.writer_epoch += 1;
    invalid.push(("writer-epoch", vec![left.clone(), epoch]));
    invalid.push((
        "lineage",
        vec![
            left.clone(),
            child(&source, "right", d("unwitnessed-parent")),
        ],
    ));
    let output = edit_role(right.clone(), |role, _| {
        role.capability_profile.output_schema_digest = d("different-output-semantics");
    });
    invalid.push(("task-semantics", vec![left.clone(), output]));
    let objective = edit_role(right.clone(), |role, metrics| {
        metrics.objective_digest = d("different-objective");
        role.objective_digest = metrics.objective_digest;
        role.capability_profile.objective_digest = metrics.objective_digest;
        role.capability_profile.evaluation_profile_digest = checked(metrics.content_digest());
    });
    invalid.push(("objective", vec![left.clone(), objective]));
    let update = edit_role(right.clone(), |role, _| {
        role.capability_profile.update_mode = CellUpdateModeV1::OutcomeProposal;
    });
    invalid.push(("update-mode", vec![left.clone(), update]));
    invalid.push(("duplicate-child", vec![left.clone(), left.clone()]));
    invalid.push(("zero-children", vec![]));
    invalid.push(("one-child", vec![left.clone()]));
    invalid.push((
        "three-children",
        vec![
            left.clone(),
            right.clone(),
            child(&source, "third", checkpoint),
        ],
    ));
    let before = retained_owner(&mut parent);
    let mut rejected = Vec::new();
    for (label, targets) in invalid {
        assert!(
            parent
                .prepare_phase_pair_clone_genesis(
                    &source.scope,
                    &receipt.operation_id,
                    receipt.semantic_request_digest,
                    id("clone"),
                    targets,
                )
                .is_err(),
            "{label}"
        );
        assert_eq!(
            (
                retained_owner(&mut parent),
                checked(parent.snapshot(&source.scope))
            ),
            (before.clone(), snapshot.clone()),
            "{label}"
        );
        rejected.push(label);
    }
    // The same source accepts the exact two-target contract after all refusals.
    checked(parent.prepare_phase_pair_clone_genesis(
        &source.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
        id("clone"),
        vec![left, right],
    ));
    assert_eq!((encoder.0.get(), transport.calls), (1, 1));
    save_evidence(
        "clone-target-refusals",
        &[("source", &fixture)],
        &format!("rejected={rejected:?}\nsnapshot={snapshot:?}\nreceipt={receipt:?}\n"),
    );
}

#[test]
fn phase_pair_clone_requires_current_source_and_matching_live_witness() {
    let fixture = Fixture::new();
    let bad_witness_fixture = Fixture::new();
    let source = source_spec();
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = open_parent(&fixture, &source);
    let old = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("old", START, [2, 1], Goal::Fast),
    );
    let current = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("current", START + 400_000, [1, 0], Goal::Slow),
    );
    let snapshot = checked(parent.snapshot(&source.scope));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing source"))
        .digest();
    let targets = vec![
        child(&source, "left", checkpoint),
        child(&source, "right", checkpoint),
    ];
    let before = retained_owner(&mut parent);
    for (operation, digest) in [
        (&old.operation_id, old.semantic_request_digest),
        (&current.operation_id, d("wrong-request")),
    ] {
        assert!(
            parent
                .prepare_phase_pair_clone_genesis(
                    &source.scope,
                    operation,
                    digest,
                    id("clone"),
                    targets.clone()
                )
                .is_err()
        );
        assert_eq!(
            (
                retained_owner(&mut parent),
                checked(parent.snapshot(&source.scope))
            ),
            (before.clone(), snapshot.clone())
        );
    }
    // Test-only replacement of the independent store, not a new public owner path.
    let valid_witness = std::mem::replace(&mut parent.witness, bad_witness_fixture.witness());
    let bad_before = checked(parent.witness.snapshot_bytes());
    assert_eq!(
        parent.prepare_phase_pair_clone_genesis(
            &source.scope,
            &current.operation_id,
            current.semantic_request_digest,
            id("clone"),
            targets.clone(),
        ),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(checked(parent.witness.snapshot_bytes()), bad_before);
    parent.witness = valid_witness;
    assert_eq!(
        (
            retained_owner(&mut parent),
            checked(parent.snapshot(&source.scope))
        ),
        (before, snapshot.clone())
    );
    let prepared = checked(prepare_cell_step(
        &source.definition,
        &parent,
        &CellRoleEncoderV1(&encoder),
        request("pending", START + 900_000, [1, 1], Goal::Keep),
        START + 900_000,
    ));
    let admission = checked(crate::cell_inference::admission_for_step(
        &prepared,
        START + 900_001,
    ));
    checked(parent.admit_inference(admission));
    let pending = checked(parent.pending_inference(&source.scope));
    let before = retained_owner(&mut parent);
    assert_eq!(
        parent.prepare_phase_pair_clone_genesis(
            &source.scope,
            &current.operation_id,
            current.semantic_request_digest,
            id("clone"),
            targets,
        ),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(
        (
            retained_owner(&mut parent),
            checked(parent.snapshot(&source.scope)),
            checked(parent.pending_inference(&source.scope))
        ),
        (before, snapshot.clone(), pending.clone())
    );
    assert_eq!((encoder.0.get(), transport.calls), (3, 2));
    save_evidence(
        "clone-source-refusals",
        &[("source", &fixture)],
        &format!(
            "snapshot={snapshot:?}\nold={old:?}\ncurrent={current:?}\npending={pending:?}\ntransport_calls=2\n"
        ),
    );
}
