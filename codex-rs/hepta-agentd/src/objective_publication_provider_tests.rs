//! Exercise the product builder on the real signed ObjectiveStart worker.
use super::*;
use crate::prompt_runtime::RegisteredPromptFixture;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

fn one_read<T: Send>(value: T) -> impl Fn() -> T + Send + Sync {
    let slot = Mutex::new(Some(value));
    move || {
        slot.lock()
            .unwrap()
            .take()
            .expect("each owner is read once")
    }
}

#[derive(Clone, Copy)]
enum Binding {
    Current,
    WrongPrompt,
    WrongNeuron,
    WrongRequest,
}

fn provider(
    record: &RunStartRecordV1,
    objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    binding: Binding,
    visits: Arc<AtomicUsize>,
) -> Arc<dyn AgentdIntelligenceInvocationProviderV1> {
    let template =
        AgentdIntelligenceInvocationV1::unprepared_publication_readers(record, objective);
    let mut inputs = template.inputs;
    let mut request = template.request;
    match binding {
        Binding::Current => {}
        Binding::WrongPrompt => {
            inputs.prompt_request.registry_snapshot_digest = digest("another registry")
        }
        Binding::WrongNeuron => inputs.neural_tick.body_digest = digest("different body"),
        Binding::WrongRequest => request.legal_candidates.state_digest = digest("other objective"),
    }
    let request = one_read(request);
    let utility = one_read((
        inputs.utility_contributions,
        inputs.utility_profile,
        inputs.utility_scalarization,
        inputs.utility_policy,
    ));
    let neural = one_read((
        inputs.neural_config,
        inputs.neural_tick,
        inputs.neural_previous,
    ));
    let prompt = one_read(inputs.prompt_request);
    let intuition = one_read((inputs.intuition_request, template.intuition_product));
    let context = one_read(inputs.context_request);
    let evaluation = one_read((inputs.evaluation_request, inputs.signed_evaluation));
    let requests = Arc::clone(&visits);
    let prompts = Arc::clone(&visits);
    AgentdIntelligenceInvocationV1::published_provider_with_product(
        move |_, record, material| {
            material.require_record(record)?;
            requests.fetch_add(1, Ordering::SeqCst);
            Ok(request())
        },
        move |_, _| {
            visits.fetch_add(1, Ordering::SeqCst);
            Ok(utility())
        },
        move |_, _| Ok(neural()),
        move |_, record, material| {
            let actual = material
                .current_prompt_registry()
                .map_err(|error| AgentdError::Invalid(error.to_string()))?;
            assert_eq!(
                actual.snapshot_digest,
                record.snapshot.prompt_registry_digest
            );
            prompts.fetch_add(1, Ordering::SeqCst);
            Ok(prompt())
        },
        move |_, _| Ok(intuition()),
        move |_, _| Ok(context()),
        move |_, _| Ok(evaluation()),
    )
}

#[derive(Default)]
struct CheckPublication {
    accepted: Mutex<Vec<Captured>>,
}

impl AgentdIntelligenceInvocationProviderV1 for CheckPublication {
    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let visits = Arc::new(AtomicUsize::new(0));
        let builder = provider(record, objective, Binding::Current, Arc::clone(&visits));
        assert!(builder.build(identity, record).is_err());
        let mut stale = record.clone();
        stale.authentication.sequence += 1;
        assert!(
            builder
                .build_published(identity, &stale, objective)
                .is_err()
        );
        assert_eq!(visits.load(Ordering::SeqCst), 0);
        let invocation = builder.build_published(identity, record, objective)?;
        assert_eq!(visits.load(Ordering::SeqCst), 3);
        let inputs = invocation.inputs;
        objective.require_inputs(
            &inputs.objective_envelope,
            &inputs.objective_profile,
            &inputs.objective_context,
        )?;
        for binding in [
            Binding::WrongPrompt,
            Binding::WrongNeuron,
            Binding::WrongRequest,
        ] {
            let invalid = Arc::new(AtomicUsize::new(0));
            let other = provider(record, objective, binding, Arc::clone(&invalid));
            assert!(other.build_published(identity, record, objective).is_err());
            let reached = if matches!(binding, Binding::WrongRequest) {
                1
            } else {
                3
            };
            assert_eq!(invalid.load(Ordering::SeqCst), reached);
        }
        self.accepted.lock().unwrap().push(Captured {
            record: record.clone(),
            envelope: inputs.objective_envelope,
            profile: inputs.objective_profile,
            context: inputs.objective_context,
            published: objective.publication().clone(),
        });
        // The builder is the subject of this check. No production runner may
        // consume these test-only owners and no action is requested.
        Err(AgentdError::Protocol(NOT_READY.to_string()))
    }
}

#[tokio::test]
async fn published_product_builder_preserves_objective_retry_and_revoked_registry() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let pipeline = fixture.state.prompt_pipeline_owner();
    let tmp = tempfile::tempdir().unwrap();
    let registered = RegisteredPromptFixture::install(&pipeline, &tmp.path().join("authority"));
    let current = pipeline.current_registry().unwrap();
    let observer = Arc::new(CheckPublication::default());
    let owner = input_owner(&fixture);
    attach_runner(&fixture);
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(observer.clone())
            .is_ok()
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let mut ingress = request(&fixture, /*sequence*/ 1, &["read"]);
    ingress.body.prompt_registry_digest = current.snapshot_digest.to_string();
    ingress.body.model_tuple_digest = registered.tuple.digest().to_string();
    sign_request(&fixture, &mut ingress);
    for _ in 0..2 {
        let error = client.objective_start(ingress.clone()).await.unwrap_err();
        assert!(error.to_string().contains(NOT_READY), "{error}");
    }
    let published = owner.get(&id(&ingress.body.run_id)).unwrap().unwrap();
    {
        let rows = observer.accepted.lock().unwrap();
        assert_eq!(rows.len(), 2);
        assert_eq!(&rows[0].record, published.record());
        let mut expected = rows[0].clone();
        expected.context.now_unix_micros = rows[1].context.now_unix_micros;
        expected.published.publication.disposition = RunStartAppendDisposition::IdempotentReplay;
        assert_eq!(rows[1], expected);
        assert_eq!(expected.published.authority, AuthorityPosture::DENY_ALL);
    }
    registered.revoke(&pipeline);
    let error = client.objective_start(ingress.clone()).await.unwrap_err();
    assert!(
        error.to_string().contains("prompt registry differs"),
        "{error}"
    );
    assert_eq!(observer.accepted.lock().unwrap().len(), 2);
    assert_eq!(pipeline.runtime_owner().staged_count().unwrap(), 0);
    assert!(
        client
            .run_status(ingress.body.run_id)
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
