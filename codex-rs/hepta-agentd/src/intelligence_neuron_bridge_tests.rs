//! Runs the real canonical chain, feature adapter and durable owner. The final
//! RunStart fence is injected explicitly here; daemon boot/Fleet authentication
//! and a deployed model are not claimed by these protocol integration checks.

use super::*;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::WitnessStoreError;
use std::assert_eq;
use std::sync::atomic::Ordering;

#[path = "intelligence_neuron_bridge_test_support.rs"]
mod owner_support;
use owner_support::*;

#[tokio::test]
async fn actual_owner_ready_commits_once_and_recovers_bound_files() {
    let value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let owner = OwnerFixture::new(&value.request.snapshot);
    let runner = runner(&value, owner.directory.path().join("authority.json"), now);
    let before = owner.bytes();
    let observed = Arc::new(Mutex::new(Observations::default()));
    let root = owner.directory.path();
    let fleet = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet")).unwrap();
    let agent_id =
        codex_hepta_contracts::AgentId::parse("00000000-0000-4000-8000-000000000079").unwrap();
    let layout = fleet.layout().agent(&agent_id);
    let body_generation = value.request.snapshot.body_generation().get();
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: body_generation - 1,
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: codex_hepta_fleet::ResourceBudget::local_default(),
        layout,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        value.request.run_id.as_str(),
        1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.objective_digest = value.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = value.request.snapshot.authority_epoch();
    record.snapshot.generation = body_generation;
    record.snapshot.fence_digest = Digest32::from_str(&crate::state::objective_run_fence(
        &identity,
        body_generation,
    ))
    .unwrap();
    record.admission.deadline_unix_micros = (now + 60_000) * 1000;
    let inputs = owned_inputs(
        &owner,
        value.inputs,
        Mode::Valid,
        observed.clone(),
        now,
        None,
    );
    let crate::intelligence_staged::AgentdOwnerInputPlanV1::Staged { inputs, .. } = inputs else {
        unreachable!()
    };
    let provider = Arc::new(PlanOnlyProvider {
        plan: Mutex::new(Some(crate::AgentdStagedIntelligenceInvocationV1 {
            request: value.request,
            inputs,
            intuition_product: None,
            semantic_prediction: None,
        })),
    });
    // Execute the actual ordinary provider dispatch/validation and preparation
    // entry, then the same commit method invoked by the daemon's Ready arm.
    let plan = runner
        .build_invocation(provider, identity.clone(), record.clone())
        .await
        .unwrap();
    plan.validate(&identity, &record).unwrap();
    let parts = plan.into_parts();
    let outcome = runner
        .prepare_plan_for_run_start(&record, parts.request, parts.inputs)
        .await
        .unwrap();
    let AgentdIntelligenceProductOutcomeV1::Ready(mut prepared) = outcome else {
        panic!("owned Ready")
    };
    assert_eq!(owner.bytes(), before);
    assert_eq!(owner.owner.current_anchor().unwrap(), None);
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
    assert!(prepared.neural_state().is_none());
    assert!(prepared.committed_neuron().is_none());
    let mut duplicate = prepared.clone();
    let mut checks = 0;
    let commit_started = std::time::Instant::now();
    let receipt = runner
        .commit_prepared_neuron(&mut prepared, || {
            checks += 1;
            Ok(())
        })
        .unwrap()
        .expect("owner committed");
    let timing = serde_json::json!({"scope":"protocol fixture, not performance comparison", "execution_before_witness_us":receipt.tick.resource_receipt.execution_micros, "witness_cas_ns":owner.witness_elapsed_nanos.load(Ordering::SeqCst), "commit_wall_us":commit_started.elapsed().as_micros()});
    println!("{timing}");
    assert_eq!(checks, 2);
    assert_eq!(prepared.committed_neuron(), Some(&receipt));
    assert!(!receipt.tick.abstain);
    assert_eq!(receipt.tick.tick_id, prepared.envelope.run_id);
    assert_eq!(
        receipt.tick.checkpoint_after,
        prepared.envelope.neural_receipt_digest
    );
    assert_eq!(receipt.signal.signals_q24, vec![2 * Q24, 0, 0, 0, 0]);
    assert!(!receipt.signal.authority.grants_any());
    let anchor = JournalAnchor {
        sequence: 1,
        checkpoint_digest: receipt.tick.checkpoint_after,
    };
    assert_eq!(owner.owner.current_anchor().unwrap(), Some(anchor));
    let committed = owner.bytes();
    assert_ne!(committed.0, before.0);
    assert_ne!(committed.1, before.1);
    assert!(matches!(
        runner.commit_prepared_neuron(&mut duplicate, || Ok(())),
        Err(crate::AgentdNeuronBridgeErrorV1::AlreadyConsumed)
    ));
    assert_eq!(owner.bytes(), committed);
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
    assert_eq!(observed.lock().unwrap().calls, vec!["neural", "evaluation"]);
    drop(owner.owner);
    let witness = FileAnchorWitnessStore::open(
        file(owner.directory.path(), "witness"),
        owner.scope,
        generation(1),
        /*max_records*/ 16,
    )
    .unwrap();
    assert_eq!(witness.current().unwrap(), Some(anchor));
    let recovered = NeuronRuntime::recover_bound_v2(
        file(owner.directory.path(), "journal"),
        file(owner.directory.path(), "binding"),
        owner.scope,
        /*max_records*/ 16,
        owner.binding,
        anchor,
        witness,
    )
    .unwrap();
    assert_eq!(recovered.current_anchor().unwrap(), Some(anchor));
    let checkpoint = recovered
        .canonical_checkpoint(&receipt.tick, /*expires_unix_ms*/ 10_000)
        .unwrap();
    assert_eq!(checkpoint.logical_sequence, anchor.sequence);
    assert_eq!(
        checkpoint.temporal_state_digest,
        receipt.signal.temporal_state_digest
    );
}

#[tokio::test]
async fn modified_envelope_and_snapshot_cannot_consume_ready_capability() {
    let value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let owner = OwnerFixture::new(&value.request.snapshot);
    let runner = runner(&value, owner.directory.path().join("authority.json"), now);
    let inputs = owned_inputs(
        &owner,
        value.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(mut prepared) =
        prepare(&runner, value.request, inputs).await.unwrap()
    else {
        panic!("Ready")
    };
    let before = owner.bytes();
    let mut changed = prepared.clone();
    // Stored envelope_digest is deliberately unchanged: compare the full value.
    changed.envelope.context_receipt_digest = digest("substituted context after Ready");
    assert!(matches!(
        runner.commit_prepared_neuron(&mut changed, || Ok(())),
        Err(crate::AgentdNeuronBridgeErrorV1::Binding)
    ));
    let mut changed = prepared.clone();
    changed.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: prepared.snapshot.objective_digest(),
        authority_epoch: prepared.snapshot.authority_epoch(),
        body_generation: prepared.snapshot.body_generation(),
        configuration_digest: digest("substituted configuration"),
        revocation_frontier_digest: prepared.snapshot.revocation_frontier_digest(),
        owner_bindings: value.owners,
    })
    .unwrap();
    assert!(matches!(
        runner.commit_prepared_neuron(&mut changed, || Ok(())),
        Err(crate::AgentdNeuronBridgeErrorV1::Binding)
    ));
    assert_eq!(owner.bytes(), before);
    assert!(
        runner
            .commit_prepared_neuron(&mut prepared, || Ok(()))
            .unwrap()
            .is_some()
    );
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn authority_rotation_run_start_rejection_and_deadline_prevent_owner_publication() {
    for failure in ["authority", "run_start", "deadline"] {
        let mut value = staged_fixture();
        let now = wall_clock_ms().unwrap();
        let owner = OwnerFixture::new(&value.request.snapshot);
        let path = owner.directory.path().join("authority.json");
        let runner = runner(&value, path.clone(), now);
        let frontier = value.request.snapshot.revocation_frontier_digest();
        let inputs = owned_inputs(
            &owner,
            value.inputs,
            Mode::Valid,
            Arc::new(Mutex::new(Observations::default())),
            now,
            None,
        );
        let AgentdIntelligenceProductOutcomeV1::Ready(mut prepared) =
            prepare(&runner, value.request, inputs).await.unwrap()
        else {
            panic!("Ready")
        };
        let before = owner.bytes();
        if failure == "authority" {
            value
                .owners
                .iter_mut()
                .find(|owner| owner.owner_id.as_str() == "neuron.runtime")
                .unwrap()
                .generation = generation(8);
            write_authority_file(&path, &value.owners, frontier);
        }
        if failure == "deadline" {
            prepared.run_snapshot.deadline_ms = now.saturating_sub(1);
        }
        let result = runner.commit_prepared_neuron(&mut prepared, || {
            if failure == "run_start" {
                Err(crate::AgentdError::GenerationFenced(
                    "fixture generation changed".into(),
                ))
            } else {
                Ok(())
            }
        });
        assert!(matches!(
            (failure, result),
            (
                "authority",
                Err(crate::AgentdNeuronBridgeErrorV1::Authority(_))
            ) | (
                "run_start",
                Err(crate::AgentdNeuronBridgeErrorV1::RunStart(_))
            ) | (
                "deadline",
                Err(crate::AgentdNeuronBridgeErrorV1::ReadyExpired)
            )
        ));
        assert_eq!(owner.bytes(), before);
        assert_eq!(owner.owner.current_anchor().unwrap(), None);
        assert!(prepared.committed_neuron().is_none());
        assert!(matches!(
            runner.commit_prepared_neuron(&mut prepared, || Ok(())),
            Err(crate::AgentdNeuronBridgeErrorV1::AlreadyConsumed)
        ));
    }
}

#[tokio::test]
async fn late_error_abstention_and_slow_path_leave_preparation_unpublished() {
    for disposition in ["error", "abstain", "slow"] {
        let mut value = staged_fixture();
        match disposition {
            "abstain" => value.inputs.intuition_request.candidates[0].hard_veto = true,
            "slow" => value.inputs.intuition_request.risk_class = RiskClass::High,
            _ => {}
        }
        let intuition = &mut value.inputs.intuition_request;
        intuition.completeness.candidate_set_digest =
            canonical_candidate_set_digest_v1(&intuition.candidates).unwrap();
        intuition.completeness.canonical_order_digest =
            canonical_candidate_order_digest_v1(&intuition.candidates).unwrap();
        let now = wall_clock_ms().unwrap();
        let owner = OwnerFixture::new(&value.request.snapshot);
        let runner = runner(&value, owner.directory.path().join("authority.json"), now);
        let before = owner.bytes();
        let observed = Arc::new(Mutex::new(Observations::default()));
        let inputs = owned_inputs(
            &owner,
            value.inputs,
            Mode::EvaluationUnavailable,
            observed.clone(),
            now,
            None,
        );
        let result = prepare(&runner, value.request, inputs).await;
        assert!(matches!(
            (disposition, result),
            (
                "error",
                Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::PortFailure {
                        stage: CanonicalStageV1::EvaluationAdmitted,
                        class: CanonicalPortFailureClassV1::Unavailable,
                        ..
                    }
                ))
            ) | ("abstain", Ok(AgentdIntelligenceProductOutcomeV1::Abstained))
                | ("slow", Ok(AgentdIntelligenceProductOutcomeV1::SlowPath))
        ));
        assert_eq!(owner.bytes(), before);
        assert_eq!(owner.owner.current_anchor().unwrap(), None);
        assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn timeout_discards_owned_preparation_even_when_worker_finishes_later() {
    let mut value = staged_fixture();
    value.request.budget = CanonicalBudgetV1 {
        total_micros: 1_000_000,
        objective_micros: 100_000,
        utility_micros: 100_000,
        neural_micros: 100_000,
        prompt_micros: 100_000,
        intuition_micros: 100_000,
        context_micros: 100_000,
        evaluation_micros: 400_000,
    };
    let now = wall_clock_ms().unwrap();
    let owner = OwnerFixture::new(&value.request.snapshot);
    let runner = Arc::new(runner(
        &value,
        owner.directory.path().join("authority.json"),
        now,
    ));
    let before = owner.bytes();
    let observed = Arc::new(Mutex::new(Observations::default()));
    let (release, gate) = std::sync::mpsc::sync_channel(1);
    let inputs = owned_inputs(
        &owner,
        value.inputs,
        Mode::Valid,
        observed.clone(),
        now,
        Some(gate),
    );
    let worker_runner = runner.clone();
    let task = tokio::spawn(async move { prepare(&worker_runner, value.request, inputs).await });
    timeout(Duration::from_secs(5), async {
        while observed.lock().unwrap().calls.len() < 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    assert_eq!(owner.bytes(), before);
    assert!(matches!(
        timeout(Duration::from_secs(5), task)
            .await
            .unwrap()
            .unwrap(),
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    release.send(()).unwrap();
    timeout(Duration::from_secs(5), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    assert_eq!(owner.bytes(), before);
    assert_eq!(owner.owner.current_anchor().unwrap(), None);
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn owned_request_and_feature_failures_preserve_identity_and_error_class() {
    for (mode, failure, class, calls) in [
        (
            Mode::WrongNeuralPredecessor,
            None,
            CanonicalPortFailureClassV1::Rejected,
            0,
        ),
        (
            Mode::Valid,
            Some(codex_hepta_neuron::NeuronModelError::Unavailable),
            CanonicalPortFailureClassV1::Unavailable,
            1,
        ),
        (
            Mode::Valid,
            Some(codex_hepta_neuron::NeuronModelError::Indeterminate),
            CanonicalPortFailureClassV1::Indeterminate,
            1,
        ),
    ] {
        let value = staged_fixture();
        let now = wall_clock_ms().unwrap();
        let owner = OwnerFixture::new(&value.request.snapshot);
        *owner.model_failure.lock().unwrap() = failure;
        let runner = runner(&value, owner.directory.path().join("authority.json"), now);
        let before = owner.bytes();
        let inputs = owned_inputs(
            &owner,
            value.inputs,
            mode,
            Arc::new(Mutex::new(Observations::default())),
            now,
            None,
        );
        assert!(
            matches!(prepare(&runner, value.request, inputs).await, Err(AgentdIntelligenceProductError::Canonical(CanonicalIntelligenceError::PortFailure { stage: CanonicalStageV1::NeuralSignalCollected, class: actual, .. })) if actual == class)
        );
        assert_eq!(owner.bytes(), before);
        assert_eq!(owner.calls.load(Ordering::SeqCst), calls);
    }
}

#[tokio::test]
async fn witness_uncertainty_is_explicitly_reconciled_without_readmitting_expired_ready() {
    let mut value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let owner = OwnerFixture::new(&value.request.snapshot);
    let runner = runner(&value, owner.directory.path().join("authority.json"), now);
    let before = owner.bytes();
    let frontier = value.request.snapshot.revocation_frontier_digest();
    let inputs = owned_inputs(
        &owner,
        value.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(mut prepared) =
        prepare(&runner, value.request, inputs).await.unwrap()
    else {
        panic!("Ready")
    };
    prepared.run_snapshot.deadline_ms = wall_clock_ms().unwrap() + 100;
    let original_deadline = prepared.run_snapshot.deadline_ms;
    owner.fail_next.store(true, Ordering::SeqCst);
    let error: crate::AgentdError = runner
        .commit_prepared_neuron(&mut prepared, || Ok(()))
        .unwrap_err()
        .into();
    let crate::AgentdError::NeuronBridge(error) = error else {
        panic!("typed owner error")
    };
    let crate::AgentdNeuronBridgeErrorV1::PendingWitness {
        error,
        mut recovery,
    } = *error
    else {
        panic!("pending recovery ticket")
    };
    assert!(matches!(
        error,
        NeuronRuntimeError::WitnessAfterCommit {
            error: WitnessStoreError::Unavailable,
            ..
        }
    ));
    let anchor = recovery.anchor();
    assert_eq!(recovery.envelope(), &prepared.envelope);
    assert_eq!(recovery.input().unwrap().tick_id, prepared.envelope.run_id);
    assert!(prepared.committed_neuron().is_none());
    assert_eq!(owner.owner.current_anchor().unwrap(), Some(anchor));
    assert_eq!(anchor.sequence, 1);
    let journal_after = owner.bytes().0;
    assert_ne!(journal_after, before.0);
    assert_eq!(owner.bytes().1, before.1);
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
    assert_eq!(owner.witness_calls.load(Ordering::SeqCst), 1);
    assert!(matches!(
        runner.commit_prepared_neuron(&mut prepared, || Ok(())),
        Err(crate::AgentdNeuronBridgeErrorV1::AlreadyConsumed)
    ));
    assert!(matches!(
        runner.rollover_neuron(
            &owner.owner,
            file(owner.directory.path(), "pending-successor"),
            /*max_records*/ 16
        ),
        Err(crate::AgentdNeuronBridgeErrorV1::Runtime(
            NeuronRuntimeError::PendingReconciliation
        ))
    ));
    assert_eq!(
        std::fs::metadata(owner.directory.path().join("pending-successor"))
            .unwrap()
            .len(),
        0
    );
    // A differently current authority source cannot settle the frozen owner.
    value
        .owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "neuron.runtime")
        .unwrap()
        .generation = generation(8);
    let changed_path = owner.directory.path().join("changed-authority.json");
    write_authority_file(&changed_path, &value.owners, frontier);
    let changed_runner =
        AgentdIntelligenceProductRunnerV1::new(changed_path, authority_verifier()).unwrap();
    assert!(matches!(
        changed_runner.reconcile_neuron_pending(&mut recovery),
        Err(crate::AgentdNeuronBridgeErrorV1::Authority(_))
    ));
    assert_eq!(owner.witness_calls.load(Ordering::SeqCst), 1);
    assert!(recovery.input().is_some());
    tokio::time::sleep(Duration::from_millis(150)).await;
    assert!(wall_clock_ms().unwrap() >= original_deadline);
    owner.fail_next.store(true, Ordering::SeqCst);
    assert!(matches!(
        runner.reconcile_neuron_pending(&mut recovery),
        Err(crate::AgentdNeuronBridgeErrorV1::Runtime(
            NeuronRuntimeError::WitnessAfterCommit { .. }
        ))
    ));
    assert!(recovery.input().is_some());
    assert_eq!(owner.bytes().1, before.1);
    let acknowledged = runner.reconcile_neuron_pending(&mut recovery).unwrap();
    assert_eq!(acknowledged.tick.checkpoint_after, anchor.checkpoint_digest);
    assert!(recovery.input().is_none());
    assert!(prepared.committed_neuron().is_none());
    assert!(matches!(
        runner.reconcile_neuron_pending(&mut recovery),
        Err(crate::AgentdNeuronBridgeErrorV1::AlreadyConsumed)
    ));
    assert_eq!(owner.witness_calls.load(Ordering::SeqCst), 3);
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
    assert_eq!(owner.bytes().0, journal_after);
    assert_ne!(owner.bytes().1, before.1);
}

#[tokio::test]
async fn concurrent_clones_commit_once_and_downstream_rejection_retains_receipt() {
    let value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let owner = OwnerFixture::new(&value.request.snapshot);
    let runner = runner(&value, owner.directory.path().join("authority.json"), now);
    let inputs = owned_inputs(
        &owner,
        value.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) =
        prepare(&runner, value.request, inputs).await.unwrap()
    else {
        panic!("Ready")
    };
    let barrier = std::sync::Barrier::new(2);
    let results = std::thread::scope(|scope| {
        let mut first = prepared.clone();
        let mut second = prepared.clone();
        let runner = &runner;
        let barrier = &barrier;
        let a = scope.spawn(move || {
            barrier.wait();
            runner.commit_prepared_neuron(&mut first, || Ok(()))
        });
        let b = scope.spawn(move || {
            barrier.wait();
            runner.commit_prepared_neuron(&mut second, || Ok(()))
        });
        [a.join().unwrap(), b.join().unwrap()]
    });
    assert_eq!(
        results
            .iter()
            .filter(|result| matches!(result, Ok(Some(_))))
            .count(),
        1
    );
    assert_eq!(
        results
            .iter()
            .filter(|result| matches!(
                result,
                Err(crate::AgentdNeuronBridgeErrorV1::AlreadyConsumed)
            ))
            .count(),
        1
    );
    let receipt = results.into_iter().find_map(Result::ok).flatten().unwrap();
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        owner.owner.current_anchor().unwrap(),
        Some(JournalAnchor {
            sequence: 1,
            checkpoint_digest: receipt.tick.checkpoint_after
        })
    );
    let published = owner.bytes();
    let mut coordinator = product_test_coordinator();
    let snapshot = prepared.run_snapshot();
    // A real downstream owner rejects this otherwise complete snapshot at its
    // own deadline. The neuron publication already acknowledged remains real.
    let rejected = coordinator.start_run(
        snapshot.deadline_ms,
        crate::RunSnapshot {
            run_id: snapshot.run_id,
            request_digest: snapshot.request_digest,
            objective_digest: snapshot.objective_digest,
            body_digest: snapshot.body_digest,
            artifact_set_digest: snapshot.artifact_set_digest,
            authority_epoch: snapshot.authority_epoch,
            generation: snapshot.generation,
            fence_digest: snapshot.fence_digest,
            deadline_ms: snapshot.deadline_ms,
        },
    );
    assert!(matches!(
        &rejected,
        Err(crate::AgentRunError::InvalidDeadline)
    ));
    let source = rejected.map_err(crate::state::run_error);
    let message = source.as_ref().unwrap_err().to_string();
    let error =
        crate::neuron_canonical_ready::finish_neuron_admission(source, Some(receipt.clone()))
            .unwrap_err();
    let crate::AgentdError::NeuronBridge(error) = error else {
        panic!("typed publication failure")
    };
    let crate::AgentdNeuronBridgeErrorV1::AdmissionAfterCommit {
        receipt: retained,
        source,
    } = *error
    else {
        panic!("retain receipt")
    };
    assert_eq!(*retained, receipt);
    assert_eq!(source.to_string(), message);
    assert_eq!(owner.bytes(), published);
    assert_eq!(coordinator.active_run_count(), 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn blocked_model_cannot_block_an_existing_ready_admission_thread() {
    let value = staged_fixture();
    let now = wall_clock_ms().unwrap();
    let owner = OwnerFixture::new(&value.request.snapshot);
    let runner = Arc::new(runner(
        &value,
        owner.directory.path().join("authority.json"),
        now,
    ));
    let inputs = owned_inputs(
        &owner,
        value.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(mut ready) =
        prepare(&runner, value.request, inputs).await.unwrap()
    else {
        panic!("Ready")
    };
    let before = owner.bytes();
    let (release, gate) = std::sync::mpsc::sync_channel(1);
    *owner.model_gate.lock().unwrap() = Some(gate);
    let second = staged_fixture();
    let second_inputs = owned_inputs(
        &owner,
        second.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    let worker_runner = runner.clone();
    let worker =
        tokio::spawn(async move { prepare(&worker_runner, second.request, second_inputs).await });
    timeout(Duration::from_secs(5), async {
        while owner.calls.load(Ordering::SeqCst) < 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    let commit_runner = runner.clone();
    let mut admission = tokio::task::spawn_blocking(move || {
        commit_runner.commit_prepared_neuron(&mut ready, || Ok(()))
    });
    let before_release = timeout(Duration::from_secs(2), &mut admission).await;
    release.send(()).unwrap();
    let AgentdIntelligenceProductOutcomeV1::Ready(mut successor) = worker.await.unwrap().unwrap()
    else {
        panic!("second Ready")
    };
    let result = match before_release {
        Ok(result) => result.unwrap(),
        Err(error) => {
            let _ = admission.await;
            panic!("owner lock blocked Ready: {error}");
        }
    };
    assert!(matches!(
        result,
        Err(crate::AgentdNeuronBridgeErrorV1::Unavailable)
    ));
    assert_eq!(owner.bytes(), before);
    assert_eq!(owner.owner.current_anchor().unwrap(), None);
    assert!(
        runner
            .commit_prepared_neuron(&mut successor, || Ok(()))
            .unwrap()
            .is_some()
    );
    assert_eq!(owner.owner.current_anchor().unwrap().unwrap().sequence, 1);
    assert_eq!(owner.calls.load(Ordering::SeqCst), 2);
}

#[tokio::test]
async fn full_owner_rolls_over_then_recovers_the_real_successor_segment() {
    let value = staged_fixture();
    let snapshot = value.request.snapshot.clone();
    let now = wall_clock_ms().unwrap();
    let owner = OwnerFixture::with_capacity(&snapshot, /*max_records*/ 1);
    let runner = runner(&value, owner.directory.path().join("authority.json"), now);
    let inputs = owned_inputs(
        &owner,
        value.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(mut first) =
        prepare(&runner, value.request, inputs).await.unwrap()
    else {
        panic!("first Ready")
    };
    let first_receipt = runner
        .commit_prepared_neuron(&mut first, || Ok(()))
        .unwrap()
        .unwrap();
    let first_anchor = JournalAnchor {
        sequence: 1,
        checkpoint_digest: first_receipt.tick.checkpoint_after,
    };
    let root_bytes = owner.bytes().0;
    let next_fixture = || {
        let mut next = staged_fixture();
        next.request.run_id = id("run.neuron.next");
        next
    };
    let next = next_fixture();
    let next_inputs = owned_inputs(
        &owner,
        next.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    assert!(matches!(
        prepare(&runner, next.request, next_inputs).await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::NeuralSignalCollected,
                ..
            }
        ))
    ));
    assert_eq!(owner.calls.load(Ordering::SeqCst), 1);
    assert_eq!(owner.bytes().0, root_bytes);
    runner
        .rollover_neuron(
            &owner.owner,
            file(owner.directory.path(), "successor"),
            /*max_records*/ 1,
        )
        .unwrap();
    assert_eq!(owner.owner.current_anchor().unwrap(), Some(first_anchor));
    let next = next_fixture();
    let next_inputs = owned_inputs(
        &owner,
        next.inputs,
        Mode::Valid,
        Arc::new(Mutex::new(Observations::default())),
        now,
        None,
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(mut second) =
        prepare(&runner, next.request, next_inputs).await.unwrap()
    else {
        panic!("second Ready")
    };
    let second_receipt = runner
        .commit_prepared_neuron(&mut second, || Ok(()))
        .unwrap()
        .unwrap();
    let second_anchor = JournalAnchor {
        sequence: 2,
        checkpoint_digest: second_receipt.tick.checkpoint_after,
    };
    assert_eq!(
        second_receipt.tick.checkpoint_before,
        first_anchor.checkpoint_digest
    );
    assert_eq!(owner.owner.current_anchor().unwrap(), Some(second_anchor));
    assert_eq!(owner.calls.load(Ordering::SeqCst), 2);
    assert_eq!(owner.bytes().0, root_bytes);
    let successor_bytes = std::fs::read(owner.directory.path().join("successor")).unwrap();
    let witness_bytes = owner.bytes().1;
    drop(owner.owner);
    let witness = FileAnchorWitnessStore::open(
        file(owner.directory.path(), "witness"),
        owner.scope,
        generation(1),
        /*max_records*/ 16,
    )
    .unwrap();
    let recovered = NeuronRuntime::recover_bound_chain_root_v2(
        file(owner.directory.path(), "journal"),
        file(owner.directory.path(), "binding"),
        owner.scope,
        /*max_records*/ 1,
        owner.binding,
        witness,
    )
    .unwrap();
    assert_eq!(recovered.current_anchor().unwrap(), Some(first_anchor));
    let recovered = crate::AgentdNeuronOwner::new(
        recovered,
        Control {
            calls: owner.calls.clone(),
            failure: owner.model_failure,
            gate: owner.model_gate,
        },
    )
    .into_canonical(snapshot)
    .unwrap();
    runner
        .recover_neuron_next_segment(
            &recovered,
            file(owner.directory.path(), "successor"),
            /*max_records*/ 1,
        )
        .unwrap();
    assert_eq!(recovered.current_anchor().unwrap(), Some(second_anchor));
    assert_eq!(
        std::fs::read(owner.directory.path().join("journal")).unwrap(),
        root_bytes
    );
    assert_eq!(
        std::fs::read(owner.directory.path().join("successor")).unwrap(),
        successor_bytes
    );
    assert_eq!(
        std::fs::read(owner.directory.path().join("witness")).unwrap(),
        witness_bytes
    );
    assert_eq!(owner.calls.load(Ordering::SeqCst), 2);
}
