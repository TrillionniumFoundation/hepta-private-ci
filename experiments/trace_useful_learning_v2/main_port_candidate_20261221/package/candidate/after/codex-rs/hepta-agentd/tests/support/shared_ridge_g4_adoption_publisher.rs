//! Process A legitimately grants, signs, fits, publishes and actually adopts g4.
use super::*;

pub(super) async fn adopt(root: &Path, scenario: &str) {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
    let g3 = owner.version().unwrap();
    let (fit, source4) = fitted(&s, &mut owner, "process-g4-publication").await;
    let SharedRidgeReadoutBuildOutcomeV4::Candidate(mut candidate) = owner.build_descendant_readout_artifact_v4(&g3, fit, &s.r.owner, 50).await.unwrap()
        else { panic!("process A requires changed g4"); };
    let request = request4(&s.r, &candidate);
    let identity = save4(&s, &candidate, &request);
    let receipt = owner.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
    assert_eq!(candidate.publication_history(&s.r.owner, &request).unwrap(), Some(receipt));
    assert_eq!(owner.version().unwrap(), g3);
    let registration = owner.registration_identity().clone();
    let adoption = owner.adopt_g4_v1(&g3, id("process-g4-adoption"), load4(&s, &request, &identity).await.unwrap(),
        native::selection(&s.r, &request), &s.r.owner, 50).await.unwrap();
    let g4 = owner.version().unwrap();
    let left = owner.execute_v1(&g4, id("process-g4-left"), id("g4-cold-left"),
        &[-fixture::Q, 0, 0], &s.r.owner, 50).await.unwrap();
    let right = owner.execute_v1(&g4, id("process-g4-right"), id("g4-cold-right"),
        &[fixture::Q, 0, 0], &s.r.owner, 50).await.unwrap();
    assert_eq!(left.output.head_digest, candidate.pin().head_digest);
    assert_eq!(right.output.head_digest, candidate.pin().head_digest);
    let journal = fs::read(s.files.root.path().join("journal")).unwrap();
    let witness = fs::read(s.files.root.path().join("witness")).unwrap();
    drop(owner);
    match scenario {
        "live" => {},
        "old_revoked" => { s.r.store.revoke_shared_experience(&s.r.memory_owner, &s.r.current).await.unwrap(); },
        "g3_revoked" => { s.r.store.revoke_shared_experience(&s.r.memory_owner, &s.g3_source).await.unwrap(); },
        "g4_revoked" => { s.r.store.revoke_shared_experience(&s.r.memory_owner, &source4).await.unwrap(); },
        _ => panic!("unknown g4 scenario"),
    }
    let withdrawal = write_dataset_withdrawal_snapshot_beneath(root, "readout-withdrawals.snapshot",
        s.r.owner.withdrawal_registry(), digest("readout-restore-withdrawal-binding-v3")).unwrap();
    let frontier = s.r.experiment.owner.witness_frontier().unwrap();
    let payload_files = [
        format!("{}-{}.bin",s.r.request.operation_id,s.r.pin.artifact.numerical.head_digest),
        format!("{}-{}.bin",s.publish.operation_id,g3.head_digest()),
        format!("{}-{}.bin",request.operation_id,candidate.pin().head_digest),
    ];
    let original_inputs = input_manifest(&nine_input_paths(s.files.root.path(),
        &s.r.publication.config.root, &s.r.owner, payload_files.each_ref().map(String::as_str)));
    saved::staged(&root.join("a-nine-input-files.json"), |mut file| {
        file.write_all(&serde_json::to_vec_pretty(&original_inputs).unwrap()).unwrap(); file.sync_all().unwrap();
    });
    let value = serde_json::json!({
        "phase":"adopt-g4", "process_a":std::process::id(), "scenario":scenario,
        "memory_root":s.r._root.path(), "ledger_root":s.r.experiment._files.root,
        "artifact_root":s.r.publication.directory.path(), "slot_root":s.files.root.path(),
        "nine_input_files":original_inputs,
        "old_parameter_scope":fixture::profile().parameter_scope().unwrap(),
        "restore_digest":identity.bytes_digest.to_string(), "restore_bytes":identity.byte_count,
        "g3_restore_digest":s.identity.bytes_digest.to_string(), "g3_restore_bytes":s.identity.byte_count,
        "g2_restore_digest":Digest32::of_bytes(&fs::read(s.files.root.path().join("g2.restore")).unwrap()).to_string(),
        "g4_payload_digest":candidate.pin().head_digest.to_string(),
        "g4_payload_file":format!("{}-{}.bin",request.operation_id,candidate.pin().head_digest),
        "g3_payload_digest":g3.head_digest().to_string(),
        "g3_payload_file":format!("{}-{}.bin",s.publish.operation_id,g3.head_digest()),
        "g2_payload_file":format!("{}-{}.bin",s.r.request.operation_id,s.r.pin.artifact.numerical.head_digest),
        "journal_bytes":journal.len(), "journal_digest":Digest32::of_bytes(&journal).to_string(),
        "ledger_trust":bootstrap::capture(&s.r.experiment.owner),
        "ledger_sequence":frontier.anchor.sequence,"ledger_head":frontier.anchor.chain_digest.to_string(),
        "artifact_head":s.r.owner.registry().snapshot().head_digest.to_string(),
        "public_key":s.r.publication.config.trust.writer_signers[0].verifying_key.as_slice(),
        "writer_lease_signature":s.r.publication.config.writer_lease.signature.as_slice(),
        "withdrawal_file":"readout-withdrawals.snapshot",
        "withdrawal":{"head":withdrawal.head_digest.to_string(),"file":withdrawal.file_digest.to_string(),
            "records":withdrawal.records,"bytes":withdrawal.encoded_bytes},
        "left":saved::output(&left.output),"right":saved::output(&right.output),
        "left_receipt":native::receipt(&left.receipt),"right_receipt":native::receipt(&right.receipt),
        "registration":native::identity(&registration),"selector_public_key":native::selector_key().as_slice(),
        "adoption":native::receipt(&adoption),"g4_epoch":g4.epoch(),
        "witness_digest":Digest32::of_bytes(&witness).to_string(),"witness_bytes":witness.len(),
    });
    let config = saved::owner_config(root, &value);
    assert_eq!(config.trust, s.r.publication.config.trust);
    assert_eq!(config.writer_lease, s.r.publication.config.writer_lease);
    assert_eq!(config.storage_binding, s.r.publication.config.storage_binding);
    drop(candidate);
    let Setup { r, files, .. } = s;
    let Ready { _root, store, experiment, host, publication, owner, .. } = r;
    drop(host);
    assert_eq!(Arc::strong_count(&store), 1);
    Arc::try_unwrap(store).unwrap_or_else(|_| panic!("A retained another actual Memory owner")).close().await;
    drop(owner);
    let Experiment { _files, owner, .. } = experiment;
    drop(owner);
    assert!(_files.root.starts_with(root)); std::mem::forget(_files);
    assert!(_root.keep().starts_with(root));
    assert!(publication.directory.keep().starts_with(root));
    assert!(files.root.keep().starts_with(root));
    saved::staged(&root.join("g4-adoption-bootstrap.json"), |mut file| {
        file.write_all(&serde_json::to_vec(&value).unwrap()).unwrap(); file.sync_all().unwrap();
    });
    println!("G4_ADOPTION_PROCESS_EVIDENCE {}", serde_json::json!({
        "phase":"adopt","pid":std::process::id(),"scenario":scenario,"artifact_records":4,
        "restore_digest":identity.bytes_digest.to_string(),"actual_runtime_generation":4,
        "nine_input_files":value["nine_input_files"],
    }));
}
