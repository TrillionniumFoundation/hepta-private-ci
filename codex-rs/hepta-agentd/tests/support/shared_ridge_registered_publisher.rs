//! Process A is allowed to sign, fit, publish, register and adopt. The generated
//! bootstrap is independent trusted test configuration, not sidecar authority.
use super::*;

pub(super) async fn adopt(root: &Path, scenario: &str) {
    let mut r = Ready::new(500).await;
    let files = Files::new();
    let (slot, restore_identity, publish, new_source) = published(&mut r, &files).await;
    let mut registered = r
        .host
        .register_ridge_readout_owner_v1(
            slot,
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let registration = registered.registration_identity().clone();
    let g2 = registered.version().unwrap();
    registered
        .execute_v1(
            &g2,
            id("process-g2-during-fit"),
            id("process-g2-query"),
            &[0, 0, 0],
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let adopted = registered
        .adopt_g3_v1(
            &g2,
            id("process-g3-adoption"),
            cold(&r, &files, &restore_identity, &publish).await,
            native::selection(&r, &publish),
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let g3 = registered.version().unwrap();
    let left = registered
        .execute_v1(
            &g3,
            id("process-g3-left"),
            id("process-g3-query-left"),
            &[-fixture::Q, 0, 0],
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let right = registered
        .execute_v1(
            &g3,
            id("process-g3-right"),
            id("process-g3-query-right"),
            &[fixture::Q, 0, 0],
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(left.output.head_digest, g3.head_digest());
    assert_ne!(
        left.output.head_digest,
        registration.original_binding.head_digest
    );
    let history = registered.history();
    assert_eq!(history.binding, registration.original_binding);
    drop(registered);
    match scenario {
        "live" => {}
        "old_revoked" => {
            r.store
                .revoke_shared_experience(&r.memory_owner, &r.current)
                .await
                .unwrap();
        }
        "new_revoked" => {
            r.store
                .revoke_shared_experience(&r.memory_owner, &new_source)
                .await
                .unwrap();
        }
        _ => panic!("unknown C5 scenario"),
    }
    let withdrawal = write_dataset_withdrawal_snapshot_beneath(
        root,
        "readout-withdrawals.snapshot",
        r.owner.withdrawal_registry(),
        digest("readout-restore-withdrawal-binding-v3"),
    )
    .unwrap();
    let frontier = r.experiment.owner.witness_frontier().unwrap();
    let journal = fs::read(files.root.path().join("journal")).unwrap();
    let value = serde_json::json!({
        "phase":"adopt", "process_a":std::process::id(), "scenario":scenario,
        "memory_root":r._root.path().join("fleet").canonicalize().unwrap(), "ledger_root":r.experiment._files.root,
        "artifact_root":r.publication.directory.path(), "slot_root":files.root.path(),
        "old_parameter_scope":fixture::profile().parameter_scope().unwrap(),
        "registration":native::identity(&registration), "selector_public_key":native::selector_key().as_slice(),
        "restore_digest":restore_identity.bytes_digest.to_string(), "restore_bytes":restore_identity.byte_count,
        "g2_restore_digest":Digest32::of_bytes(&fs::read(files.root.path().join("g2.restore")).unwrap()).to_string(),
        "g3_payload_digest":g3.head_digest().to_string(),
        "g3_payload_file":format!("{}-{}.bin",publish.operation_id,g3.head_digest()),
        "g2_payload_file":format!("{}-{}.bin",r.request.operation_id,registration.original_binding.head_digest),
        "journal_prefix_bytes":journal.len(), "journal_prefix_digest":Digest32::of_bytes(&journal).to_string(),
        "journal_records":history.records.len(), "g3_epoch":g3.epoch(), "adoption":native::receipt(&adopted),
        "ledger_trust":bootstrap::capture(&r.experiment.owner),
        "ledger_sequence":frontier.anchor.sequence, "ledger_head":frontier.anchor.chain_digest.to_string(),
        "artifact_head":r.owner.registry().snapshot().head_digest.to_string(),
        "public_key":r.publication.config.trust.writer_signers[0].verifying_key.as_slice(),
        "writer_lease_signature":r.publication.config.writer_lease.signature.as_slice(),
        "withdrawal_file":"readout-withdrawals.snapshot",
        "withdrawal":{"head":withdrawal.head_digest.to_string(),"file":withdrawal.file_digest.to_string(),
            "records":withdrawal.records,"bytes":withdrawal.encoded_bytes},
        "left":saved::output(&left.output),"left_receipt":native::receipt(&left.receipt),
        "right":saved::output(&right.output),"right_receipt":native::receipt(&right.receipt),
    });
    assert_eq!(
        native::restore_identity(&value["registration"]),
        registration
    );
    let config = saved::owner_config(root, &value);
    assert_eq!(config.trust, r.publication.config.trust);
    assert_eq!(config.writer_lease, r.publication.config.writer_lease);
    assert_eq!(config.storage_binding, r.publication.config.storage_binding);
    let Ready {
        _root,
        store,
        experiment,
        host,
        publication,
        owner,
        ..
    } = r;
    drop(host);
    assert_eq!(Arc::strong_count(&store), 1);
    Arc::try_unwrap(store)
        .unwrap_or_else(|_| panic!("process A still retains another Memory owner"))
        .close()
        .await;
    drop(owner);
    let Experiment { _files, owner, .. } = experiment;
    drop(owner);
    assert!(_files.root.starts_with(root));
    std::mem::forget(_files);
    assert!(_root.keep().starts_with(root));
    assert!(publication.directory.keep().starts_with(root));
    assert!(files.root.keep().starts_with(root));
    saved::staged(&root.join("registered-bootstrap.json"), |mut file| {
        file.write_all(&serde_json::to_vec(&value).unwrap())
            .unwrap();
        file.sync_all().unwrap();
    });
    println!(
        "REGISTERED_READOUT_PROCESS_EVIDENCE {}",
        serde_json::json!({
            "phase":"adopt","pid":std::process::id(),"scenario":scenario,
            "adoption":value["adoption"],"artifact_records":3,
        })
    );
}
