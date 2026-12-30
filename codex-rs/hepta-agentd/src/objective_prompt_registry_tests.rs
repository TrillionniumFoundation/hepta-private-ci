//! Signed ObjectiveStart reads the actual retained Prompt owner and stays unready.

use codex_hepta_prompt_optimizer::canonical::EnumeratedPromptCandidatesV1;
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;

use crate::PromptRegistryCurrentV1;
use crate::prompt_runtime::RegisteredPromptFixture;

use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
struct PromptObservation {
    record: RunStartRecordV1,
    registry: PromptRegistryCurrentV1,
    candidates: EnumeratedPromptCandidatesV1,
}

struct PromptReader {
    request: PromptEnumerationRequestV1,
    seen: Mutex<Vec<PromptObservation>>,
}

impl AgentdIntelligenceInvocationProviderV1 for PromptReader {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "published material required".to_string(),
        ))
    }

    fn build_published(
        &self,
        _identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let registry = objective
            .current_prompt_registry()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let mut request = self.request.clone();
        request.objective_digest = record.snapshot.objective_digest;
        let mut wrong = request.clone();
        wrong.objective_digest = digest("another-objective");
        assert!(
            objective
                .enumerate_prompt_candidates(&registry, wrong)
                .unwrap_err()
                .to_string()
                .contains("objective differs")
        );
        let mut wrong = request.clone();
        wrong.model_tuple.model_version = "another-model".to_string();
        assert!(
            objective
                .enumerate_prompt_candidates(&registry, wrong)
                .unwrap_err()
                .to_string()
                .contains("model tuple differs")
        );
        let candidates = objective
            .enumerate_prompt_candidates(&registry, request)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        self.seen.lock().unwrap().push(PromptObservation {
            record: record.clone(),
            registry,
            candidates,
        });
        Err(AgentdError::Protocol(
            "prompt owner read; remaining owners unavailable".to_string(),
        ))
    }
}

#[tokio::test]
async fn signed_objective_enumerates_original_prompt_owner_and_rejects_changed_publication_inputs()
{
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let pipeline = fixture.state.prompt_pipeline_owner();
    let temporary = tempfile::tempdir().unwrap();
    let registered =
        RegisteredPromptFixture::install(&pipeline, &temporary.path().join("authority"));
    let current = pipeline.current_registry().unwrap();
    let provider = Arc::new(PromptReader {
        request: registered.request(digest("unused-until-real-objective")),
        seen: Mutex::new(Vec::new()),
    });
    let owner = install(&fixture, Arc::clone(&provider));
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let mut ingress = request(&fixture, /*sequence*/ 1, &["read"]);
    ingress.body.prompt_registry_digest = current.snapshot_digest.to_string();
    ingress.body.model_tuple_digest = registered.tuple.digest().to_string();
    sign_request(&fixture, &mut ingress);
    let error = client.objective_start(ingress.clone()).await.unwrap_err();
    assert!(
        error
            .to_string()
            .contains("prompt owner read; remaining owners unavailable"),
        "{error}"
    );
    let published = owner.get(&id(&ingress.body.run_id)).unwrap().unwrap();
    let expected = pipeline
        .enumerate_candidates(registered.request(published.record().snapshot.objective_digest))
        .unwrap();
    assert_eq!(
        provider.seen.lock().unwrap().as_slice(),
        &[PromptObservation {
            record: published.record().clone(),
            registry: current,
            candidates: expected
        }]
    );
    assert_eq!(pipeline.runtime_owner().staged_count().unwrap(), 0);
    assert!(
        client
            .run_status(ingress.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );

    registered.revoke(&pipeline);
    let error = client.objective_start(ingress.clone()).await.unwrap_err();
    assert!(
        error
            .to_string()
            .contains("prompt registry differs from the authenticated RunStart"),
        "{error}"
    );
    assert_eq!(provider.seen.lock().unwrap().len(), 1);
    let mut fresh = request(&fixture, /*sequence*/ 2, &["read"]);
    fresh.body.prompt_registry_digest = pipeline
        .current_registry()
        .unwrap()
        .snapshot_digest
        .to_string();
    fresh.body.model_tuple_digest = registered.tuple.digest().to_string();
    sign_request(&fixture, &mut fresh);
    let error = client.objective_start(fresh.clone()).await.unwrap_err();
    assert!(
        error.to_string().contains("RequiredFactorUnavailable"),
        "{error}"
    );
    assert!(
        client
            .run_status(fresh.body.run_id)
            .await
            .unwrap()
            .is_none()
    );
    assert!(
        !fixture
            .state
            .identity()
            .home_root
            .join("unused-intelligence-authority.json")
            .exists()
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
