//! Process B opens original durable owners and nine original files only.
//! No signer, fitter, publication, registration or adoption operation appears.
use super::*;

pub(super) async fn consume(root: &Path, scenario: &str) {
    let value: serde_json::Value = serde_json::from_slice(&fs::read(root.join("g4-bootstrap.json")).unwrap()).unwrap();
    assert_eq!(value["phase"], "publish-g4"); assert_eq!(value["scenario"], scenario);
    assert_ne!(value["process_a"], std::process::id());
    let path = |field: &str| { let p = PathBuf::from(value[field].as_str().unwrap()); assert!(p.starts_with(root)); p };
    let slot_root = path("slot_root");
    let ledger_files = ManuallyDrop::new(Fixture { root: path("ledger_root") });
    let witness = LedgerWitnessStore::recover(ledger_files.file("witness"), digest("production-ledger-binding")).unwrap();
    let frontier = witness.frontier().unwrap(); drop(witness);
    let durable = DurableLedger::recover(ledger_files.file("ledger"), digest("production-ledger-binding"),
        64, LedgerRecovery::Acknowledged(frontier.anchor)).unwrap();
    let witness = LedgerWitnessStore::recover(ledger_files.file("witness"), digest("production-ledger-binding")).unwrap();
    let ledger = LedgerWriter::from_durable(durable, witness, bootstrap::restore(&value["ledger_trust"]),
        &ledger_files.directory(), &ledger_files.directory()).unwrap();
    assert_eq!(frontier.anchor.sequence, value["ledger_sequence"].as_u64().unwrap());
    assert_eq!(frontier.anchor.chain_digest.to_string(), value["ledger_head"].as_str().unwrap());
    let fleet = HeptaFleetRoot::parse(path("memory_root")).unwrap().layout();
    let store = Arc::new(CognitiveStore::open(&fleet.agent(
        &AgentId::parse("00000000-0000-4000-8000-000000000021").unwrap())).await.unwrap());
    let agent = AgentId::parse("00000000-0000-4000-8000-000000000022").unwrap();
    let host = AgentdSharedReplayHostV1::new(store,
        FederationConsumerAccess::new(agent.clone(), Sha256Digest::for_bytes(b"workspace")),
        value["old_parameter_scope"].as_str().unwrap().to_owned(), agent).unwrap();
    let config = saved::owner_config(root, &value);
    let artifact_root = config.root.clone();
    let owner = LearningArtifactOwnerService::open(config).unwrap();
    let initial_registry = owner.registry().snapshot();
    assert_eq!(initial_registry.head_digest.to_string(), value["artifact_head"].as_str().unwrap());
    assert_eq!(owner.registry().records().len(), 4);
    let inputs = nine_input_paths(&slot_root, &artifact_root, &owner, [
        value["g2_payload_file"].as_str().unwrap(), value["g3_payload_file"].as_str().unwrap(),
        value["g4_payload_file"].as_str().unwrap(),
    ]);
    let inputs_before = input_manifest(&inputs);
    assert_eq!(inputs_before, value["nine_input_files"]);
    saved::staged(&root.join("b-nine-input-files-before.json"), |mut file| {
        file.write_all(&serde_json::to_vec_pretty(&inputs_before).unwrap()).unwrap(); file.sync_all().unwrap();
    });
    let expected = SharedRidgeReadoutRestoreIdentityV4 {
        bytes_digest:value["restore_digest"].as_str().unwrap().parse().unwrap(), byte_count:value["restore_bytes"].as_u64().unwrap(),
    };
    let expected3 = SharedRidgeReadoutRestoreIdentityV3 {
        bytes_digest:value["g3_restore_digest"].as_str().unwrap().parse().unwrap(), byte_count:value["g3_restore_bytes"].as_u64().unwrap(),
    };
    let payload_path = artifact_root.join("payloads").join(value["g4_payload_file"].as_str().unwrap());
    let raw = read_shared_ridge_readout_restore_v4(input_file(&inputs, "g4.restore"), &expected).unwrap();
    let request = raw.publication_request(&mut input_file(&inputs, "g4.payload")).unwrap();
    let raw3 = read_shared_ridge_readout_restore_v3(input_file(&inputs, "g3.restore"), &expected3).unwrap();
    assert_eq!(raw3.pin, raw.pin.predecessor_pin);
    let request3 = raw3.publication_request(&mut input_file(&inputs, "g3.payload")).unwrap();
    let raw2 = read_shared_ridge_restore_v1(input_file(&inputs, "g2.restore")).unwrap();
    let request2 = raw2.publication_request(&mut input_file(&inputs, "g2.payload")).unwrap();
    assert_eq!(request3.admission.validated_manifest, raw.pin.predecessor_manifest);
    assert_eq!(request2.admission.validated_manifest, raw3.pin.predecessor_manifest);
    let ack = owner.acknowledged_publication_receipt(&request).unwrap().unwrap();
    let files = nine_files(&inputs);
    let result = host.load_readout_from_restore_v4(files, &expected, &ledger, &owner, 50).await;
    let (accepted, rejected) = if scenario == "live" {
        let mut restored = result.unwrap();
        let left = restored.host.predict_descendant_readout_candidate_v4(&mut restored.candidate, &ledger, &owner,
            id("g4-cold-left"), &[-fixture::Q, 0, 0], 50).await.unwrap();
        let right = restored.host.predict_descendant_readout_candidate_v4(&mut restored.candidate, &ledger, &owner,
            id("g4-cold-right"), &[fixture::Q, 0, 0], 50).await.unwrap();
        assert_eq!(saved::output(&left), value["left"]); assert_eq!(saved::output(&right), value["right"]);
        assert_eq!(left.head_digest, raw.pin.head_digest); assert_eq!(right.head_digest, raw.pin.head_digest);
        assert_eq!(restored.candidate.manifest().unwrap(), &request.admission.validated_manifest);
        (1, 0)
    } else {
        let error = result.err().expect("a revoked real source must deny the cold candidate");
        match scenario {
            "g4_revoked" => assert!(matches!(error, RidgeReadoutPublicationErrorV4::Source(_))),
            _ => assert!(matches!(error, RidgeReadoutPublicationErrorV4::Ancestor(_))),
        }
        (0, 1)
    };
    assert_eq!(owner.acknowledged_publication_receipt(&request).unwrap(), Some(ack));
    assert_eq!(owner.registry().snapshot(), initial_registry);
    assert_eq!(owner.status(50).successful_requests, 0);
    assert_eq!(ledger.witness_frontier().unwrap(), frontier);
    let inputs_after = input_manifest(&inputs);
    assert_eq!(inputs_after, inputs_before);
    assert_eq!(inputs_after, value["nine_input_files"]);
    saved::staged(&root.join("b-nine-input-files-after.json"), |mut file| {
        file.write_all(&serde_json::to_vec_pretty(&inputs_after).unwrap()).unwrap(); file.sync_all().unwrap();
    });
    assert_eq!(Digest32::of_bytes(&fs::read(slot_root.join("g4.restore")).unwrap()), expected.bytes_digest);
    assert_eq!(Digest32::of_bytes(&fs::read(slot_root.join("g3.restore")).unwrap()), expected3.bytes_digest);
    assert_eq!(Digest32::of_bytes(&fs::read(slot_root.join("g2.restore")).unwrap()).to_string(), value["g2_restore_digest"]);
    assert_eq!(Digest32::of_bytes(&fs::read(&payload_path).unwrap()).to_string(), value["g4_payload_digest"]);
    let journal = fs::read(slot_root.join("journal")).unwrap();
    assert_eq!(journal.len() as u64, value["journal_bytes"].as_u64().unwrap());
    assert_eq!(Digest32::of_bytes(&journal).to_string(), value["journal_digest"]);
    println!("G4_PUBLICATION_PROCESS_EVIDENCE {}", serde_json::json!({
        "phase":"consume","pid":std::process::id(),"process_a":value["process_a"],"scenario":scenario,
        "accepted":accepted,"rejected":rejected,"artifact_records":owner.registry().records().len(),
        "b_successful_owner_requests":owner.status(50).successful_requests,
        "original_payload_and_sidecars_unchanged":true,"historical_ack_retained":true,
        "ledger_frontier_unchanged":true,"journal_unchanged":true,
        "nine_input_files":inputs_after,"all_nine_input_files_unchanged":true,
        "distinct_input_paths":inputs.iter().map(|(_, path)| path).collect::<std::collections::BTreeSet<_>>().len(),
    }));
}
