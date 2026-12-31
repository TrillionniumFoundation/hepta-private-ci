//! The signed Objective path borrows its actual Agentd Prompt registry owner.
//! The probe stops before constructing an invocation or any Context/use grant.

use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_eq;

use crate::PromptRegistryCurrentV1;
use crate::objective_runtime::AgentdPublishedObjectiveWorkV1;

use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
struct PromptObservation {
    agent: AgentId,
    generation: u64,
    record: RunStartRecordV1,
    registry: PromptRegistryCurrentV1,
}

struct PromptReaderProvider {
    seen: Arc<Mutex<Vec<PromptObservation>>>,
    retained: Arc<Mutex<Option<AgentdPublishedObjectiveWorkV1>>>,
}

impl AgentdIntelligenceInvocationProviderV1 for PromptReaderProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the actual caller must supply its published owner view");
    }

    fn build_from_published_objective(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let registry = objective
            .current_prompt_registry()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        self.seen
            .lock()
            .expect("probe observations")
            .push(PromptObservation {
                agent: identity.agent_id.clone(),
                generation: identity.spawn_generation,
                record: objective.record().clone(),
                registry,
            });
        *self.retained.lock().expect("probe retained work") = Some(objective.to_owned_work());
        Err(AgentdError::Invalid(
            "read-only Prompt registry probe completed".to_string(),
        ))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_objective_prompt_reader_uses_retained_agentd_owner() {
    let seen = Arc::new(Mutex::new(Vec::new()));
    let retained = Arc::new(Mutex::new(None));
    let observations = Arc::clone(&seen);
    let captured_work = Arc::clone(&retained);
    let test = InputFixture::start(move |_other_owner_fixture| {
        Arc::new(PromptReaderProvider {
            seen: observations,
            retained: captured_work,
        })
    })
    .await;
    let prompt_owner = test._fixture.state.prompt_pipeline_owner();
    let expected_registry = prompt_owner
        .current_registry()
        .expect("actual Prompt owner");
    let staged_before = prompt_owner
        .runtime_owner()
        .staged_count()
        .expect("actual Prompt runtime");

    let error = test
        .client
        .objective_start(test.request.clone())
        .await
        .expect_err("read-only probe does not construct an invocation")
        .to_string();
    assert!(
        error.contains("read-only Prompt registry probe completed"),
        "{error}"
    );
    let publication = test
        .owner
        .get(&id(&test.request.body.run_id))
        .expect("original observation owner")
        .expect("actual signed RunStart publication");
    assert_eq!(
        seen.lock().expect("probe observations").as_slice(),
        &[PromptObservation {
            agent: test._fixture.state.identity().agent_id.clone(),
            generation: test._fixture.state.identity().spawn_generation,
            record: publication.record().clone(),
            registry: expected_registry,
        }]
    );
    let work = retained
        .lock()
        .expect("probe retained work")
        .take()
        .expect("actual provider owned copy");
    assert_eq!(
        work.view()
            .current_prompt_registry()
            .expect("same retained owner"),
        expected_registry
    );
    assert_eq!(work.view().record(), publication.record());
    assert_eq!(
        prompt_owner
            .current_registry()
            .expect("actual Prompt owner"),
        expected_registry
    );
    assert_eq!(
        prompt_owner
            .runtime_owner()
            .staged_count()
            .expect("actual Prompt runtime"),
        staged_before
    );
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("original run owner")
            .is_none()
    );
    drop(work);
    drop(prompt_owner);
    test.stop().await;
}
