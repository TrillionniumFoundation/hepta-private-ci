//! Controlled synthetic RunStart/model-selection fixtures. These tests cover
//! the actual original canonical neuron port and durable Cell owner, not a
//! deployed daemon, real user, quality improvement or same-run migration.

use super::*;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::Ordering;

use crate::AgentdMemoryCellRunBindingV1;
use codex_hepta_neuron::CellStateOwnerV1;

#[path = "memory_cell_run_test_support.rs"]
mod support;
use support::Case;
use support::TEST_AGENT;
use support::fresh_fixture;

#[test]
fn selected_memory_new_runs_keep_original_tuples_and_exact_per_cell_retry() {
    let value = fresh_fixture();
    let mut old = Case::new(
        &value,
        "memory-run-old",
        /*version*/ 1,
        /*count*/ 2,
        /*invalid*/ None,
    );
    let original_snapshot = old.record.snapshot.clone();
    let old_run = old.open().expect("independently selected old models");
    let output = old_run.collect(&old.stage).expect("actual old model steps");
    let old_receipts = [
        old.receipt(&old_run, /*index*/ 0),
        old.receipt(&old_run, /*index*/ 1),
    ];
    assert_eq!(old_receipts[0].representation.drive_q24[0], Q24);
    assert_eq!(
        old_run.collect(&old.stage).expect("original receipts"),
        output
    );
    assert_eq!(
        old.calls
            .iter()
            .map(|x| x.load(Ordering::SeqCst))
            .collect::<Vec<_>>(),
        vec![1, 1]
    );
    assert_eq!(old.record.snapshot, original_snapshot);

    let mut next = Case::new(
        &value,
        "memory-run-next",
        /*version*/ 2,
        /*count*/ 2,
        /*invalid*/ None,
    );
    let next_run = next
        .open()
        .expect("separately selected complete next-run table");
    next_run
        .collect(&next.stage)
        .expect("actual changed bytes in next new run");
    let changed = next.receipt(&next_run, /*index*/ 0);
    assert_eq!(changed.representation.drive_q24[0], Q24 + Q24 / 4);
    assert_ne!(
        changed.model_output_digest,
        old_receipts[0].model_output_digest
    );
    assert_eq!(changed.checkpoint_before, Digest32::ZERO);
    assert!(!changed.authority.grants_any());
    for (index, original) in old_receipts.iter().enumerate() {
        assert_eq!(&old.receipt(&old_run, index), original);
    }
    // These original fields never become a Cell table slot.
    assert_eq!(
        next.record.snapshot.model_tuple_digest,
        original_snapshot.model_tuple_digest
    );
    assert_eq!(
        next.record.snapshot.prompt_registry_digest,
        original_snapshot.prompt_registry_digest
    );
    assert_eq!(
        next.record.snapshot.artifact_set_digest,
        original_snapshot.artifact_set_digest
    );
}

#[test]
fn selected_memory_old_token_cannot_bind_changed_operation_or_source_bytes() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        "memory-binding",
        /*version*/ 1,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let mut plans = case.plans.clone();
    plans[0].input.operation_id = id("changed-operation");
    let changed_frontier = AgentdMemoryCellRunBindingV1::source_frontier(
        &case.record,
        &id(TEST_AGENT),
        value.request.snapshot.digest(),
        case.stage.candidate_set_digest,
        crate::AgentdMemoryCellClockV1::epoch(case.clock.as_ref()),
        &plans,
    )
    .expect("new complete input frontier");
    plans[0].input.source_frontier = changed_frontier;
    case.binding = AgentdMemoryCellRunBindingV1::new(
        case.record.clone(),
        id(TEST_AGENT),
        value.request.snapshot.digest(),
        case.stage.candidate_set_digest,
        crate::AgentdMemoryCellClockV1::epoch(case.clock.as_ref()),
        plans,
    )
    .expect("different well-formed descriptor");
    let error = case
        .open()
        .err()
        .expect("old signed manifest must not be relabeled");
    assert!(error.to_string().contains("independent selection"));
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);

    let mut plans = case.plans.clone();
    plans[0].input.observation.push(0);
    assert!(
        AgentdMemoryCellRunBindingV1::new(
            case.record.clone(),
            id(TEST_AGENT),
            value.request.snapshot.digest(),
            case.stage.candidate_set_digest,
            crate::AgentdMemoryCellClockV1::epoch(case.clock.as_ref()),
            plans,
        )
        .is_err()
    );
}

#[test]
fn selected_memory_missing_or_revoked_current_closes_without_sparse_fallback() {
    for revoked in [false, true] {
        let value = fresh_fixture();
        let mut case = Case::new(
            &value,
            "memory-current",
            /*version*/ 1,
            /*count*/ 1,
            /*invalid*/ None,
        );
        let run = case.open().expect("selected candidate");
        let original = case.artifacts[0].view.0.lock().expect("view").clone();
        if revoked {
            case.artifacts[0].revoke();
        } else {
            *case.artifacts[0].view.0.lock().expect("view") = None;
        }
        assert!(run.collect(&case.stage).is_err());
        assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
        *case.artifacts[0].view.0.lock().expect("view") = original;
        assert!(run.collect(&case.stage).is_err());
        assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
        assert!(
            run.cell_owner()
                .lock()
                .expect("owner")
                .snapshot(&case.plans[0].input.scope)
                .expect("original scope")
                .checkpoint
                .is_none()
        );
    }
}

#[test]
fn selected_memory_partial_failure_preserves_commit_and_real_pending_request() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        "memory-partial",
        /*version*/ 1,
        /*count*/ 2,
        Some(1),
    );
    let run = case.open().expect("selected complete table");
    // The second original encoder emits Q24+1, within the Cell envelope but
    // outside the actual Memory port's [-Q24,Q24] model domain.
    assert!(run.collect(&case.stage).is_err());
    let first = case.receipt(&run, /*index*/ 0);
    assert_eq!(first.representation.drive_q24[0], Q24);
    let owner = run.cell_owner();
    let pending = owner
        .lock()
        .expect("owner")
        .pending_inference(&case.plans[1].input.scope)
        .expect("original pending")
        .expect("actual admitted failed model request");
    assert_eq!(pending.model_request.feature_vector_q24[0], Q24 + 1);
    assert!(pending.host_queue_age_micros.is_some());
    assert!(run.collect(&case.stage).is_err());
    assert_eq!(
        case.calls
            .iter()
            .map(|x| x.load(Ordering::SeqCst))
            .collect::<Vec<_>>(),
        vec![1, 1]
    );
    assert_eq!(case.receipt(&run, /*index*/ 0), first);
}

#[test]
fn selected_memory_clock_epoch_and_canonical_predecessor_are_checked_before_encoding() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        "memory-clock",
        /*version*/ 1,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let run = case.open().expect("selected model");
    let mut substituted = case.stage.clone();
    substituted.predecessor_digest = digest("other-ndu");
    assert!(run.collect(&substituted).is_err());
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
    case.clock.changed.store(true, Ordering::SeqCst);
    assert!(run.collect(&case.stage).is_err());
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn selected_memory_actual_canonical_runner_consumes_commits_and_keeps_owner_freshness() {
    for stale in [false, true] {
        let (value, trust) = signed::signed_fixture_from(fresh_fixture());
        let mut case = Case::new(
            &value,
            value.request.run_id.as_str(),
            /*version*/ 2,
            /*count*/ 1,
            /*invalid*/ None,
        );
        let run = case.open().expect("selected model/table");
        let directory = tempfile::tempdir().expect("authority owner");
        let path = directory.path().join("authority.json");
        let mut owners = value.owners.clone();
        if stale {
            let neuron = owners
                .iter_mut()
                .find(|owner| owner.owner_id.as_str() == "neuron.runtime")
                .expect("original neuron owner");
            neuron.generation = neuron.generation.next().expect("changed original owner");
        }
        write_authority_file(
            &path,
            &owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
            .expect("original bounded runner")
            .with_evaluation_trust(trust)
            .expect("evaluation trust");
        let expected_request = value.inputs.intuition_request.clone();
        let outcome = runner
            .prepare_selected_cells_for_run_start(
                &case.record,
                value.request,
                value.inputs,
                Some(run.clone()),
            )
            .await;
        if stale {
            assert!(outcome.is_err());
            assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
        } else {
            let result = outcome.expect("original seven-owner path");
            assert_eq!(result.intuition_request, Some(expected_request));
            let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = result.outcome else {
                panic!("expected original ready envelope");
            };
            assert_eq!(case.calls[0].load(Ordering::SeqCst), 1);
            assert_eq!(
                prepared.envelope.neural_receipt_digest,
                run.collect(&case.stage).expect("exact replay")
            );
            assert_eq!(case.calls[0].load(Ordering::SeqCst), 1);
            assert_eq!(
                case.receipt(&run, /*index*/ 0).representation.drive_q24[0],
                Q24 + Q24 / 4
            );
            assert!(!prepared.envelope.authority.grants_any());
        }
    }
}

#[test]
fn selected_memory_port_failure_stays_closed_without_sparse_fallback() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        "memory-port-current",
        /*version*/ 1,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let run = case.open().expect("selected candidate");
    let original = case.artifacts[0].view.0.lock().expect("view").clone();
    *case.artifacts[0].view.0.lock().expect("view") = None;
    let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_session*/ None);
    ports.memory_cells = Some(run);
    assert!(ports.collect_neural_signal(&case.stage).is_err());
    *case.artifacts[0].view.0.lock().expect("view") = original;
    assert!(ports.collect_neural_signal(&case.stage).is_err());
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
    assert!(matches!(
        (
            &ports.neural_config,
            &ports.neural_tick,
            &ports.neural_previous
        ),
        (Some(_), Some(_), Some(_)),
    ));
}

#[test]
fn selected_memory_binds_legal_support_at_invocation_and_port() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        value.request.run_id.as_str(),
        /*version*/ 1,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let run = case.open().expect("selected candidate");
    let directory = tempfile::tempdir().expect("synthetic host paths");
    let root = directory.path().canonicalize().expect("absolute path");
    let fleet = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet")).expect("fleet");
    let agent_id = codex_hepta_contracts::AgentId::parse(TEST_AGENT).expect("test Agent");
    let layout = fleet.layout().agent(&agent_id);
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: value
            .request
            .snapshot
            .body_generation()
            .get()
            .checked_sub(1)
            .expect("spawn predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: codex_hepta_fleet::ResourceBudget::local_default(),
        layout,
    };
    run.require_invocation(&identity, &case.record, &value.request)
        .expect("exact original invocation");
    for change_support in [false, true] {
        let mut changed = value.request.clone();
        if change_support {
            changed.legal_candidates.candidates[0].support_digest = digest("changed-support");
        } else {
            changed.legal_candidates.grammar_digest = digest("changed-grammar");
        }
        assert_eq!(
            changed
                .legal_candidates
                .candidates
                .iter()
                .map(|row| &row.candidate_id)
                .collect::<Vec<_>>(),
            value
                .request
                .legal_candidates
                .candidates
                .iter()
                .map(|row| &row.candidate_id)
                .collect::<Vec<_>>(),
        );
        let actual =
            codex_hepta_intelligence::build_legal_candidates(changed.legal_candidates.clone())
                .expect("different well-formed original legal set");
        assert_ne!(actual.candidate_set_digest, case.stage.candidate_set_digest);
        assert!(
            run.require_invocation(&identity, &case.record, &changed)
                .is_err()
        );
        let mut stage = case.stage.clone();
        stage.candidate_set_digest = actual.candidate_set_digest;
        assert!(run.collect(&stage).is_err());
    }
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
    run.require_invocation(&identity, &case.record, &value.request)
        .expect("rejected substitution did not change the original binding");
}

#[path = "memory_cell_run_observation_tests.rs"]
mod observation_tests;

#[test]
fn selected_cells_and_current_memory_port_refuse_before_either_source_is_consumed() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        value.request.run_id.as_str(),
        /*version*/ 2,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let run = case.open().expect("original selected Cell owner");
    let body_generation = value.request.snapshot.body_generation().get();
    let (memory, _retained_owner) =
        memory_owner::retain_memory_fixture_for_canonical_request(&value.request, value.inputs);
    let mut ports = AgentdOwnerPortsV1::new_memory(
        memory,
        /*evaluation_session*/ None,
        body_generation,
        wall_clock_ms().expect("clock") + 60_000,
    );
    assert!(ports.effective_intuition_request.is_none());
    assert!(ports.memory_cells.is_none());
    ports.memory_cells = Some(run);
    assert!(ports.collect_neural_signal(&case.stage).is_err());
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
    assert!(ports.current_memory.is_some());
    assert!(ports.memory_observation.is_none());

    // The rejected mixed route neither consumed the original weak read source
    // nor ran the selected Cell. Removing the explicit extra source still lets
    // the original current-Memory observation be checked by its real owner.
    ports.memory_cells = None;
    ports
        .collect_neural_signal(&case.stage)
        .expect("original current-Memory source remains available");
    assert!(ports.memory_observation.is_some());
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
}

#[tokio::test(flavor = "current_thread")]
async fn selected_cells_with_current_memory_invocation_refuse_and_release_original_budget() {
    let value = fresh_fixture();
    let mut case = Case::new(
        &value,
        value.request.run_id.as_str(),
        /*version*/ 2,
        /*count*/ 1,
        /*invalid*/ None,
    );
    let run = case.open().expect("original selected Cell owner");
    let (memory, _retained_owner) =
        memory_owner::retain_memory_fixture_for_canonical_request(&value.request, value.inputs);
    let directory = tempfile::tempdir().expect("private authority directory");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        directory.path().join("authority-not-created.json"),
        authority_verifier(),
    )
    .expect("original runner");
    let budget = AgentdInvocationBudgetV1::reserve(&runner, &case.record)
        .expect("one original authenticated budget");
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    let outcome = runner
        .prepare_published_for_run_start(
            &case.record,
            value.request,
            AgentdIntelligenceOwnerInputsV2::CurrentMemory(Box::new(memory)),
            budget,
            Some(run),
        )
        .await;
    assert!(matches!(
        outcome,
        Err(AgentdIntelligenceProductError::CurrentNeuron(
            AgentdMemoryNeuronErrorV1::RunBinding
        ))
    ));
    assert_eq!(case.calls[0].load(Ordering::SeqCst), 0);
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}
