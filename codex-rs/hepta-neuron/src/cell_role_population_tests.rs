use super::*;
use pretty_assertions::assert_eq;

type Run = CellPopulationRunV1<FileAnchorWitnessStore, CellRoleKernelV1<SparseConfig>>;
const ROLES: [(CellFamilyV1, CellRoleV1); 7] =
    [MAP[0], MAP[1], MAP[2], MAP[4], MAP[7], MAP[8], MAP[9]];

fn step_at(index: usize, operation: &str, time: u64) -> CellStepInputV1 {
    let mut step = input("run1");
    step.scope.cell_id = id(&format!("slot-{index}"));
    step.operation_id = id(operation);
    step.monotonic_micros = time;
    step
}

fn cohort() -> Vec<CellJournalPartitionV1<CellRoleKernelV1<SparseConfig>>> {
    ROLES
        .iter()
        .enumerate()
        .map(|(index, &(family, role))| {
            let scope = step_at(index, "issuer", /*time*/ 10).scope;
            let mut base = definition();
            base.cell_id = scope.cell_id.clone();
            let (mut desc, profile) = describe(&base, role);
            desc.scope_digest = scope.digest();
            CellJournalPartitionV1 {
                definition: checked(base.bind_role(family, &scope, desc, profile)),
                scope,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }
        })
        .collect()
}

fn reopen(fixture: &Fixture) -> Run {
    checked(CellPopulationRunV1::open_with_kernel(
        fixture.file("cohort"),
        fixture.witness(),
        cohort(),
        /*max_records*/ 64,
    ))
}

#[test]
fn seven_partitions_share_one_witness_without_sharing_eligibility_or_reissuing() {
    let fixture = Fixture::new();
    let mut run = reopen(&fixture);
    let encoder = CellRoleEncoderV1(&Encoder);
    let mut model = RecordedControl::new();
    let mut decisions = Vec::new();
    let versions = run.version_vector().to_vec();
    assert_eq!(versions.len(), 7);
    let mut anchor = 0;
    for (i, pair) in ROLES.iter().enumerate() {
        let step = step_at(i, "common", /*time*/ 10);
        assert_eq!(checked(run.role_for(&step.scope)), Some(*pair));
        let record = checked(run.step(&encoder, &mut model, step.clone(), || 11));
        let view = checked(run.witnessed_checkpoint(
            &step.scope,
            &step.operation_id,
            record.semantic_request_digest,
        ));
        assert_eq!(view.receipt, record);
        assert!(view.shared_frame_anchor.sequence > anchor);
        anchor = view.shared_frame_anchor.sequence;
        let subject = checked(run.current_role_evidence_digest(&step, d("observations")));
        decisions.push((record, subject));
    }
    drop(run);
    let mut wrong = cohort();
    wrong.swap(1, 2);
    assert!(
        Run::open_with_kernel(
            fixture.file("cohort"),
            fixture.witness(),
            wrong,
            /*max_records*/ 64
        )
        .is_err()
    );
    let mut run = reopen(&fixture);
    assert_eq!(run.version_vector(), versions.as_slice());
    let table = cohort();
    for (i, (record, subject)) in decisions.iter().enumerate() {
        let step = step_at(i, "common", /*time*/ 10);
        let replay = checked(run.step(&encoder, &mut model, step.clone(), || 95));
        assert_eq!(record, &replay);
        assert_eq!(
            checked(run.current_role_evidence_digest(&step, d("observations"))),
            *subject
        );
        let evidence = measured(&table[i].definition, *subject);
        checked(run.check_current_role_metrics(&step, d("observations"), &evidence));
        let other = step_at((i + 1) % 7, "common", /*time*/ 10);
        assert!(
            run.check_current_role_metrics(&other, d("observations"), &evidence)
                .is_err()
        );
    }
    assert_eq!((model.executions, model.reads), (7, 0));
    let old = step_at(1, "common", /*time*/ 10);
    let next = step_at(1, "changed", /*time*/ 30);
    checked(run.step(&encoder, &mut model, next.clone(), || 31));
    assert_eq!(
        run.current_role_evidence_digest(&old, d("observations")),
        Err(CellExecutionError::CommitConflict)
    );
    checked(run.current_role_evidence_digest(&next, d("observations")));
    let peer = step_at(2, "common", /*time*/ 10);
    assert_eq!(
        checked(run.current_role_evidence_digest(&peer, d("observations"))),
        decisions[2].1
    );
    assert_eq!((model.executions, model.reads), (8, 0));
}

#[test]
fn deferred_role_dispatch_keeps_queue_cost_and_rejects_another_cohort() {
    let fixture = Fixture::new();
    let other = Fixture::new();
    let encoder = CellRoleEncoderV1(&Encoder);
    let mut control = RecordedControl::new();
    let mut run = reopen(&fixture);
    let step = step_at(4, "action", /*time*/ 10);
    let prepare = |owner: &Run| {
        let prepared =
            checked(owner.prepare_deferred_step(&encoder, step.clone(), /*now_micros*/ 10));
        let CellDeferredPreparationV1::Ready(value) = prepared else {
            panic!("unexpected replay")
        };
        *value
    };
    let mut table = cohort();
    table.swap(0, 1);
    let mut reordered = checked(Run::open_with_kernel(
        other.file("cohort"),
        other.witness(),
        table,
        /*max_records*/ 64,
    ));
    assert!(matches!(
        reordered.admit_deferred_step(prepare(&run), /*now_micros*/ 11),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    let pending = checked(run.admit_deferred_step(prepare(&run), /*now_micros*/ 11));
    let timing = checked(run.sample_deferred_dispatch(&pending, /*now_micros*/ 21));
    checked(control.execute_feature(&pending.feature_request()));
    checked(run.record_deferred_dispatch(&pending, timing));
    assert!(
        run.current_role_evidence_digest(&step, d("observations"))
            .is_err()
    );
    drop(run);
    let mut run = reopen(&fixture);
    let recovered = checked(run.recover_step(&encoder, &mut control, step.clone(), || 30));
    assert_eq!(recovered.cost.queue_age_micros, 13);
    let replay = checked(run.recover_step(&encoder, &mut control, step.clone(), || 50));
    assert_eq!(recovered, replay);
    checked(run.current_role_evidence_digest(&step, d("observations")));
    assert_eq!((control.executions, control.reads), (1, 1));
}
