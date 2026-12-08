use super::*;

#[test]
fn recovery_rejects_rehashed_out_of_order_frames_without_repair() {
    for (step, accepted) in [
        (CellSplitStepV1::CnsRouteCutover, false),
        (CellSplitStepV1::ArtifactCas, true),
    ] {
        let file = NamedTempFile::new().expect("temp ledger");
        let p = plan();
        let owner =
            CellSplitExecutionOwnerV1::bootstrap(reopen(&file), p.clone()).expect("bootstrap");
        let anchor = owner.anchor();
        drop(owner);

        let receipt = accepted.then(|| MockOwners::receipt(&p, step));
        let encoded = encode_frame(&p, step, receipt.as_ref(), 1, anchor.head_digest)
            .expect("encode a structurally valid frame");
        let decoded = decode_frame(&encoded[4..], 1, anchor.head_digest, &p)
            .expect("the complete frame has a correct hash and binding");
        assert_eq!(decoded.step, step);
        assert_eq!(decoded.accepted, receipt);

        let mut raw = reopen(&file);
        raw.seek(SeekFrom::End(0)).expect("seek");
        raw.write_all(&encoded).expect("append invalid transition");
        raw.sync_all().expect("sync");
        drop(raw);
        let before = std::fs::read(file.path()).expect("read complete invalid journal");

        assert!(matches!(
            CellSplitExecutionOwnerV1::recover(reopen(&file), p, anchor),
            Err(CellSplitErrorV1::Corrupt)
        ));
        assert_eq!(
            std::fs::read(file.path()).expect("read rejected journal"),
            before
        );
    }
}

#[test]
fn pending_migration_requires_valid_readback_and_never_reexecutes_after_lost_ack() {
    let file = NamedTempFile::new().expect("temp ledger");
    let p = plan();
    let mut owner =
        CellSplitExecutionOwnerV1::bootstrap(reopen(&file), p.clone()).expect("bootstrap");
    let mut owners = MockOwners {
        fail_observe_once: Some(CellSplitStepV1::StateMigration),
        ..Default::default()
    };
    assert_eq!(
        owner.drive(&mut owners),
        Err(CellSplitErrorV1::Indeterminate)
    );
    assert_eq!(owner.progress().accepted_steps, 1);
    assert!(!owner.progress().completed);
    let attempts = vec![
        CellSplitStepV1::ArtifactCas,
        CellSplitStepV1::StateMigration,
    ];
    assert_eq!(owners.attempts, attempts);
    let anchor = owner.anchor();
    assert_eq!(
        owners.anchors.get(&anchor.sequence),
        Some(&anchor.head_digest)
    );
    drop(owner);

    let mut recovered =
        CellSplitExecutionOwnerV1::recover(reopen(&file), p.clone(), anchor).expect("recover");
    owners.fail_observe_once = Some(CellSplitStepV1::StateMigration);
    assert_eq!(
        recovered.drive(&mut owners),
        Err(CellSplitErrorV1::Indeterminate)
    );
    assert_eq!(owners.attempts, attempts);
    assert_eq!(recovered.progress().accepted_steps, 1);
    assert!(!recovered.progress().completed);

    let authentic = owners
        .actual
        .get(&(CellSplitStepV1::StateMigration as u8))
        .expect("mock owner recorded the effect before its acknowledgement was lost")
        .clone();
    let mut wrong_readback = authentic.clone();
    wrong_readback.evidence[0] ^= 1;
    owners
        .actual
        .insert(CellSplitStepV1::StateMigration as u8, wrong_readback);
    assert_eq!(
        recovered.drive(&mut owners),
        Err(CellSplitErrorV1::Conflict)
    );
    assert_eq!(owners.attempts, attempts);
    assert_eq!(recovered.progress().accepted_steps, 1);
    assert!(!recovered.progress().completed);
    assert_eq!(recovered.anchor(), anchor);

    owners
        .actual
        .insert(CellSplitStepV1::StateMigration as u8, authentic);
    owners.install(&p, CellSplitStepV1::IndependentSelection);
    owners.install(&p, CellSplitStepV1::FinalUseReady);
    assert!(
        recovered
            .drive(&mut owners)
            .expect("verified readback")
            .completed
    );
    assert_eq!(
        owners.attempts,
        vec![
            CellSplitStepV1::ArtifactCas,
            CellSplitStepV1::StateMigration,
            CellSplitStepV1::ShadowChild,
            CellSplitStepV1::SupervisorFence,
            CellSplitStepV1::CnsRouteCutover,
        ]
    );
    let terminal_anchor = recovered.anchor();
    drop(recovered);
    let mut cold = CellSplitExecutionOwnerV1::recover(reopen(&file), p, terminal_anchor)
        .expect("recover the acknowledged terminal result");
    assert!(cold.drive(&mut owners).expect("revalidate").completed);
    assert_eq!(owners.attempts.len(), 5);
}
