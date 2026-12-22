//! Process B reopens actual durable owners using independent trusted bootstrap.
//! It contains no fit, sign, publish or adopt operation.
use super::*;
use codex_hepta_agentd::RidgeReadoutHistoryV1;

pub(super) async fn recover(root: &Path, scenario: &str) {
    let value: serde_json::Value =
        serde_json::from_slice(&fs::read(root.join("registered-bootstrap.json")).unwrap()).unwrap();
    assert_eq!(value["phase"], "adopt");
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
    let slot_root = path("slot_root");
    let registration = native::restore_identity(&value["registration"]);
    let public_key: Vec<u8> = serde_json::from_value(value["selector_public_key"].clone()).unwrap();
    let public_key: [u8; 32] = public_key.try_into().unwrap();
    let before_journal = fs::read(slot_root.join("journal")).unwrap();
    assert_eq!(
        before_journal.len() as u64,
        value["journal_prefix_bytes"].as_u64().unwrap()
    );
    assert_eq!(
        Digest32::of_bytes(&before_journal).to_string(),
        value["journal_prefix_digest"].as_str().unwrap()
    );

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
    let trust = config.trust.clone();
    let owner = LearningArtifactOwnerService::open(config).unwrap();
    let initial_registry = owner.registry().snapshot();
    assert_eq!(
        initial_registry.head_digest.to_string(),
        value["artifact_head"].as_str().unwrap()
    );
    let identity = SharedRidgeReadoutRestoreIdentityV3 {
        bytes_digest: value["restore_digest"].as_str().unwrap().parse().unwrap(),
        byte_count: value["restore_bytes"].as_u64().unwrap(),
    };
    let raw = read_shared_ridge_readout_restore_v3(
        File::open(slot_root.join("g3.restore")).unwrap(),
        &identity,
    )
    .unwrap();
    let payload = artifact_root
        .join("payloads")
        .join(value["g3_payload_file"].as_str().unwrap());
    let request = raw
        .publication_request(&mut File::open(&payload).unwrap())
        .unwrap();
    let raw_parent =
        read_shared_ridge_restore_v1(File::open(slot_root.join("g2.restore")).unwrap()).unwrap();
    let parent_payload = artifact_root
        .join("payloads")
        .join(value["g2_payload_file"].as_str().unwrap());
    let parent_request = raw_parent
        .publication_request(&mut File::open(&parent_payload).unwrap())
        .unwrap();
    let publication_ack = owner
        .acknowledged_publication_receipt(&request)
        .unwrap()
        .unwrap();
    let initial_history = RidgeReadoutHistoryV1::recover(
        native::handles(&slot_root),
        &registration.original_binding.slot_id,
    )
    .unwrap();
    assert_eq!(initial_history.binding, registration.original_binding);
    let adoption = initial_history
        .records
        .iter()
        .find(|r| r.kind == RidgeReadoutRecordKindV1::AdoptedG3)
        .unwrap();
    assert_eq!(native::receipt(adoption), value["adoption"]);

    let mut accepted = 0;
    let mut rejected = 0;
    let mut rejection_outcomes = Vec::new();
    if scenario == "live" {
        for registered_g2 in [false, true] {
            let (snapshot, bytes) = saved::owner_files(&artifact_root, &owner, &parent_request);
            let parent = host
                .read_current_published_ridge_parent(
                    &raw_parent.pin,
                    &ledger,
                    &owner,
                    &parent_request,
                    snapshot,
                    bytes,
                    50,
                )
                .await
                .unwrap();
            if registered_g2 {
                let result = host
                    .reopen_registered_ridge_readout_g2_v1(
                        &registration,
                        parent,
                        native::handles(&slot_root),
                        &ledger,
                        native::selector(&trust, public_key),
                        &owner,
                        50,
                    )
                    .await;
                assert!(matches!(
                    result,
                    Err(RegisteredRidgeReadoutErrorV1::RetiredG2)
                ));
            } else {
                let result = host
                    .open_ridge_readout_slot_v1(
                        registration.original_binding.slot_id.clone(),
                        parent,
                        native::handles(&slot_root),
                        &ledger,
                        &owner,
                        50,
                    )
                    .await;
                assert!(matches!(
                    result,
                    Err(RidgeReadoutErrorV1::RegisteredOwnerRequired)
                ));
            }
            rejected += 1;
        }
        let restored = host
            .load_readout_from_restore_v3(
                saved::files(
                    &slot_root,
                    &artifact_root,
                    &owner,
                    &parent_request,
                    &request,
                ),
                &identity,
                &ledger,
                &owner,
                50,
            )
            .await
            .unwrap();
        let mut registered = host
            .reopen_registered_ridge_readout_g3_v1(
                &registration,
                restored,
                native::handles(&slot_root),
                &ledger,
                native::selector(&trust, public_key),
                &owner,
                50,
            )
            .await
            .unwrap();
        assert_eq!(registered.registration_identity(), &registration);
        assert_eq!(
            registered.version().unwrap().epoch(),
            value["g3_epoch"].as_u64().unwrap() + 1
        );
        assert_eq!(
            native::receipt(
                &registered
                    .adoption_receipt(&id("process-g3-adoption"))
                    .unwrap()
            ),
            value["adoption"]
        );
        let before_readback = registered.history();
        let left = registered
            .readback_v1(
                &id("process-g3-left"),
                &id("process-g3-query-left"),
                &[-fixture::Q, 0, 0],
                &owner,
                50,
            )
            .await
            .unwrap();
        let right = registered
            .readback_v1(
                &id("process-g3-right"),
                &id("process-g3-query-right"),
                &[fixture::Q, 0, 0],
                &owner,
                50,
            )
            .await
            .unwrap();
        assert_eq!(saved::output(&left.output), value["left"]);
        assert_eq!(native::receipt(&left.receipt), value["left_receipt"]);
        assert_eq!(saved::output(&right.output), value["right"]);
        assert_eq!(native::receipt(&right.receipt), value["right_receipt"]);
        assert_eq!(registered.history(), before_readback);
        let version = registered.version().unwrap();
        let forwarded = registered
            .execute_v1(
                &version,
                id("process-b-forward"),
                id("process-g3-query-left"),
                &[-fixture::Q, 0, 0],
                &owner,
                50,
            )
            .await
            .unwrap();
        assert_eq!(saved::output(&forwarded.output), value["left"]);
        assert_eq!(
            registered.history().records.len(),
            initial_history.records.len() + 3
        );
        assert_eq!(registered.history().binding, registration.original_binding);
        accepted += 1;
    } else {
        let result = host
            .load_readout_from_restore_v3(
                saved::files(
                    &slot_root,
                    &artifact_root,
                    &owner,
                    &parent_request,
                    &request,
                ),
                &identity,
                &ledger,
                &owner,
                50,
            )
            .await;
        let error = result
            .err()
            .expect("current old/new source withdrawal must deny actual g3 recovery");
        rejection_outcomes.push(serde_json::json!({"case":scenario,"error":error.to_string()}));
        rejected += 1;
        assert_eq!(
            RidgeReadoutHistoryV1::recover(
                native::handles(&slot_root),
                &registration.original_binding.slot_id
            )
            .unwrap(),
            initial_history
        );
    }
    assert_eq!(
        owner.acknowledged_publication_receipt(&request).unwrap(),
        Some(publication_ack)
    );
    assert_eq!(owner.registry().snapshot(), initial_registry);
    assert_eq!(owner.registry().records().len(), 3);
    assert_eq!(owner.status(/*now*/ 50).successful_requests, 0);
    assert_eq!(ledger.witness_frontier().unwrap(), frontier);
    assert_eq!(
        Digest32::of_bytes(&fs::read(slot_root.join("g3.restore")).unwrap()),
        identity.bytes_digest
    );
    assert_eq!(
        Digest32::of_bytes(&fs::read(slot_root.join("g2.restore")).unwrap()).to_string(),
        value["g2_restore_digest"].as_str().unwrap()
    );
    assert_eq!(
        Digest32::of_bytes(&fs::read(&payload).unwrap()).to_string(),
        value["g3_payload_digest"].as_str().unwrap()
    );
    let final_journal = fs::read(slot_root.join("journal")).unwrap();
    assert_eq!(
        &final_journal[..before_journal.len()],
        before_journal.as_slice()
    );
    println!(
        "REGISTERED_READOUT_PROCESS_EVIDENCE {}",
        serde_json::json!({
            "phase":"recover","pid":std::process::id(),"process_a":value["process_a"],"scenario":scenario,
            "accepted":accepted,"rejected":rejected,"artifact_records":owner.registry().records().len(),
            "b_successful_owner_requests":owner.status(/*now*/50).successful_requests,
            "original_payload_sidecars_and_journal_prefix_unchanged":true,
            "ledger_frontier_unchanged":true,"historical_adoption_retained":true,
            "rejection_outcomes":rejection_outcomes,
        })
    );
}
