//! Same signed native fixture, real owner fit, durable facts and read-only recovery.
use super::*;
use std::fs::OpenOptions;
use std::sync::Arc;
use codex_hepta_bellman_operator::WorkControlV1;
use crate::{SharedTerminalProcessBudgetV2, TerminalAttemptOpenV1, TerminalAttemptReadbackV1, TerminalTableUpdateRequestV2};
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::AgentdSharedReplayHostV1;
use tokio_util::sync::CancellationToken;

pub(super) async fn exercise(
    fixture: &Fixture, model: &crate::SharedTerminalRuntimeModelV1,
    profile: &TerminalCellProfileV1, bindings: &[SignedDecisionReplayBindingV1],
) -> Vec<(codex_hepta_types::StableId, TerminalAttemptReadbackV1)> {
    let snapshot = fixture.learning.with_writer(|w| w.snapshot()).unwrap().unwrap();
    let plan = DatasetFreezePlanV2 { snapshot_id:id("native-frozen-dataset"),
        objective_digest:digest("native-objective"), inclusion_policy_digest:digest("native-qualified-terminal-episodes") };
    let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).unwrap());
    let request = |name: &str, minimum, cancel| {
        let (control, cancellation) = WorkControlV1::new(60_000, 4).unwrap();
        if cancel { cancellation.cancel(); }
        let mut next = profile.clone();
        next.artifact_id = id(name); next.generation = Generation::new(2).unwrap();
        next.minimum_samples_per_action = minimum;
        Request::TrainTerminalTableSettledV1 { attempt_id:id(name), request:Box::new(TerminalTableUpdateRequestV2 {
            base:model.clone(), dataset_plan:plan.clone(), dataset_evidence:Box::new(evidence.clone()),
            profile:next, source_bindings:bindings.to_vec(), control,
            process_budget:SharedTerminalProcessBudgetV2::new(u64::MAX).unwrap(),
        })}
    };
    let mut rows = Vec::new();
    for (name, minimum, cancelled) in [
        ("settled-success",1,false), ("settled-cancelled",1,true), ("settled-partial",2,false),
    ] {
        let Reply::TerminalTableSettledV1 { attempt, receipt } =
            fixture.handle.call(request(name, minimum, cancelled)).await.expect("real owner settled result")
            else { panic!("settled reply") };
        assert_eq!(receipt.state(), "final_witnessed");
        assert!(receipt.final_witnessed());
        let value = receipt.final_observation().unwrap();
        assert_eq!(value["complete_cost_accounting"], false);
        assert!(value["settlement_io_cost"].is_null());
        assert_eq!(value["update_process_work"]["basis"], "linux-proc-self-status-reported-process-hwm.v2");
        if cfg!(target_os="linux") && !cancelled {
            let work = attempt.fit_work().expect("real observed fit entry");
            let cells = if minimum==1 {2} else {0};
            assert_eq!((work.completed_sample_units(),work.completed_cell_units()), (2,cells));
            assert_eq!(value["fit_work"]["completed_sample_units"],2);
            assert_eq!(value["fit_work"]["completed_cell_units"],cells);
            assert_eq!(value["fit_work"]["elapsed_nanoseconds"],work.elapsed().as_nanos().to_string());
            assert!(value["fit_work"]["peak_working_bytes"].is_null());
            if minimum==1 { assert!(attempt.outcome().is_ok()); }
            else {
                assert!(attempt.outcome().is_err());
                assert!(value["original_error_debug"].as_str().unwrap().contains("InsufficientCellSamples"));
            }
        } else {
            assert!(attempt.outcome().is_err());
            assert!(attempt.fit_work().is_none());
            assert_eq!(value["observed_fit_entry"], false);
            assert!(value["fit_work"].is_null());
        }
        let saved = (*receipt).clone();
        drop(attempt);
        let Reply::TerminalAttemptReadbackV1(duplicate) =
            fixture.handle.call(request(name,999,false)).await.expect("same ID is lookup only")
            else { panic!("duplicate never executes or returns another candidate") };
        assert_eq!(serde_json::to_value(&duplicate).unwrap(),serde_json::to_value(&saved).unwrap());
        let Reply::TerminalAttemptReadbackV1(readback) = fixture.handle.call(Request::ReadTerminalAttemptV1 {
            attempt_id:id(name),
        }).await.expect("typed history") else { panic!("history reply") };
        assert_eq!(serde_json::to_value(&readback).unwrap(),serde_json::to_value(&saved).unwrap());
        rows.push((id(name),saved));
    }
    assert_eq!(fixture.learning.with_writer(|w|w.snapshot()).unwrap().unwrap(),snapshot,
        "training settlement did not append fictitious ledger credit or alter the data");
    rows
}

pub(super) async fn recover_after_owner_stops(
    fixture: &Fixture, profile: &TerminalCellProfileV1,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3, policy_id: &codex_hepta_contracts::Sha256Digest,
    expected: Vec<(codex_hepta_types::StableId,TerminalAttemptReadbackV1)>, automatic: bool,
) {
    let directory = fixture.identity.layout.agent_root().join("terminal-attempt-facts-v1");
    let journal_path = if automatic { directory.join("journal") }
        else { fixture.root.path().join("terminal-attempt-journal") };
    let witness_path = if automatic { directory.join("witness") }
        else { fixture.root.path().join("terminal-attempt-witness") };
    let journal = std::fs::read(&journal_path).unwrap();
    let witness = std::fs::read(&witness_path).unwrap();
    let open = |path| OpenOptions::new().read(true).write(true).open(path).unwrap();
    let replay = AgentdSharedReplayHostV1::new(Arc::clone(&fixture.source),
        FederationConsumerAccess::new(fixture.identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace)),
        crate::terminal_table_full_mean_scope_v2(&profile.sensor_id,&profile.action_ids).unwrap(),
        fixture.identity.agent_id.clone()).unwrap();
    let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
        fixture.identity.agent_id.clone(), fixture.identity.spawn_generation, replay,
        Arc::clone(&fixture.learning), super::super::support::reopen_artifact_owner(
            &fixture.root.path().join("artifacts"),fixture.signing.now),1,
    ).unwrap();
    let owner = bootstrap.with_terminal_attempt_settlement_v1(&fixture.identity,
        open(&journal_path),open(&witness_path),TerminalAttemptOpenV1::RecoverReadOnly).unwrap().into_owner();
    let cancellation = CancellationToken::new();
    let task = tokio::spawn(owner.run(Arc::clone(&fixture.state),cancellation.clone()));
    for (attempt_id, expected) in expected {
        let Reply::TerminalAttemptReadbackV1(observed) = handle.call(Request::ReadTerminalAttemptV1 {
            attempt_id,
        }).await.unwrap() else { panic!("read-only owner history") };
        assert_eq!(serde_json::to_value(&observed).unwrap(),serde_json::to_value(&expected).unwrap());
    }
    let old_training = || Request::Train {
        policy_id:policy_id.clone(), dataset:Box::new(dataset.clone()), profile:profile.clone(),
    };
    assert!(matches!(handle.call(old_training()).await,
        Err(Error::Binding("explicit training attempt ID required"))));
    assert!(matches!(handle.call(Request::TrainWithAttemptV2 {
        attempt_id:id("never-restarted"), request:Box::new(old_training()),
    }).await, Err(Error::TerminalAttemptStoreV1(crate::TerminalAttemptStoreErrorV1::Invalid(
        "store read only or uncertain")))));
    let Reply::TerminalAttemptReadbackV1(absent) = handle.call(Request::ReadTerminalAttemptV1 {
        attempt_id:id("never-restarted"),
    }).await.unwrap() else { panic!("read-only query") };
    assert_eq!(absent.state(), "not_started");
    cancellation.cancel(); task.await.unwrap().unwrap();
    assert_eq!(std::fs::read(journal_path).unwrap(),journal);
    assert_eq!(std::fs::read(witness_path).unwrap(),witness);
}
