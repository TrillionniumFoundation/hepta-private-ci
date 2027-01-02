use super::*;
use pretty_assertions::assert_eq;

#[test]
fn phase_pair_population_clone_refuses_pending_wrong_source_and_wrong_cold_witness() {
    let fixture = Fixture::new();
    let children_fixture = Fixture::new();
    let source = source_spec();
    let mut parent = parent_run(&fixture, &source);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let input = request("clone-original", START, [1, 2], Goal::Slow);
    let receipt = checked(
        parent.step(&CellRoleEncoderV1(&encoder), &mut transport, input, || {
            START
        }),
    );
    let original = checked(parent.snapshot(&source.scope));
    let checkpoint = original
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    let targets = vec![
        child(&source, "left", checkpoint.digest()),
        child(&source, "right", checkpoint.digest()),
    ];
    let before = retained(&fixture);
    for (operation, request_digest) in [
        (id("wrong-operation"), receipt.semantic_request_digest),
        (receipt.operation_id.clone(), d("wrong-request")),
    ] {
        assert!(
            parent
                .prepare_phase_pair_clone_genesis(
                    &source.scope,
                    &operation,
                    request_digest,
                    id("rejected-clone"),
                    targets.clone(),
                )
                .is_err()
        );
    }
    assert_eq!(retained(&fixture), before);
    let genesis = checked(parent.prepare_phase_pair_clone_genesis(
        &source.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
        id("retained-clone"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    let children = checked(Run::open_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let lineage = checked(children.phase_pair_clone_genesis_receipt());
    drop(children);
    let pending_input = request("parent-pending", START + 100, [1, 1], Goal::Keep);
    let ready = checked(parent.prepare_deferred_step(
        &CellRoleEncoderV1(&encoder),
        pending_input,
        START + 100,
    ));
    let CellDeferredPreparationV1::Ready(ready) = ready else {
        panic!("fresh input replayed")
    };
    let _pending = checked(parent.admit_deferred_step(*ready, START + 100));
    let pending_bytes = retained(&fixture);
    assert_eq!(
        parent.prepare_phase_pair_clone_genesis(
            &source.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest,
            id("pending-must-not-clone"),
            targets.clone(),
        ),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(retained(&fixture), pending_bytes);
    let before_children = retained(&children_fixture);
    let mut wrong_source = source.clone();
    wrong_source.source_frontier = d("wrong-frontier");
    let mut wrong_targets = targets.clone();
    wrong_targets[1].writer_epoch += 1;
    for (supplied_source, supplied_targets, supplied_identity) in [
        (wrong_source, targets.clone(), identity),
        (source.clone(), wrong_targets, identity),
        (source.clone(), targets.clone(), d("wrong-genesis")),
    ] {
        assert!(
            Run::reopen_with_phase_pair_clone_genesis(
                children_fixture.file(JOURNAL),
                children_fixture.witness(),
                supplied_source,
                supplied_targets,
                supplied_identity,
                /*max_records*/ 64,
            )
            .is_err()
        );
        assert_eq!(retained(&children_fixture), before_children);
    }
    let mismatch = Fixture::new();
    checked(std::fs::write(mismatch.0.join(JOURNAL), &before_children.0));
    checked(std::fs::write(mismatch.0.join("witness"), &pending_bytes.1));
    let before_mismatch = retained(&mismatch);
    assert!(
        Run::reopen_with_phase_pair_clone_genesis(
            mismatch.file(JOURNAL),
            mismatch.witness(),
            source.clone(),
            targets.clone(),
            identity,
            /*max_records*/ 64,
        )
        .is_err()
    );
    assert_eq!(retained(&mismatch), before_mismatch);
    let children = checked(Run::reopen_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        source,
        targets,
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(
        checked(children.phase_pair_clone_genesis_receipt()),
        lineage
    );
    assert_eq!(retained(&children_fixture), before_children);
    assert_eq!(retained(&fixture), pending_bytes);
    assert_eq!((encoder.0.get(), transport.calls), (2, 1));
    save_evidence(
        "population-clone-rejections",
        &[
            ("parent", &fixture),
            ("children", &children_fixture),
            ("wrong-witness", &mismatch),
        ],
        &format!("lineage={lineage:?}\nsource={original:?}\nparent_pending=true\n"),
    );
}
