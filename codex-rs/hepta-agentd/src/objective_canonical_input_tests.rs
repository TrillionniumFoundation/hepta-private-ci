//! Real signed ingress and durable replay; the inspection provider deliberately
//! refuses downstream work and never fabricates a successful run or evaluation.

use std::sync::Mutex;

use codex_hepta_intelligence::PublishedObjectiveRunV1;
use codex_hepta_learning_ledger::RunStartRecordV1;

use super::*;
use crate::AgentdCanonicalObjectiveMaterialV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::IntelligenceAuthorityVerifierV1;

#[derive(Clone, Debug, Eq, PartialEq)]
struct Observed {
    body: Vec<u8>,
    record: RunStartRecordV1,
    publication: PublishedObjectiveRunV1,
}

#[derive(Default)]
struct InspectingProvider {
    observations: Mutex<Vec<Observed>>,
    substitute_inputs: bool,
}

impl AgentdIntelligenceInvocationProviderV1 for InspectingProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "missing published material".to_string(),
        ))
    }

    fn build_published(
        &self,
        _identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        material: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        material.require_record(record)?;
        let source = material.objective_envelope();
        let profile = material.objective_profile();
        let context = material.objective_context();
        assert_eq!(
            decode_source_envelope_json_v1(material.signed_body().source_envelope_json.as_bytes())
                .unwrap(),
            *source,
        );
        material.require_inputs(source, profile, context)?;
        let mut other_record = record.clone();
        other_record.snapshot.run_id = id("run.other");
        assert!(material.require_record(&other_record).is_err());
        let mut other_source = source.clone();
        other_source.intent_digest = digest("substituted source");
        assert!(
            material
                .require_inputs(&other_source, profile, context)
                .is_err()
        );
        let mut other_profile = profile.clone();
        other_profile.principal_scope_digest = digest("substituted profile");
        assert!(
            material
                .require_inputs(source, &other_profile, context)
                .is_err()
        );
        let mut other_context = context.clone();
        other_context.selected_profile_digest = digest("substituted context");
        assert!(
            material
                .require_inputs(source, profile, &other_context)
                .is_err()
        );
        self.observations.lock().unwrap().push(Observed {
            body: serde_json::to_vec(material.signed_body()).unwrap(),
            record: record.clone(),
            publication: material.publication().clone(),
        });
        if self.substitute_inputs {
            // Reuse existing test inputs only as a rejected substitution, never
            // as evidence of a real owner, successful run or learning result.
            let other = crate::intelligence_product::tests::fixture();
            return Ok(AgentdIntelligenceInvocationV1 {
                request: other.request,
                inputs: other.inputs,
                intuition_product: None,
            });
        }
        Err(AgentdError::Invalid(
            "downstream owners deliberately unavailable".to_string(),
        ))
    }
}

fn install<P: AgentdIntelligenceInvocationProviderV1 + 'static>(
    fixture: &Fixture,
    provider: Arc<P>,
) -> Arc<AgentdObjectiveInputOwnerV1> {
    let identity = fixture.state.identity();
    let runner = AgentdIntelligenceProductRunnerV1::new(
        identity
            .home_root
            .join("unused-intelligence-authority.json"),
        IntelligenceAuthorityVerifierV1 {
            signer_id: "host.fixture".to_string(),
            verifying_key: fixture.key.verifying_key().to_bytes(),
        },
    )
    .unwrap();
    assert!(
        fixture
            .state
            .intelligence_product
            .set(Arc::new(runner))
            .is_ok()
    );
    assert!(fixture.state.intelligence_invocation.set(provider).is_ok());

    Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    )
}

#[tokio::test]
async fn canonical_objective_handoff_uses_signed_bytes_and_the_durable_owner_record() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let provider = Arc::new(InspectingProvider::default());
    let owner = install(&fixture, Arc::clone(&provider));
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let signed = request(&fixture, 1, &["read"]);
    assert!(client.objective_start(signed.clone()).await.is_err());
    let captured = owner.get(&id(&signed.body.run_id)).unwrap().unwrap();
    let observations = provider.observations.lock().unwrap().clone();
    assert_eq!(observations.len(), 1);
    assert_eq!(
        observations[0].body,
        serde_json::to_vec(&signed.body).unwrap()
    );
    assert_eq!(&observations[0].record, captured.record());
    assert_eq!(
        observations[0].publication.run_start,
        captured.record().snapshot
    );
    assert_eq!(
        observations[0].publication.publication.record_digest,
        captured.record_digest()
    );
    assert_eq!(
        observations[0].publication.authority,
        AuthorityPosture::DENY_ALL
    );
    assert!(
        client
            .run_status(signed.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[tokio::test]
async fn canonical_objective_handoff_refuses_missing_tampered_and_cross_run_material() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let provider = Arc::new(InspectingProvider::default());
    let owner = install(&fixture, Arc::clone(&provider));
    let (client, cancellation, task) = attach(&fixture, owner).await;
    let signed = request(&fixture, 1, &["read"]);
    let mut missing = signed.clone();
    missing.body.source_envelope_json.clear();
    sign_request(&fixture, &mut missing);
    assert!(client.objective_start(missing).await.is_err());
    let mut changed = signed.clone();
    changed.body.source_envelope_json.push(' ');
    assert!(client.objective_start(changed.clone()).await.is_err());
    let mut other_run = signed.clone();
    other_run.body.run_id = "run.other".to_string();
    assert!(client.objective_start(other_run).await.is_err());
    assert!(provider.observations.lock().unwrap().is_empty());
    assert!(client.objective_start(signed).await.is_err());
    assert_eq!(provider.observations.lock().unwrap().len(), 1);
    // Even a newly valid signature cannot change the already-published bytes.
    sign_request(&fixture, &mut changed);
    assert!(client.objective_start(changed).await.is_err());
    fixture.trust(/*revoked*/ true);
    assert!(
        client
            .objective_start(request(&fixture, 2, &["read"]))
            .await
            .is_err()
    );
    assert_eq!(provider.observations.lock().unwrap().len(), 1);
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[tokio::test]
async fn canonical_objective_handoff_reopens_journal_but_requires_authenticated_retry() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let first_provider = Arc::new(InspectingProvider::default());
    let owner = install(&fixture, Arc::clone(&first_provider));
    let (client, cancellation, task) = attach(&fixture, owner).await;
    let signed = request(&fixture, 1, &["read"]);
    assert!(client.objective_start(signed.clone()).await.is_err());
    let first = first_provider.observations.lock().unwrap()[0].clone();
    cancellation.cancel();
    task.await.unwrap().unwrap();
    drop(client);
    let Fixture {
        _temp,
        state: previous,
        registry,
        key,
        trust_file,
        checkpoint_file,
    } = fixture;
    let identity = previous.identity().clone();
    assert_eq!(Arc::strong_count(&previous), 1);
    drop(previous);
    let state = crate::AgentdState::new_with_intuition_profile(
        identity,
        registry.clone(),
        /*event_capacity*/ 16,
        ServingProfile::Development,
    )
    .unwrap();
    let fixture = Fixture {
        _temp,
        state: Arc::new(state),
        registry,
        key,
        trust_file,
        checkpoint_file,
    };
    fixture.state.refresh_generation().unwrap();
    let cognitive =
        codex_hepta_cognitive_store::DurableCognitiveStore::open(&fixture.state.identity().layout)
            .await
            .unwrap();
    fixture
        .state
        .attach_cognitive_store(Arc::new(cognitive))
        .unwrap();
    fixture.state.mark_runtime_prerequisites_ready().unwrap();
    fixture.state.mark_app_server_ready().unwrap();
    let authbus = super::super::TextIngress::open(
        fixture.state.identity(),
        fixture.trust_file.clone(),
        fixture.checkpoint_file.clone(),
    )
    .await
    .unwrap();
    assert!(fixture.state.authbus.set(Arc::new(authbus)).is_ok());
    let provider = Arc::new(InspectingProvider::default());
    let owner = install(&fixture, Arc::clone(&provider));
    let (client, cancellation, task) = attach(&fixture, owner).await;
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
    assert!(provider.observations.lock().unwrap().is_empty());
    assert!(
        client
            .run_status(signed.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    assert!(client.objective_start(signed).await.is_err());
    {
        let recovered = provider.observations.lock().unwrap();
        assert_eq!(recovered.len(), 1);
        assert_eq!(recovered[0].body, first.body);
        assert_eq!(recovered[0].record, first.record);
        assert_eq!(
            recovered[0].publication.run_start,
            first.publication.run_start
        );
        assert_eq!(
            recovered[0].publication.publication.record_digest,
            first.publication.publication.record_digest
        );
        assert_eq!(
            recovered[0].publication.publication.disposition,
            codex_hepta_learning_ledger::RunStartAppendDisposition::IdempotentReplay
        );
    }
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[tokio::test]
async fn canonical_objective_handoff_rejects_overridden_provider_substitution_before_owner_work() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let provider = Arc::new(InspectingProvider {
        substitute_inputs: true,
        ..Default::default()
    });
    let owner = install(&fixture, Arc::clone(&provider));
    let (client, cancellation, task) = attach(&fixture, owner).await;
    let signed = request(&fixture, 1, &["read"]);
    let error = client.objective_start(signed.clone()).await.unwrap_err();
    assert!(
        error
            .to_string()
            .contains("provider substituted host-admitted objective inputs")
    );
    assert_eq!(provider.observations.lock().unwrap().len(), 1);
    assert!(
        client
            .run_status(signed.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[path = "objective_prompt_registry_tests.rs"]
mod prompt_registry;

#[path = "objective_invocation_budget_tests.rs"]
mod invocation_budget;
