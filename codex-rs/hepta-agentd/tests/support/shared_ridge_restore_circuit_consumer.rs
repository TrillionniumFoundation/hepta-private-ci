//! Process B is restore-and-route only. No fitting, publication or signing.
//! Owner paths, trust and the original lease come from trusted test bootstrap,
//! independently of the untrusted restore envelope.

use super::*;
use codex_hepta_types::Generation;

pub(super) fn trusted_owner_config(
    root: &Path,
    entry: &serde_json::Value,
) -> LearningArtifactOwnerServiceConfigV1 {
    let artifact_root = PathBuf::from(entry["artifact_root"].as_str().unwrap());
    assert!(artifact_root.starts_with(root));
    let empty = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("dataset-authority"),
        registry_id: id("withdrawals"),
        scope_id: id("scope"),
    });
    let scope = empty.scope_digest().unwrap();
    let key: Vec<u8> = serde_json::from_value(entry["public_key"].clone()).unwrap();
    let verifying_key: [u8; 32] = key.try_into().unwrap();
    let signature: Vec<u8> =
        serde_json::from_value(entry["writer_lease_signature"].clone()).unwrap();
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("owner-authority"),
        verifying_key,
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: 1,
        expires_at: 10_000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("learning-artifacts"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(/*value*/ 1).unwrap(),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let writer_lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("writer-lease"),
        producer_id: id("ridge-trainer"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("owner-authority"),
        signing_key_digest: Digest32::of_bytes(&verifying_key),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 10,
        expires_at: 1_000,
        signature: signature.try_into().unwrap(),
    };
    let saved = &entry["withdrawal"];
    let withdrawal_registry = read_dataset_withdrawal_snapshot(
        File::open(root.join(entry["withdrawal_file"].as_str().unwrap())).unwrap(),
        DatasetWithdrawalSnapshotReceiptV1 {
            binding: digest("circuit-restore-withdrawal-binding"),
            scope_digest: scope,
            head_digest: saved["head"].as_str().unwrap().parse().unwrap(),
            file_digest: saved["file"].as_str().unwrap().parse().unwrap(),
            records: saved["records"].as_u64().unwrap().try_into().unwrap(),
            encoded_bytes: saved["bytes"].as_u64().unwrap().try_into().unwrap(),
        },
    )
    .unwrap();
    LearningArtifactOwnerServiceConfigV1 {
        root: artifact_root,
        trust,
        writer_lease,
        required_current_head: None,
        withdrawal_registry,
        storage_binding: digest("shared-terminal-owner-binding"),
        now: 50,
    }
}

struct Reopened {
    cell_id: StableId,
    ledger: LedgerWriter,
    artifacts: LearningArtifactOwnerService,
    memory: Arc<CognitiveStore>,
    current: SharedExperienceUseV1,
    request: LearningArtifactPublishRequestV1,
}

pub(super) async fn consume(root: &Path, scenario: &str) {
    let bootstrap: serde_json::Value =
        serde_json::from_slice(&fs::read(root.join("circuit-bootstrap.json")).unwrap()).unwrap();
    assert_eq!(bootstrap["scenario"], scenario);
    assert_eq!(bootstrap["phase"], "publish");
    assert_ne!(bootstrap["process_a"], std::process::id());
    let entries = bootstrap["members"].as_array().unwrap();
    assert_eq!(entries.len(), 3);
    let mut reopened = Vec::new();
    let mut members = Vec::new();
    for (entry, expected_cell) in entries.iter().zip(["router", "child-a", "child-b"]) {
        assert_eq!(entry["cell"], expected_cell);
        let ledger_root = PathBuf::from(entry["ledger_root"].as_str().unwrap());
        let memory_root = PathBuf::from(entry["memory_root"].as_str().unwrap());
        assert!(ledger_root.starts_with(root));
        assert!(memory_root.is_absolute());
        assert!(
            memory_root
                .canonicalize()
                .unwrap()
                .starts_with(root.canonicalize().unwrap())
        );
        let files = ManuallyDrop::new(Fixture { root: ledger_root });
        let witness =
            LedgerWitnessStore::recover(files.file("witness"), digest("production-ledger-binding"))
                .unwrap();
        let frontier = witness.frontier().unwrap();
        drop(witness);
        let durable = DurableLedger::recover(
            files.file("ledger"),
            digest("production-ledger-binding"),
            /*limit*/ 64,
            LedgerRecovery::Acknowledged(frontier.anchor),
        )
        .unwrap();
        let witness =
            LedgerWitnessStore::recover(files.file("witness"), digest("production-ledger-binding"))
                .unwrap();
        let ledger = LedgerWriter::from_durable(
            durable,
            witness,
            bootstrap::restore(&entry["ledger_trust"]),
            &files.directory(),
            &files.directory(),
        )
        .unwrap();
        assert_eq!(
            frontier.anchor.sequence,
            entry["ledger_sequence"].as_u64().unwrap()
        );
        assert_eq!(
            frontier.anchor.chain_digest.to_string(),
            entry["ledger_head"].as_str().unwrap()
        );

        let fleet = HeptaFleetRoot::parse(memory_root).unwrap().layout();
        let memory = Arc::new(
            CognitiveStore::open(&fleet.agent(&AgentId::parse(OWNER).unwrap()))
                .await
                .unwrap(),
        );
        let agent = AgentId::parse(CONSUMER).unwrap();
        let consumer =
            FederationConsumerAccess::new(agent.clone(), Sha256Digest::for_bytes(b"workspace"));
        let scope = entry["parameter_scope"].as_str().unwrap().to_owned();
        let policy = Sha256Digest::parse(entry["policy_id"].as_str().unwrap()).unwrap();
        let current = memory
            .read_shared_experience(
                &consumer,
                &policy,
                &SharedExperiencePurposeV1::Replay {
                    parameter_scope: scope.clone(),
                    artifact_consumer: agent.clone(),
                },
            )
            .await
            .unwrap();
        let replay =
            AgentdSharedReplayHostV1::new(memory.clone(), consumer, scope.clone(), agent).unwrap();
        let owner_config = trusted_owner_config(root, entry);
        let artifact_root = owner_config.root.clone();
        let artifacts = LearningArtifactOwnerService::open(owner_config).unwrap();
        assert_eq!(
            artifacts.registry().snapshot().head_digest.to_string(),
            entry["artifact_head"].as_str().unwrap()
        );
        assert_eq!(artifacts.registry().records().len(), 2);
        let sidecar_path = root.join(entry["sidecar"].as_str().unwrap());
        let sidecar = read_shared_ridge_restore_v1(File::open(&sidecar_path).unwrap()).unwrap();
        assert_eq!(sidecar.pin.profile.cell_id(), &id(expected_cell));
        assert_eq!(sidecar.pin.profile.parameter_scope().unwrap(), scope);
        let payload_path = artifact_root
            .join("payloads")
            .join(entry["payload_file"].as_str().unwrap());
        let request = sidecar
            .publication_request(&mut File::open(&payload_path).unwrap())
            .unwrap();
        assert!(
            artifacts
                .acknowledged_publication_receipt(&request)
                .unwrap()
                .is_some()
        );
        let snapshot = artifacts
            .current_registry_view(/*now*/ 50)
            .unwrap()
            .receipt();
        let snapshot_path = artifact_root.join("registries").join(format!(
            "{}-{}.snapshot",
            snapshot.head_digest, snapshot.file_digest,
        ));
        let model = replay
            .load_ridge_from_restore_v1(
                File::open(&sidecar_path).unwrap(),
                &ledger,
                &artifacts,
                File::open(snapshot_path).unwrap(),
                File::open(payload_path).unwrap(),
                /*now*/ 50,
            )
            .await
            .unwrap();
        members.push(SharedRidgeCircuitMemberV1 { replay, model });
        reopened.push(Reopened {
            cell_id: id(expected_cell),
            ledger,
            artifacts,
            memory,
            current,
            request,
        });
    }
    let initial_frontiers = reopened
        .iter()
        .map(|head| head.ledger.witness_frontier().unwrap())
        .collect::<Vec<_>>();
    let initial_registries = reopened
        .iter()
        .map(|head| head.artifacts.registry().snapshot())
        .collect::<Vec<_>>();
    let initial_acks = reopened
        .iter()
        .map(|head| {
            head.artifacts
                .acknowledged_publication_receipt(&head.request)
                .unwrap()
        })
        .collect::<Vec<_>>();
    let current_owners = reopened
        .iter()
        .map(|head| SharedRidgeCircuitOwnersV1 {
            cell_id: head.cell_id.clone(),
            ledger: &head.ledger,
            artifacts: &head.artifacts,
        })
        .collect::<Vec<_>>();
    let router = members.remove(0);
    let branches = ["route-a", "route-b"]
        .into_iter()
        .zip(members)
        .map(|(edge, member)| SharedRidgeCircuitBranchV1 {
            edge_id: id(edge),
            member,
        })
        .collect();
    let mut circuit = LoadedSharedRidgeCircuitV1::bind(
        config(),
        router,
        branches,
        &current_owners,
        /*now*/ 50,
    )
    .await
    .unwrap();
    let automation_root = PathBuf::from(bootstrap["automation_root"].as_str().unwrap());
    assert!(automation_root.starts_with(root));
    let agent = AgentId::parse(CONSUMER).unwrap();
    let layout = HeptaFleetRoot::parse(automation_root)
        .unwrap()
        .layout()
        .agent(&agent);
    let mut store = AutomationStore::open(&layout).await.unwrap();
    let fence = TaskFlowFence::new(agent, "restored-circuit-host", 1, 1, "restored-fence").unwrap();
    let input = circuit
        .prepare_input(id("restored-circuit-request"), &[-8 * Q, 0, 0])
        .unwrap();
    let definition = circuit.definition();
    store
        .register_circuit_definition_v2(definition, /*registered_at_ms*/ 10)
        .await
        .unwrap();
    let digest = Sha256Digest::for_bytes(b"qualified-fleet-lease");
    let lease = CircuitFleetLeaseRefV1 {
        allocation_id: "test-allocation".into(),
        host_id: "test-host".into(),
        host_generation: 1,
        authority_epoch: 1,
        lease_generation: 1,
        expires_at_ms: 10_000,
        semantic_digest: digest.clone(),
        verified_use_witness_digest: digest.clone(),
        resource_profile_digest: definition.resource_profile_digest.clone(),
        remaining_projection_digest: digest,
    };
    let run = "restored-circuit-run";
    store
        .start_circuit_run_v2(
            run,
            definition,
            input.input_digest(),
            &lease,
            /*now_ms*/ 10,
        )
        .await
        .unwrap();
    let claimed = store
        .claim_next_circuit_activation_v2(
            run, &fence, /*now_ms*/ 10, /*lease_duration_ms*/ 100,
        )
        .await
        .unwrap()
        .unwrap();
    let frame = circuit
        .commit_decision(
            &store,
            &current_owners,
            run,
            claimed.activation_id,
            &fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let attempt = frame.decision_attempt().clone();
    let acknowledged = frame.acknowledged_decision().clone();
    store.close().await;
    store = AutomationStore::open(&layout).await.unwrap();
    assert_eq!(
        attempt.read_acknowledgement(&store).await.unwrap(),
        Some(acknowledged.clone())
    );
    match scenario {
        "live" => {}
        "revoke_after_decide" => {
            let selected = &reopened[1];
            selected
                .memory
                .revoke_shared_experience(
                    &CognitiveAccess::agent_private(AgentId::parse(OWNER).unwrap()),
                    &selected.current,
                )
                .await
                .unwrap();
        }
        _ => panic!("unknown scenario"),
    }
    let result = circuit
        .evaluate_selected(&store, &current_owners, frame, TIME)
        .await;
    let advisory_returned = match scenario {
        "live" => {
            let result = result.unwrap();
            assert_eq!(result.acknowledged_decision, acknowledged);
            assert_eq!(result.selected_edge, id("route-a"));
            assert_eq!(result.output_action_ids, vec![id("read"), id("abstain")]);
            let output = result.child_output.unwrap();
            assert_eq!(output.cell_id, id("child-a"));
            assert!(output.action_logits_q24[0] > output.action_logits_q24[1]);
            assert_eq!(
                result.acknowledged_exit.state,
                CircuitActivationStateV2::Completed
            );
            assert_eq!(
                store.circuit_run_v2(run).await.unwrap().unwrap().state,
                CircuitRunStateV2::Succeeded
            );
            true
        }
        "revoke_after_decide" => {
            let error = result
                .err()
                .expect("current source withdrawal must discard the advisory");
            assert_eq!(error.acknowledged_decision(), Some(&acknowledged));
            assert!(error.acknowledged_exit().is_none());
            assert!(
                matches!(error, SharedRidgeCircuitErrorV1::AfterDecide { source, .. }
                if matches!(*source, SharedRidgeCircuitErrorV1::Source(_)))
            );
            let child = store.circuit_activation_v2(run, 2).await.unwrap().unwrap();
            assert_eq!(child.state, CircuitActivationStateV2::Ready);
            assert!(child.completion.is_none());
            assert!(
                circuit
                    .prepare_input(id("closed-restored-circuit"), &[0, 0, 0])
                    .is_err()
            );
            false
        }
        _ => panic!("unknown scenario"),
    };
    assert!(store.circuit_activation_v2(run, 3).await.unwrap().is_none());
    assert_eq!(
        attempt.read_acknowledgement(&store).await.unwrap(),
        Some(acknowledged)
    );
    let mut owner_requests = Vec::new();
    for (index, head) in reopened.iter().enumerate() {
        assert_eq!(
            head.ledger.witness_frontier().unwrap(),
            initial_frontiers[index]
        );
        assert_eq!(
            head.artifacts.registry().snapshot(),
            initial_registries[index]
        );
        assert_eq!(head.artifacts.registry().records().len(), 2);
        assert_eq!(
            head.artifacts
                .acknowledged_publication_receipt(&head.request)
                .unwrap(),
            initial_acks[index]
        );
        let successful = head.artifacts.status(/*now*/ 50).successful_requests;
        assert_eq!(successful, 0);
        owner_requests.push(successful);
        let sidecar = root.join(entries[index]["sidecar"].as_str().unwrap());
        assert_eq!(
            Digest32::of_bytes(&fs::read(sidecar).unwrap()).to_string(),
            entries[index]["sidecar_digest"].as_str().unwrap()
        );
    }
    store.close().await;
    println!(
        "CIRCUIT_RESTORE_PROCESS_EVIDENCE {}",
        serde_json::json!({
            "phase": "consume", "scenario": scenario, "pid": std::process::id(),
            "process_a": bootstrap["process_a"], "loaded_members": reopened.len(),
            "advisory_returned": advisory_returned,
            "b_successful_owner_requests": owner_requests,
            "ledger_and_artifacts_unchanged": true,
            "source_revocations": usize::from(scenario == "revoke_after_decide"),
            "process_b_mode": "restore-and-route-only"
        })
    );
}
