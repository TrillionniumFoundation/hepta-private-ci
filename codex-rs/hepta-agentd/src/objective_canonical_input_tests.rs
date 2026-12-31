//! Real signed control and original RunStart WAL handoff; no owner readiness claim.
use super::*;
use std::sync::Mutex;

use codex_hepta_intelligence::PublishedObjectiveRunV1;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_types::Revision;

use crate::AgentdCanonicalObjectiveMaterialV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::IntelligenceAuthorityVerifierV1;

const NOT_READY: &str = "canonical handoff observed; remaining owners are not ready";

#[derive(Clone, Debug, Eq, PartialEq)]
struct Captured {
    record: RunStartRecordV1,
    envelope: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    context: ObjectiveAdmissionContextV1,
    published: PublishedObjectiveRunV1,
}

#[derive(Default)]
struct ObservingProvider {
    captures: Mutex<Vec<Captured>>,
}

impl AgentdIntelligenceInvocationProviderV1 for ObservingProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Protocol("published material entry required".to_string()))
    }

    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        objective.require_record(record)?;
        objective.require_inputs(
            objective.objective_envelope(),
            objective.objective_profile(),
            objective.objective_context(),
        )?;
        assert_eq!(record.snapshot.generation, identity.spawn_generation + 1);

        // Exercise invocation's exact-input guard without inventing inputs for
        // the remaining owners or returning a successful prepared run.
        let mut envelope = objective.objective_envelope().clone();
        envelope.locale = "changed-locale".to_string();
        assert!(
            objective
                .require_inputs(
                    &envelope,
                    objective.objective_profile(),
                    objective.objective_context()
                )
                .is_err()
        );
        let mut profile = objective.objective_profile().clone();
        profile.profile_revision = Revision::new(profile.profile_revision.get() + 1).unwrap();
        assert!(
            objective
                .require_inputs(
                    objective.objective_envelope(),
                    &profile,
                    objective.objective_context()
                )
                .is_err()
        );
        let mut context = objective.objective_context().clone();
        context.selected_profile_digest = digest("substituted profile selection");
        assert!(
            objective
                .require_inputs(
                    objective.objective_envelope(),
                    objective.objective_profile(),
                    &context
                )
                .is_err()
        );
        let mut changed = record.clone();
        changed.snapshot.generation += 1;
        assert!(objective.require_record(&changed).is_err());
        changed = record.clone();
        changed.snapshot.fence_digest = digest("substituted fence");
        assert!(objective.require_record(&changed).is_err());
        changed = record.clone();
        changed.authentication.sequence += 1;
        assert!(objective.require_record(&changed).is_err());

        self.captures.lock().unwrap().push(Captured {
            record: record.clone(),
            envelope: objective.objective_envelope().clone(),
            profile: objective.objective_profile().clone(),
            context: objective.objective_context().clone(),
            published: objective.publication().clone(),
        });
        Err(AgentdError::Protocol(NOT_READY.to_string()))
    }
}

fn attach_runner(fixture: &Fixture) {
    // No authority file is manufactured: the provider must stop before the
    // real runner can consume owner state or claim successful preparation.
    let path = fixture
        .state
        .identity()
        .home_root
        .join("unprovisioned-canonical-authority.json");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        path.clone(),
        IntelligenceAuthorityVerifierV1 {
            signer_id: "canonical-test-host".to_string(),
            verifying_key: fixture.key.verifying_key().to_bytes(),
        },
    )
    .unwrap();
    assert!(!path.exists());
    assert!(
        fixture
            .state
            .intelligence_product
            .set(Arc::new(runner))
            .is_ok()
    );
}

fn input_owner(fixture: &Fixture) -> Arc<AgentdObjectiveInputOwnerV1> {
    Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            fixture.state.identity().agent_id.clone(),
            /*generation*/ 1,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    )
}

#[tokio::test]
async fn canonical_objective_handoff_uses_real_publication_and_exact_retry_stays_unready() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let owner = input_owner(&fixture);
    let provider = Arc::new(ObservingProvider::default());
    attach_runner(&fixture);
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(provider.clone())
            .is_ok()
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let request = request(&fixture, /*sequence*/ 1, &["read"]);
    let error = client.objective_start(request.clone()).await.unwrap_err();
    assert!(error.to_string().contains(NOT_READY), "{error}");
    let captured = provider.captures.lock().unwrap()[0].clone();
    let observed = owner.get(&id(&request.body.run_id)).unwrap().unwrap();
    assert_eq!(captured.record, *observed.record());
    assert_eq!(
        captured.envelope,
        decode_source_envelope_json_v1(request.body.source_envelope_json.as_bytes()).unwrap()
    );
    assert_eq!(
        captured.profile,
        decode_admission_profile_json_v1(&profile_json()).unwrap()
    );
    assert_eq!(
        captured.context.selected_profile_digest,
        captured.record.admission.profile_digest
    );
    assert_eq!(
        captured.published.publication.record_digest,
        observed.record_digest()
    );
    assert_eq!(
        captured.published.publication.chain_digest,
        observed.chain_digest()
    );
    assert_eq!(captured.published.authority, AuthorityPosture::DENY_ALL);
    assert!(
        client
            .run_status(request.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    let journal = fixture
        .state
        .identity()
        .home_root
        .join("objective-run-start-v1/journal.bin");
    let original_bytes = std::fs::read(&journal).unwrap();

    let error = client.objective_start(request.clone()).await.unwrap_err();
    assert!(error.to_string().contains(NOT_READY), "{error}");
    let second = provider.captures.lock().unwrap()[1].clone();
    let mut expected = captured;
    expected.published.publication.disposition = RunStartAppendDisposition::IdempotentReplay;
    assert!(second.context.now_unix_micros >= expected.context.now_unix_micros);
    expected.context.now_unix_micros = second.context.now_unix_micros;
    assert_eq!(second, expected);
    assert_eq!(std::fs::read(&journal).unwrap(), original_bytes);
    assert_eq!(
        owner.get(&id(&request.body.run_id)).unwrap(),
        Some(observed)
    );

    // Startup reconciliation still waits for an authenticated owner handoff.
    fixture
        .state
        .objective_runtime
        .get()
        .unwrap()
        .reconcile(
            &fixture.state,
            fixture.state.current_generation().unwrap(),
            now_ms().unwrap(),
        )
        .unwrap();
    assert!(
        client
            .run_status(request.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    assert_eq!(provider.captures.lock().unwrap().len(), 2);

    let mut unsigned = request.clone();
    unsigned.body.runtime_body_digest = digest("unsigned replacement").to_string();
    assert!(client.objective_start(unsigned).await.is_err());
    let mut wrong_generation = request.clone();
    wrong_generation.body.spawn_generation += 1;
    sign_request(&fixture, &mut wrong_generation);
    assert!(client.objective_start(wrong_generation).await.is_err());
    fixture.trust(/*revoked*/ true);
    assert!(client.objective_start(request).await.is_err());
    assert_eq!(provider.captures.lock().unwrap().len(), 2);
    assert_eq!(std::fs::read(journal).unwrap(), original_bytes);
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[tokio::test]
async fn canonical_objective_handoff_keeps_half_configuration_and_production_closed() {
    enum Setup {
        RunnerOnly,
        ProviderOnly,
        ProductionWithoutHost,
    }
    for setup in [
        Setup::RunnerOnly,
        Setup::ProviderOnly,
        Setup::ProductionWithoutHost,
    ] {
        let profile = match setup {
            Setup::RunnerOnly | Setup::ProviderOnly => ServingProfile::Development,
            Setup::ProductionWithoutHost => ServingProfile::Production,
        };
        let fixture = Fixture::with_profile(profile).await;
        let provider = Arc::new(ObservingProvider::default());
        match setup {
            Setup::RunnerOnly => attach_runner(&fixture),
            Setup::ProviderOnly => assert!(
                fixture
                    .state
                    .intelligence_invocation
                    .set(provider.clone())
                    .is_ok()
            ),
            Setup::ProductionWithoutHost => {}
        }
        let (client, cancellation, task) = attach(&fixture, input_owner(&fixture)).await;
        let request = request(&fixture, /*sequence*/ 1, &["read"]);
        let error = client
            .objective_start(request.clone())
            .await
            .unwrap_err()
            .to_string();
        let expected = match setup {
            Setup::RunnerOnly | Setup::ProviderOnly => "canonical_composition_required",
            Setup::ProductionWithoutHost => "production_product_host_required",
        };
        assert!(error.contains(expected), "{error}");
        assert!(provider.captures.lock().unwrap().is_empty());
        assert!(
            client
                .run_status(request.body.run_id)
                .await
                .unwrap()
                .is_none()
        );
        cancellation.cancel();
        task.await.unwrap().unwrap();
    }
}

#[tokio::test]
async fn canonical_objective_handoff_rejects_provider_returned_substitution_before_runner() {
    enum Substitution {
        Envelope,
        Profile,
        Context,
    }
    struct SubstitutingProvider(Substitution);
    impl AgentdIntelligenceInvocationProviderV1 for SubstitutingProvider {
        fn build(
            &self,
            _identity: &AgentdIdentity,
            _record: &RunStartRecordV1,
        ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
            Err(AgentdError::Protocol("published material entry required".to_string()))
        }

        fn build_published(
            &self,
            _identity: &AgentdIdentity,
            _record: &RunStartRecordV1,
            objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
        ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
            let mut invocation = crate::intelligence_product::unprepared_objective_invocation_fixture();
            invocation.inputs.objective_envelope = objective.objective_envelope().clone();
            invocation.inputs.objective_profile = objective.objective_profile().clone();
            invocation.inputs.objective_context = objective.objective_context().clone();
            match self.0 {
                Substitution::Envelope => {
                    invocation.inputs.objective_envelope.locale = "substituted".to_string();
                }
                Substitution::Profile => {
                    invocation.inputs.objective_profile.profile_revision =
                        Revision::new(2).unwrap();
                }
                Substitution::Context => {
                    invocation.inputs.objective_context.now_unix_micros += 1;
                }
            }
            // This is deliberately unprepared. The state boundary must reject
            // its changed objective before invoking any remaining owner.
            Ok(invocation)
        }
    }
    for substitution in [
        Substitution::Envelope,
        Substitution::Profile,
        Substitution::Context,
    ] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let owner = input_owner(&fixture);
        attach_runner(&fixture);
        assert!(
            fixture
                .state
                .intelligence_invocation
                .set(Arc::new(SubstitutingProvider(substitution)))
                .is_ok()
        );
        let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
        let request = request(&fixture, /*sequence*/ 1, &["read"]);
        let error = client.objective_start(request.clone()).await.unwrap_err();
        assert!(
            error
                .to_string()
                .contains("canonical provider substituted host-admitted objective inputs"),
            "{error}"
        );
        assert!(owner.get(&id(&request.body.run_id)).unwrap().is_some());
        assert!(
            client
                .run_status(request.body.run_id)
                .await
                .unwrap()
                .is_none()
        );
        assert!(
            !fixture
                .state
                .identity()
                .home_root
                .join("unprovisioned-canonical-authority.json")
                .exists()
        );
        cancellation.cancel();
        task.await.unwrap().unwrap();
    }
}

#[tokio::test]
async fn canonical_objective_handoff_preserves_legacy_provider_and_source_budget() {
    struct LegacyProvider(Mutex<Vec<RunStartRecordV1>>);
    impl AgentdIntelligenceInvocationProviderV1 for LegacyProvider {
        fn build(
            &self,
            _identity: &AgentdIdentity,
            record: &RunStartRecordV1,
        ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
            self.0.lock().unwrap().push(record.clone());
            Err(AgentdError::Protocol(NOT_READY.to_string()))
        }
    }
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let provider = Arc::new(LegacyProvider(Mutex::new(Vec::new())));
    let owner = input_owner(&fixture);
    attach_runner(&fixture);
    assert!(fixture.state.intelligence_invocation.set(provider.clone()).is_ok());
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let valid = request(&fixture, 1, &["read"]);
    let error = client.objective_start(valid.clone()).await.unwrap_err();
    assert!(error.to_string().contains(NOT_READY), "{error}");
    let observed = owner.get(&id(&valid.body.run_id)).unwrap().unwrap();
    assert_eq!(&provider.0.lock().unwrap()[0], observed.record());
    let journal = fixture.state.identity().home_root.join("objective-run-start-v1/journal.bin");
    let bytes = std::fs::read(&journal).unwrap();

    let mut oversized = request(&fixture, 2, &["read"]);
    oversized.body.source_envelope_json = " ".repeat(32 * 1024 + 1);
    sign_request(&fixture, &mut oversized);
    assert!(client.objective_start(oversized).await.is_err());
    assert_eq!(provider.0.lock().unwrap().len(), 1);
    assert_eq!(std::fs::read(&journal).unwrap(), bytes);
    assert!(client.run_status(valid.body.run_id).await.unwrap().is_none());
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
