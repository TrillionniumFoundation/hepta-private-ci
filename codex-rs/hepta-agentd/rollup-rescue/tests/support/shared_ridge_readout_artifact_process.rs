//! Process A may grant, sign, fit and publish. B is a separate no-sign module.
use super::*;

#[path = "shared_ridge_readout_artifact_consumer.rs"]
mod consumer;
pub(super) use consumer::consume;

pub(super) async fn publish(root: &Path, scenario: &str) {
    let mut r = Ready::new(500).await;
    let files = Files::new();
    let (mut slot, descendant, mut candidate, new_source) = changed(&mut r, &files).await;
    let old_receipt = r.owner.current_registry_view(/*now*/ 50).unwrap().receipt();
    saved::staged(&root.join("g2.restore"), |file| {
        write_shared_ridge_restore_v1(file, &r.pin, &r.request).unwrap()
    });
    let publish = request(&r, &candidate);
    // Persist the complete claims before a publication can become acknowledged.
    let identity = saved::staged(&root.join("g3.restore"), |file| {
        write_shared_ridge_readout_restore_v3(file, &candidate, &publish).unwrap()
    });
    ordinary_readout(&r, &mut slot).await;
    let acknowledged = slot
        .publish_descendant_readout_artifact_v3(
            &slot.version().unwrap(),
            &mut candidate,
            &descendant,
            &r.experiment.owner,
            &mut r.owner,
            publish.clone(),
        )
        .await
        .unwrap();
    assert_eq!(
        candidate.publication_history(&r.owner, &publish).unwrap(),
        Some(acknowledged)
    );
    assert_eq!(r.owner.registry().records().len(), 3);
    let mut restored = r
        .host
        .load_readout_from_restore_v3(
            saved::files(
                root,
                &r.publication.config.root,
                &r.owner,
                &r.request,
                &publish,
            ),
            &identity,
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let left = restored
        .host
        .predict_descendant_readout_candidate_v3(
            &mut restored.candidate,
            &r.experiment.owner,
            &r.owner,
            id("g3-cold-left"),
            &[-fixture::Q, 0, 0],
            50,
        )
        .await
        .unwrap();
    let right = restored
        .host
        .predict_descendant_readout_candidate_v3(
            &mut restored.candidate,
            &r.experiment.owner,
            &r.owner,
            id("g3-cold-right"),
            &[fixture::Q, 0, 0],
            50,
        )
        .await
        .unwrap();
    assert_eq!(left.head_digest, candidate.pin().head_digest);
    assert_eq!(right.head_digest, candidate.pin().head_digest);
    assert_ne!(left.head_digest, r.pin.artifact.numerical.head_digest);
    let raw = read_shared_ridge_readout_restore_v3(
        File::open(root.join("g3.restore")).unwrap(),
        &identity,
    )
    .unwrap();
    let (_, mut payload) = r.publication.parameter_files(&r.owner, &publish);
    let reconstructed = raw.publication_request(&mut payload).unwrap();
    assert_eq!(
        (
            &reconstructed.operation_id,
            &reconstructed.admission,
            &reconstructed.payload,
            &reconstructed.signed_current_head,
            reconstructed.expected_registry_predecessor_head,
            reconstructed.now
        ),
        (
            &publish.operation_id,
            &publish.admission,
            &publish.payload,
            &publish.signed_current_head,
            publish.expected_registry_predecessor_head,
            publish.now
        )
    );
    drop(restored);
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
        _ => panic!("unknown C4 scenario"),
    }
    let withdrawal = write_dataset_withdrawal_snapshot_beneath(
        root,
        "readout-withdrawals.snapshot",
        r.owner.withdrawal_registry(),
        digest("readout-restore-withdrawal-binding-v3"),
    )
    .unwrap();
    let frontier = r.experiment.owner.witness_frontier().unwrap();
    let value = serde_json::json!({
        "phase": "publish", "process_a": std::process::id(), "scenario": scenario,
        "memory_root": r._root.path().join("fleet").canonicalize().unwrap(), "ledger_root": r.experiment._files.root,
        "artifact_root": r.publication.directory.path(),
        "old_parameter_scope": fixture::profile().parameter_scope().unwrap(),
        "restore_digest": identity.bytes_digest.to_string(), "restore_bytes": identity.byte_count,
        "g2_restore_digest": Digest32::of_bytes(&fs::read(root.join("g2.restore")).unwrap()).to_string(),
        "g3_payload_digest": candidate.pin().head_digest.to_string(),
        "g3_payload_file": format!("{}-{}.bin", publish.operation_id, candidate.pin().head_digest),
        "g2_payload_file": format!("{}-{}.bin", r.request.operation_id, r.pin.artifact.numerical.head_digest),
        "old_snapshot_file": format!("{}-{}.snapshot", old_receipt.head_digest, old_receipt.file_digest),
        "ledger_trust": bootstrap::capture(&r.experiment.owner),
        "ledger_sequence": frontier.anchor.sequence, "ledger_head": frontier.anchor.chain_digest.to_string(),
        "artifact_head": r.owner.registry().snapshot().head_digest.to_string(),
        "public_key": r.publication.config.trust.writer_signers[0].verifying_key.as_slice(),
        "writer_lease_signature": r.publication.config.writer_lease.signature.as_slice(),
        "withdrawal_file": "readout-withdrawals.snapshot",
        "withdrawal": {"head": withdrawal.head_digest.to_string(), "file": withdrawal.file_digest.to_string(),
            "records": withdrawal.records, "bytes": withdrawal.encoded_bytes},
        "left": saved::output(&left), "right": saved::output(&right),
    });
    let reconstructed = saved::owner_config(root, &value);
    assert_eq!(reconstructed.trust, r.publication.config.trust);
    assert_eq!(
        reconstructed.writer_lease,
        r.publication.config.writer_lease
    );
    assert_eq!(
        reconstructed.storage_binding,
        r.publication.config.storage_binding
    );
    drop(slot);
    drop(descendant);
    drop(candidate);
    drop(payload);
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
    saved::staged(&root.join("readout-bootstrap.json"), |mut file| {
        file.write_all(&serde_json::to_vec(&value).unwrap())
            .unwrap();
        file.sync_all().unwrap();
    });
    println!(
        "READOUT_ARTIFACT_PROCESS_EVIDENCE {}",
        serde_json::json!({
            "phase": "publish", "pid": std::process::id(), "scenario": scenario,
            "artifact_records": 3, "restore_digest": identity.bytes_digest.to_string(),
        })
    );
}
