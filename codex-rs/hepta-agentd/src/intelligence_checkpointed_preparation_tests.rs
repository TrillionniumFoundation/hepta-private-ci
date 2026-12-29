use super::objective_publication_validation::published_fixture_record;
use super::*;
use crate::intelligence_run_start::RunStartProvenance;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1;
use pretty_assertions::assert_eq;

// Exercise the real clock without process environment changes or a new dependency.
fn utc_timestamp(micros: u64) -> String {
    let seconds = micros / 1_000_000;
    let mut days = seconds / 86_400;
    let mut year = 1970_u64;
    loop {
        let leap =
            year.is_multiple_of(4) && (!year.is_multiple_of(100) || year.is_multiple_of(400));
        let length = if leap { 366 } else { 365 };
        if days < length {
            break;
        }
        days -= length;
        year += 1;
    }
    let leap = year.is_multiple_of(4) && (!year.is_multiple_of(100) || year.is_multiple_of(400));
    let months = [
        31,
        if leap { 29 } else { 28 },
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ];
    let mut month = 1;
    for length in months {
        if days < length {
            break;
        }
        days -= length;
        month += 1;
    }
    let day = days + 1;
    let hour = seconds % 86_400 / 3_600;
    let minute = seconds % 3_600 / 60;
    let second = seconds % 60;
    let fraction = micros % 1_000_000;
    format!("{year:04}-{month:02}-{day:02}T{hour:02}:{minute:02}:{second:02}.{fraction:06}Z")
}

fn live_fixture(observed_micros: u64, deadline_micros: u64, body_generation: u64) -> Fixture {
    let mut envelope = objective_envelope();
    envelope.observed_at = utc_timestamp(observed_micros);
    envelope.deadline = Some(utc_timestamp(deadline_micros));
    envelope.intent_digest =
        canonical_objective_intent_digest_v1(&envelope).expect("live canonical source");
    let profile = objective_profile();
    let mut context = objective_context(&profile, &envelope);
    context.now_unix_micros = crate::intelligence_run_start::wall_clock_micros().expect("clock");
    let mut value = fixture_with_admitted_envelope(owner_bindings(), envelope, profile, context);
    let snapshot = &value.request.snapshot;
    value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: snapshot.objective_digest(),
        authority_epoch: snapshot.authority_epoch(),
        body_generation: generation(body_generation),
        configuration_digest: snapshot.configuration_digest(),
        revocation_frontier_digest: snapshot.revocation_frontier_digest(),
        owner_bindings: value.owners.clone(),
    })
    .expect("live canonical snapshot");
    value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
    value
}

fn expected_snapshot(record: &RunStartRecordV1) -> crate::AgentRunSnapshot {
    crate::AgentRunSnapshot {
        run_id: record.snapshot.run_id.to_string(),
        request_digest: record.admission.admitted_source_digest.to_string(),
        objective_digest: record.snapshot.objective_digest.to_string(),
        body_digest: record.runtime_body_digest.to_string(),
        artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.to_string(),
        deadline_ms: record.admission.deadline_unix_micros / 1_000,
    }
}

fn expected_attachment(
    snapshot: &crate::AgentRunSnapshot,
    prepared: &PreparedAgentdIntelligenceRunV1,
) -> crate::AgentContextAttachment {
    crate::AgentContextAttachment {
        run_id: snapshot.run_id.clone(),
        request_digest: snapshot.request_digest.clone(),
        objective_digest: snapshot.objective_digest.clone(),
        body_digest: snapshot.body_digest.clone(),
        artifact_set_digest: snapshot.artifact_set_digest.clone(),
        authority_epoch: snapshot.authority_epoch,
        generation: snapshot.generation,
        fence_digest: snapshot.fence_digest.clone(),
        deadline_ms: snapshot.deadline_ms,
        context_digest: prepared.envelope.context_receipt_digest.to_string(),
        compilation_receipt_digest: prepared.envelope.envelope_digest.to_string(),
    }
}

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn running_lifecycle_generation_preserves_exact_durable_canonical_binding() {
    let (_directory, _registry, agentd) =
        crate::state::checkpointed_objective_test_fixture().expect("real Running owner");
    let current_generation = agentd.current_generation().expect("live lifecycle");
    assert_eq!(agentd.identity().spawn_generation, 1);
    assert_eq!(current_generation, 2);
    let observed = wall_clock_ms().expect("clock") * 1_000;
    let (value, trust) = signed::signed_fixture_from(live_fixture(
        observed,
        observed + 300_000_000,
        current_generation,
    ));
    let fence_digest = Digest32::from_str(&crate::state::objective_run_fence(
        agentd.identity(),
        current_generation,
    ))
    .expect("live durable fence");
    let record = published_fixture_record(&value, current_generation, fence_digest);
    let authority_directory = authority_test_directory().expect("private authority directory");
    let authority_file = authority_directory
        .path()
        .join("canonical-lifecycle-authority.json");
    write_authority_file(
        &authority_file,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: value.request,
        inputs: value.inputs,
        intuition_product: None,
    };
    invocation
        .validate_checkpointed(agentd.identity(), &record)
        .expect("Running generation and original fence remain the durable identity");
    let mut spawn_record = record.clone();
    spawn_record.snapshot.generation = agentd.identity().spawn_generation;
    assert!(
        invocation
            .validate_checkpointed(agentd.identity(), &spawn_record)
            .is_err()
    );
    let mut mixed = record.clone();
    mixed.snapshot.fence_digest = digest("other-process-fence");
    assert!(
        invocation
            .validate_checkpointed(agentd.identity(), &mixed)
            .is_err()
    );
    let composition = RuntimeComposition {
        agent_id: agentd.identity().agent_id.as_str().to_string(),
        supervisor_generation: agentd.identity().spawn_generation,
        agentd_generation: agentd.identity().spawn_generation,
        configuration_digest: digest("runtime-config").to_string(),
        ports_digest: digest("runtime-ports").to_string(),
        max_active_runs: 8,
    };
    assert_eq!(
        composition.agentd_generation,
        agentd.identity().spawn_generation
    );
    let runner = fixture_runner(authority_file, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root evaluator trust");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = runner
        .prepare_for_checkpointed_run_start(&record, invocation.request, invocation.inputs)
        .await
        .expect("canonical owner preparation")
    else {
        panic!("expected canonical preparation to reach ready");
    };
    prepared
        .require_checkpointed_run_start(&record)
        .expect("exact original record");
    let run = prepared.run_snapshot();
    let context = prepared.context_attachment();
    assert_eq!(run.generation, current_generation);
    assert_eq!(run.fence_digest, fence_digest.to_string());
    assert_eq!(
        run.deadline_ms,
        record.admission.deadline_unix_micros / 1_000
    );
    assert_eq!(context.generation, run.generation);
    assert_eq!(context.fence_digest, run.fence_digest);
    assert_eq!(context.deadline_ms, run.deadline_ms);
    assert_eq!(run, expected_snapshot(&record));
    assert_eq!(context, expected_attachment(&run, &prepared));

    // Equal visible millisecond projections still belong to separate domains.
    let projection = crate::checkpointed_objective_host::runtime_projection(&record)
        .expect("authentication-only default projection");
    let checkpointed =
        RunStartProvenance::from_checkpointed_record(&record).expect("typed original");
    let default = RunStartProvenance::from_record(&projection).expect("default original");
    assert_eq!(checkpointed.runtime_snapshot(), default.runtime_snapshot());
    assert_ne!(checkpointed, default);
    assert!(matches!(
        prepared.require_run_start(&projection),
        Err(AgentdIntelligenceProductError::Run(
            crate::AgentRunError::MixedSnapshot
        ))
    ));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn durable_objective_deadline_cannot_be_extended_by_owner_preparation() {
    let observed = wall_clock_ms().expect("clock") * 1_000;
    let source_deadline = observed + 300_000_000;
    let (value, trust) = signed::signed_fixture_from(live_fixture(
        observed,
        source_deadline,
        /*body_generation*/ 7,
    ));
    let directory = authority_test_directory().expect("private authority directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path.clone(), authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("host-root trust");
    let coordinator = product_test_coordinator();
    let AgentdIntelligenceProductOutcomeV1::Ready(unbound) = runner
        .prepare(&coordinator, value.request, value.inputs)
        .await
        .expect("real unbound owner preparation")
    else {
        panic!("expected unbound preparation to reach ready");
    };
    let original_deadline_ms = unbound.run_snapshot().deadline_ms;
    let objective_deadline_ms = original_deadline_ms - 10;
    let (mut retry_value, retry_trust) = signed::signed_fixture_from(live_fixture(
        observed,
        source_deadline,
        /*body_generation*/ 7,
    ));
    retry_value.request.budget.total_micros += 1_000_000;
    let retry_runner = fixture_runner(path.clone(), authority_verifier())
        .expect("retry runner")
        .with_evaluation_trust(retry_trust)
        .expect("retry host-root trust");
    let AgentdIntelligenceProductOutcomeV1::Ready(unbound_retry) = retry_runner
        .prepare(&coordinator, retry_value.request, retry_value.inputs)
        .await
        .expect("real unbound retry preparation")
    else {
        panic!("expected unbound retry to reach ready");
    };
    assert_ne!(
        unbound_retry.run_snapshot().deadline_ms,
        original_deadline_ms
    );

    // Publish the non-integral cutoff before preparation; never edit prepared
    // fields or persistent proof to simulate a deadline binding.
    let cutoff_micros = objective_deadline_ms * 1_000 + 999;
    let (value, trust) = signed::signed_fixture_from(live_fixture(
        observed,
        cutoff_micros,
        /*body_generation*/ 7,
    ));
    let record = published_fixture_record(
        &value,
        /*generation*/ 7,
        digest("checkpointed-deadline-fence"),
    );
    let runner = fixture_runner(path.clone(), authority_verifier())
        .expect("durable runner")
        .with_evaluation_trust(trust)
        .expect("durable evaluator trust");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = runner
        .prepare_for_checkpointed_run_start(&record, value.request, value.inputs)
        .await
        .expect("real checkpointed owner preparation")
    else {
        panic!("expected durable preparation to reach ready");
    };
    let expected = expected_snapshot(&record);
    assert_eq!(prepared.run_snapshot(), expected);
    assert_eq!(
        prepared.context_attachment(),
        expected_attachment(&expected, &prepared)
    );

    let (mut retry_value, retry_trust) = signed::signed_fixture_from(live_fixture(
        observed,
        cutoff_micros,
        /*body_generation*/ 7,
    ));
    retry_value.request.budget.total_micros += 1_000_000;
    let retry_runner = fixture_runner(path, authority_verifier())
        .expect("durable retry runner")
        .with_evaluation_trust(retry_trust)
        .expect("durable retry evaluator trust");
    let AgentdIntelligenceProductOutcomeV1::Ready(retry) = retry_runner
        .prepare_for_checkpointed_run_start(&record, retry_value.request, retry_value.inputs)
        .await
        .expect("same immutable publication and changed computation budget")
    else {
        panic!("expected durable retry to reach ready");
    };
    assert_eq!(retry.run_snapshot(), expected);
    assert_eq!(
        retry.context_attachment(),
        expected_attachment(&expected, &retry)
    );

    let mut coordinator = AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.checkpointed-deadline".to_string(),
        supervisor_generation: 1,
        agentd_generation: 7,
        configuration_digest: digest("runtime-config").to_string(),
        ports_digest: digest("runtime-ports").to_string(),
        max_active_runs: 8,
    })
    .expect("coordinator for the durable generation");
    let snapshot = prepared.run_snapshot();
    assert_eq!(
        coordinator.start_run(
            objective_deadline_ms,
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
        ),
        Err(crate::AgentRunError::InvalidDeadline),
    );
}

#[cfg(unix)]
#[test]
fn authenticated_replay_consumes_the_retained_identity_without_source_readmission() {
    use super::super::checkpointed_preparation::CheckpointedObjectiveValidationV1;
    let original = fixture();
    let record = published_fixture_record(
        &original,
        /*generation*/ 7,
        digest("test-runtime-fence"),
    );
    let input = CanonicalPortInputV1 {
        run_id: original.request.run_id.clone(),
        snapshot_digest: original.request.snapshot.digest(),
        objective_digest: record.snapshot.objective_digest,
        candidate_set_digest: digest("candidate-set"),
        predecessor_digest: digest("predecessor"),
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::ObjectiveValidated,
    };
    let mut stale = fixture();
    stale.inputs.objective_context.now_unix_micros += 600_000_000;
    let mut ports = AgentdOwnerPortsV1::new(stale.inputs, /*evaluation_session*/ None)
        .with_objective_publication(Some(
            CheckpointedObjectiveValidationV1::AuthenticatedReplay {
                run_id: record.snapshot.run_id.clone(),
                objective_digest: record.snapshot.objective_digest,
                publication: crate::objective_publication_validation::ObjectivePublicationValidationV1::from_checkpointed_run_start(&record)
                    .expect("same retained publication"),
            },
        ));
    let receipt = ports
        .validate_objective(&input)
        .expect("retained publication identity");
    assert_eq!(receipt.output_digest, record.snapshot.objective_digest);
    assert!(!receipt.authority.grants_any());
    for mutation in ["run", "objective"] {
        let mut ports = AgentdOwnerPortsV1::new(fixture().inputs, /*evaluation_session*/ None)
            .with_objective_publication(Some(
                CheckpointedObjectiveValidationV1::AuthenticatedReplay {
                    run_id: if mutation == "run" {
                        id("different.run")
                    } else {
                        record.snapshot.run_id.clone()
                    },
                    objective_digest: if mutation == "objective" {
                        digest("different-objective")
                    } else {
                        record.snapshot.objective_digest
                    },
                    publication: crate::objective_publication_validation::ObjectivePublicationValidationV1::from_checkpointed_run_start(&record)
                        .expect("same retained publication"),
                },
            ));
        assert!(
            ports.validate_objective(&input).is_err(),
            "changed {mutation}"
        );
    }
}

#[cfg(unix)]
pub(crate) fn checkpointed_host_fixture(
    directory: &std::path::Path,
    observed_micros: u64,
    deadline_micros: u64,
    body_generation: u64,
) -> (
    AgentdIntelligenceProductRunnerV1,
    crate::AgentdProductQualifiedInvocationV1,
) {
    let mut envelope = objective_envelope();
    envelope.observed_at = utc_timestamp(observed_micros);
    envelope.deadline = Some(utc_timestamp(deadline_micros));
    envelope.source_trust_class = ObjectiveSourceTrustV1::AuthorizedAdapter;
    envelope.intent_digest =
        canonical_objective_intent_digest_v1(&envelope).expect("adapter source");
    let profile = objective_profile();
    let mut context = objective_context(&profile, &envelope);
    context.now_unix_micros = crate::intelligence_run_start::wall_clock_micros().expect("clock");
    context.source_authentication = ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
        source_identity: id("adapter.console"),
        source_digest: envelope.structured_intent.provenance.source_digest,
    };
    let value = fixture_with_admitted_envelope(owner_bindings(), envelope, profile, context);
    let (value, _) = signed::signed_fixture_from(value);
    let (value, trust, evaluation) =
        product_qualified::qualified_fixture(value, generation(body_generation));
    let path = directory.join("checkpointed-product-authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(path, authority_verifier())
        .expect("qualified runner")
        .with_evaluation_trust(trust)
        .expect("qualified host trust");
    (
        runner,
        crate::AgentdProductQualifiedInvocationV1 {
            invocation: crate::AgentdIntelligenceInvocationV1 {
                request: value.request,
                inputs: value.inputs,
                intuition_product: None,
            },
            evaluation,
        },
    )
}

#[path = "intelligence_objective_action_binding_tests.rs"]
mod objective_action_binding;
