//! Process B verifies original signed bootstrap, opens durable owners and loads.
//! This module contains no signer, fitter, publication or adoption call.
use super::*;

pub(in super::super) async fn consume(root: &Path, scenario: &str) {
    let value: serde_json::Value =
        serde_json::from_slice(&fs::read(root.join("readout-bootstrap.json")).unwrap()).unwrap();
    assert_eq!(value["phase"], "publish");
    assert_eq!(value["scenario"], scenario);
    assert_ne!(value["process_a"], std::process::id());
    let path = |field: &str| {
        let path = PathBuf::from(value[field].as_str().unwrap());
        assert!(path.is_absolute());
        assert!(
            path.canonicalize()
                .unwrap()
                .starts_with(root.canonicalize().unwrap())
        );
        path
    };
    let ledger_files = ManuallyDrop::new(Fixture {
        root: path("ledger_root"),
    });
    let witness = LedgerWitnessStore::recover(
        ledger_files.file("witness"),
        digest("production-ledger-binding"),
    )
    .unwrap();
    let frontier = witness.frontier().unwrap();
    drop(witness);
    let durable = DurableLedger::recover(
        ledger_files.file("ledger"),
        digest("production-ledger-binding"),
        /*limit*/ 64,
        LedgerRecovery::Acknowledged(frontier.anchor),
    )
    .unwrap();
    let witness = LedgerWitnessStore::recover(
        ledger_files.file("witness"),
        digest("production-ledger-binding"),
    )
    .unwrap();
    let ledger = LedgerWriter::from_durable(
        durable,
        witness,
        bootstrap::restore(&value["ledger_trust"]),
        &ledger_files.directory(),
        &ledger_files.directory(),
    )
    .unwrap();
    assert_eq!(
        frontier.anchor.sequence,
        value["ledger_sequence"].as_u64().unwrap()
    );
    assert_eq!(
        frontier.anchor.chain_digest.to_string(),
        value["ledger_head"].as_str().unwrap()
    );
    let fleet = HeptaFleetRoot::parse(path("memory_root")).unwrap().layout();
    let store = Arc::new(
        CognitiveStore::open(
            &fleet.agent(&AgentId::parse("00000000-0000-4000-8000-000000000021").unwrap()),
        )
        .await
        .unwrap(),
    );
    let agent = AgentId::parse("00000000-0000-4000-8000-000000000022").unwrap();
    let host = AgentdSharedReplayHostV1::new(
        store,
        FederationConsumerAccess::new(agent.clone(), Sha256Digest::for_bytes(b"workspace")),
        value["old_parameter_scope"].as_str().unwrap().to_owned(),
        agent,
    )
    .unwrap();
    let config = saved::owner_config(root, &value);
    let artifact_root = config.root.clone();
    let owner = LearningArtifactOwnerService::open(config).unwrap();
    let initial_registry = owner.registry().snapshot();
    assert_eq!(
        initial_registry.head_digest.to_string(),
        value["artifact_head"].as_str().unwrap()
    );
    assert_eq!(owner.registry().records().len(), 3);
    let identity = SharedRidgeReadoutRestoreIdentityV3 {
        bytes_digest: value["restore_digest"].as_str().unwrap().parse().unwrap(),
        byte_count: value["restore_bytes"].as_u64().unwrap(),
    };
    let raw = read_shared_ridge_readout_restore_v3(
        File::open(root.join("g3.restore")).unwrap(),
        &identity,
    )
    .unwrap();
    let payload_path = artifact_root
        .join("payloads")
        .join(value["g3_payload_file"].as_str().unwrap());
    let request = raw
        .publication_request(&mut File::open(&payload_path).unwrap())
        .unwrap();
    let raw_parent =
        read_shared_ridge_restore_v1(File::open(root.join("g2.restore")).unwrap()).unwrap();
    let parent_payload = artifact_root
        .join("payloads")
        .join(value["g2_payload_file"].as_str().unwrap());
    let parent_request = raw_parent
        .publication_request(&mut File::open(&parent_payload).unwrap())
        .unwrap();
    let ack = owner
        .acknowledged_publication_receipt(&request)
        .unwrap()
        .unwrap();
    let result = host
        .load_readout_from_restore_v3(
            saved::files(root, &artifact_root, &owner, &parent_request, &request),
            &identity,
            &ledger,
            &owner,
            50,
        )
        .await;
    let mut accepted = 0;
    let mut rejected = 0;
    let mut outcomes = Vec::new();
    if scenario == "live" {
        let mut restored = result.unwrap();
        let left = restored
            .host
            .predict_descendant_readout_candidate_v3(
                &mut restored.candidate,
                &ledger,
                &owner,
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
                &ledger,
                &owner,
                id("g3-cold-right"),
                &[fixture::Q, 0, 0],
                50,
            )
            .await
            .unwrap();
        assert_eq!(saved::output(&left), value["left"]);
        assert_eq!(saved::output(&right), value["right"]);
        assert_eq!(left.head_digest, raw.pin.head_digest);
        assert_eq!(right.head_digest, raw.pin.head_digest);
        drop(restored);
        accepted += 1;
        let mut changed = fs::read(root.join("g3.restore")).unwrap();
        // Last field is the last original new-scope evidence signature. Keep
        // the envelope canonical and deliberately update its expected byte pin:
        // the real signature/owner check, not just hashing, must reject it.
        *changed.last_mut().unwrap() ^= 1;
        assert!(decode_shared_ridge_readout_restore_v3(&changed).is_ok());
        saved::staged(&root.join("changed-signature.restore"), |mut file| {
            file.write_all(&changed).unwrap();
            file.sync_all().unwrap();
        });
        let changed_identity = SharedRidgeReadoutRestoreIdentityV3 {
            bytes_digest: Digest32::of_bytes(&changed),
            byte_count: changed.len() as u64,
        };
        let mut files = saved::files(root, &artifact_root, &owner, &parent_request, &request);
        files.candidate_restore = File::open(root.join("changed-signature.restore")).unwrap();
        let error = host
            .load_readout_from_restore_v3(files, &changed_identity, &ledger, &owner, 50)
            .await
            .err()
            .expect("invalid saved signature must be rejected by actual owners");
        assert!(matches!(
            &error,
            codex_hepta_agentd::RidgeReadoutPublicationErrorV3::Source(_)
        ));
        outcomes.push(
            serde_json::json!({"case":"changed-signature-repinned","error":error.to_string()}),
        );
        rejected += 1;

        let mut files = saved::files(root, &artifact_root, &owner, &parent_request, &request);
        files.candidate_snapshot = File::open(
            artifact_root
                .join("registries")
                .join(value["old_snapshot_file"].as_str().unwrap()),
        )
        .unwrap();
        let error = host
            .load_readout_from_restore_v3(files, &identity, &ledger, &owner, 50)
            .await
            .err()
            .expect("a real older registry snapshot cannot replace the current snapshot");
        assert!(matches!(
            &error,
            codex_hepta_agentd::RidgeReadoutPublicationErrorV3::Artifact(_)
        ));
        outcomes
            .push(serde_json::json!({"case":"different-real-snapshot","error":error.to_string()}));
        rejected += 1;

        let mut files = saved::files(root, &artifact_root, &owner, &parent_request, &request);
        files.candidate_payload = File::open(&parent_payload).unwrap();
        let error = host
            .load_readout_from_restore_v3(files, &identity, &ledger, &owner, 50)
            .await
            .err()
            .expect("actual g2 payload cannot replace the original g3 payload");
        assert!(matches!(
            &error,
            codex_hepta_agentd::RidgeReadoutPublicationErrorV3::Restore(_)
        ));
        outcomes
            .push(serde_json::json!({"case":"different-real-payload","error":error.to_string()}));
        rejected += 1;
    } else {
        let error = result
            .err()
            .expect("revoked original or descendant grant must deny cold load");
        assert!(matches!(
            &error,
            codex_hepta_agentd::RidgeReadoutPublicationErrorV3::Source(_)
        ));
        outcomes.push(serde_json::json!({"case":scenario,"error":error.to_string()}));
        rejected += 1;
    }
    assert_eq!(
        owner.acknowledged_publication_receipt(&request).unwrap(),
        Some(ack)
    );
    assert_eq!(owner.registry().snapshot(), initial_registry);
    assert_eq!(owner.registry().records().len(), 3);
    assert_eq!(owner.status(/*now*/ 50).successful_requests, 0);
    assert_eq!(ledger.witness_frontier().unwrap(), frontier);
    assert_eq!(
        Digest32::of_bytes(&fs::read(root.join("g3.restore")).unwrap()),
        identity.bytes_digest
    );
    assert_eq!(
        Digest32::of_bytes(&fs::read(root.join("g2.restore")).unwrap()).to_string(),
        value["g2_restore_digest"].as_str().unwrap()
    );
    assert_eq!(
        Digest32::of_bytes(&fs::read(&payload_path).unwrap()).to_string(),
        value["g3_payload_digest"].as_str().unwrap()
    );
    println!(
        "READOUT_ARTIFACT_PROCESS_EVIDENCE {}",
        serde_json::json!({
            "phase":"consume", "pid":std::process::id(), "process_a":value["process_a"], "scenario":scenario,
            "accepted":accepted, "rejected":rejected, "artifact_records":owner.registry().records().len(),
            "b_successful_owner_requests":owner.status(/*now*/ 50).successful_requests,
            "original_payload_and_sidecar_unchanged":true, "historical_ack_retained":true,
            "ledger_frontier_unchanged":true, "rejection_outcomes":outcomes,
        })
    );
}
