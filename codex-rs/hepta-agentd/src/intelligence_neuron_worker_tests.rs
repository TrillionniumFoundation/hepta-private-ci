//! Actual Objective/NDU -> real worker/dual-WAL -> owned neuron publication ->
//! canonical continuation. Independent evaluation remains absent and rejected.
use super::*;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host as worker;
use codex_hepta_intelligence::suspend_after_ndu;
use codex_hepta_neuron as neuron;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[path = "intelligence_neuron_worker_test_support.rs"]
mod support;

#[derive(Clone, Copy)]
enum Case {
    MissingEvaluation,
    DifferentRequest,
    ForeignOwnerToken,
    OwnerDrift,
    WitnessExclusiveWriter,
    Deadline,
    ForeignPrefix,
    PureFallback,
    ResourceAbstention,
}

async fn exercise(case: Case) -> Result<()> {
    let root = tempfile::tempdir()?;
    let mut fixture = fixture();
    let objective = fixture.request.snapshot.objective_digest();
    let body = fixture.request.snapshot.body_generation().get();
    fixture.request.budget.total_micros = 90_000_000;
    // Includes real signed freshness-file reads, FinalUse acquisition and image
    // verification. The expiry case waits out this same original window only
    // after actual publication; it must not expire during pre-dispatch checks.
    fixture.request.budget.neural_micros = 30_000_000;
    let expiry = wall_clock_ms()? + 60_000;
    let source = support::source(expiry)?;
    let reader = worker::CellSequenceReaderV1::bind(
        &source,
        worker::CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        digest("frontier"),
    )?;
    let resources = if matches!(case, Case::ResourceAbstention) {
        support::ResourceProfile::RejectAllocation
    } else {
        support::ResourceProfile::Functional
    };
    let mut owner = support::owner(root.path(), &reader, objective, "owner", resources)?;
    let foreign = support::owner(root.path(), &reader, objective, "foreign", resources)?;
    let authority = root.path().join("canonical-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let mut oracle = FileBackedFreshnessOracleV1::new(authority.clone(), authority_verifier());
    let mut ports = AgentdOwnerPortsV1::new(fixture.inputs, /*evaluation_session*/ None);
    let mut prefix = suspend_after_ndu(
        fixture.request,
        &mut ports,
        &mut oracle,
        Instant::now() + Duration::from_secs(60),
    )?;
    let input = prefix.neural_input()?;
    let mut tick = support::tick(&input, body);
    let expected = if matches!(case, Case::ForeignOwnerToken) {
        foreign.runtime()
    } else {
        owner.runtime()
    }
    .prepare_feature_request(tick.clone())?;
    let token = prefix.prepare_neural_request(expected)?;
    let deadline = token.deadline();
    assert!(matches!(
        prefix.prepare_neural_request(owner.runtime().prepare_feature_request(tick.clone())?),
        Err(CanonicalIntelligenceError::ContinuationAlreadyPrepared)
    ));
    if matches!(case, Case::PureFallback) {
        drop(token);
        assert!(matches!(
            prefix.resume(),
            Err(CanonicalIntelligenceError::ContinuationBinding)
        ));
        assert!(ports.neural_tick.is_some());
        assert_eq!(owner.runtime().current_anchor()?, None);
        return Ok(());
    }
    if matches!(case, Case::DifferentRequest) {
        tick.monotonic_time_micros += 1;
    }
    let context = worker::SequenceReaderPlanContextV1 {
        request_id: tick.tick_id.clone(),
        worker_id: id("worker"),
        reservation_id: id("reservation"),
        deadline_unix_ms: expiry,
        scope_digest: support::scope(objective).scope_digest,
        ndu_snapshot_digest: input.predecessor_digest,
    };
    let actual = owner.runtime().prepare_feature_request(tick.clone())?;
    let request = reader.bind_neuron_request(&actual, &context)?;
    let plan = reader.freeze_cell_plan(&request, &context)?;
    let mut control =
        DurableInferenceControl::open(root.path().join("control"), /*capacity*/ 8)?;
    support::assign(&mut control, &plan, &context)?;
    let (mut host, server) = support::transport(root.path(), &context).await?;
    let dispatch = worker::NeuronSequenceDispatchV1 {
        reader: &reader,
        context: &context,
        control: &mut control,
        attempt_file: support::file(root.path(), "acquire")?,
        resources: worker::neuron_microbatch::NeuronHostResourceSampleV1::default(),
        input: tick,
        deadline,
    };
    let material = host
        .prepare_neuron_tick(&mut owner, dispatch, || {
            prefix
                .revalidate_neural_input()
                .map(|_| ())
                .map_err(|_| worker::NeuronSequenceBridgeErrorV1::CurrentnessUnavailable)
        })
        .await?;
    assert_eq!(server.await??, plan.digest());
    let publication = material.commit_with_context(&mut owner, token, || {
        prefix
            .revalidate_neural_input()
            .map(|_| ())
            .map_err(|_| worker::NeuronSequenceBridgeErrorV1::CurrentnessUnavailable)
    })?;
    assert_eq!(
        publication.fact().feature().drive_q24,
        vec![10_485_760, 0, 0, 0, 0]
    );
    let observed = publication.fact().neuron();
    println!(
        "ACTUAL_NEURON_RESOURCE {:?}",
        observed.tick.resource_receipt
    );
    if matches!(case, Case::ResourceAbstention) {
        assert!(observed.tick.resource_receipt.transient_allocation_bytes > 1);
        assert!(observed.tick.abstain && observed.signal.abstain);
    } else {
        assert!(!observed.signal.abstain, "observed={observed:?}");
    }
    let anchor = owner
        .runtime()
        .current_anchor()?
        .expect("actual publication");
    let before = [
        std::fs::read(root.path().join("control"))?,
        std::fs::read(root.path().join("metrics"))?,
        std::fs::read(root.path().join("owner-journal"))?,
    ];
    match case {
        Case::OwnerDrift => {
            let mut owners = fixture.owners;
            owners[2].generation = generation(99);
            write_authority_file(&authority, &owners, digest("revocation-frontier"));
        }
        Case::WitnessExclusiveWriter => {
            assert!(matches!(
                neuron::FileAnchorWitnessStore::open(
                    support::file(root.path(), "owner-witness")?,
                    support::scope(objective),
                    generation(1),
                    /*max_records*/ 32
                ),
                Err(neuron::WitnessStoreError::Busy)
            ));
        }
        Case::Deadline => {
            tokio::time::sleep_until(
                tokio::time::Instant::from_std(deadline) + Duration::from_millis(2),
            )
            .await
        }
        Case::MissingEvaluation
        | Case::DifferentRequest
        | Case::ForeignOwnerToken
        | Case::ForeignPrefix
        | Case::PureFallback
        | Case::ResourceAbstention => {}
    }
    let result = if matches!(case, Case::ForeignPrefix) {
        drop(prefix);
        let mut other = super::fixture();
        other.request.budget.total_micros = 90_000_000;
        other.request.budget.neural_micros = 30_000_000;
        let mut other_ports =
            AgentdOwnerPortsV1::new(other.inputs, /*evaluation_session*/ None);
        let mut other_oracle =
            FileBackedFreshnessOracleV1::new(authority.clone(), authority_verifier());
        let mut other_prefix = suspend_after_ndu(
            other.request,
            &mut other_ports,
            &mut other_oracle,
            Instant::now() + Duration::from_secs(60),
        )?;
        let mut next = support::tick(&other_prefix.neural_input()?, body);
        next.tick_id = id("request-2");
        next.logical_sequence = 2;
        next.monotonic_time_micros = 20;
        next.checkpoint_digest = anchor.checkpoint_digest;
        let other_token =
            other_prefix.prepare_neural_request(owner.runtime().prepare_feature_request(next)?)?;
        drop(other_token);
        other_prefix.resume_with_neuron(publication.into_publication(), owner.runtime())
    } else {
        prefix.resume_with_neuron(publication.into_publication(), owner.runtime())
    };
    match case {
        Case::MissingEvaluation | Case::WitnessExclusiveWriter => {
            let missing = AgentdOwnerPortsV1::reject(
                CanonicalStageV1::EvaluationAdmitted,
                "signed evaluation",
            );
            assert_eq!(
                result,
                Err(CanonicalIntelligenceError::PortFailure {
                    stage: CanonicalStageV1::EvaluationAdmitted,
                    class: missing.class,
                    evidence_digest: missing.evidence_digest
                })
            );
        }
        Case::DifferentRequest | Case::ForeignOwnerToken => assert!(
            matches!(
                result,
                Err(CanonicalIntelligenceError::PortFailure {
                    stage: CanonicalStageV1::NeuralSignalCollected,
                    ..
                })
            ),
            "{result:?}"
        ),
        Case::OwnerDrift => assert_eq!(
            result,
            Err(CanonicalIntelligenceError::StaleOwner(id("neuron.runtime")))
        ),
        Case::Deadline => assert!(
            matches!(
                result,
                Err(CanonicalIntelligenceError::ContinuationDeadline(
                    CanonicalStageV1::NeuralSignalCollected
                ))
            ),
            "{result:?}"
        ),
        Case::ForeignPrefix => assert!(
            matches!(result, Err(CanonicalIntelligenceError::ContinuationBinding)),
            "{result:?}"
        ),
        Case::ResourceAbstention => assert_eq!(
            result,
            Err(CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::NeuralSignalCollected,
                class: CanonicalPortFailureClassV1::Rejected,
                evidence_digest: Digest32::of_parts(&[
                    b"hepta.canonical-neural-publication.v1",
                    b"neuron abstained"
                ]),
            })
        ),
        Case::PureFallback => unreachable!("returned before worker contact"),
    }
    assert!(ports.objective_envelope.is_none() && ports.utility_contributions.is_none());
    assert!(
        ports.neural_tick.is_some(),
        "pure sparse fallback was not called"
    );
    assert_eq!(
        [
            std::fs::read(root.path().join("control"))?,
            std::fs::read(root.path().join("metrics"))?,
            std::fs::read(root.path().join("owner-journal"))?
        ],
        before
    );
    drop(host);
    let metrics = neuron::NeuronMetricsGroupCommitWriterV1::open(
        support::file(root.path(), "metrics")?,
        context.scope_digest,
        generation(1),
    )?;
    assert_eq!(metrics.completed_execution_count(), 1);
    println!(
        "HEPTA_CANONICAL_NEURON actual_worker=1 actual_publication=1 repeated_neural_port=0 independent_evaluation_installed=false"
    );
    Ok(())
}

#[tokio::test]
async fn actual_worker_publication_resumes_to_original_missing_evaluation_boundary() -> Result<()> {
    exercise(Case::MissingEvaluation).await
}
#[tokio::test]
async fn continuation_rejects_different_actual_request_even_with_matching_objective_and_ndu()
-> Result<()> {
    exercise(Case::DifferentRequest).await
}
#[tokio::test]
async fn continuation_rejects_same_config_token_from_foreign_live_owner() -> Result<()> {
    exercise(Case::ForeignOwnerToken).await
}
#[tokio::test]
async fn post_publication_owner_drift_prevents_canonical_use() -> Result<()> {
    exercise(Case::OwnerDrift).await
}
#[tokio::test]
async fn published_owner_retains_exclusive_witness_and_rejects_second_writer() -> Result<()> {
    exercise(Case::WitnessExclusiveWriter).await
}
#[tokio::test]
async fn post_publication_deadline_is_not_renewed_at_resume() -> Result<()> {
    exercise(Case::Deadline).await
}
#[tokio::test]
async fn publication_cannot_be_transferred_to_an_identical_second_prefix() -> Result<()> {
    exercise(Case::ForeignPrefix).await
}
#[tokio::test]
async fn issued_request_cannot_fall_back_to_the_pure_sparse_port() -> Result<()> {
    exercise(Case::PureFallback).await
}
#[tokio::test]
async fn actual_worker_resource_abstention_cannot_become_canonical_success() -> Result<()> {
    exercise(Case::ResourceAbstention).await
}
