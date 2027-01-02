//! Actual signed control/publication/provider handoff. The remaining seven-owner
//! inputs and authority file use the existing explicit qualification fixture;
//! this test does not certify a production model or task-utility source.

use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_types::Revision;
use pretty_assertions::assert_eq;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdPublishedObjectiveInputV1;
use crate::AgentdState;

use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
struct CapturedInput {
    record: RunStartRecordV1,
    source: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    context: ObjectiveAdmissionContextV1,
    publication: (u64, Digest32, Digest32),
}

struct CaptureProvider {
    inner: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    seen: Arc<Mutex<Vec<CapturedInput>>>,
}

impl AgentdIntelligenceInvocationProviderV1 for CaptureProvider {
    fn build(
        &self,
        _published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the real ObjectiveStart caller must pass published input");
    }

    fn build_from_published_objective(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.seen
            .lock()
            .expect("capture owner")
            .push(CapturedInput {
                record: objective.record().clone(),
                source: objective.source().clone(),
                profile: objective.profile().clone(),
                context: objective.context().clone(),
                publication: (
                    objective.publication().sequence,
                    objective.publication().record_digest,
                    objective.publication().chain_digest,
                ),
            });
        let published = objective.run_start_view(identity)?;
        assert!(std::ptr::eq(published.record(), objective.record()));
        assert!(std::ptr::eq(
            published.publication(),
            objective.publication()
        ));
        let mut different_generation = identity.clone();
        different_generation.spawn_generation = identity
            .spawn_generation
            .checked_add(1)
            .expect("fixture generation remains bounded");
        assert!(
            objective.run_start_view(&different_generation).is_err(),
            "the actual published Objective must reject a different owner generation"
        );
        let mut invocation = self.inner.build(&published)?;
        // Only the Objective stage now comes from the real runtime. Independent
        // task utility/model/current-owner values remain the named test fixture.
        invocation.inputs.objective_envelope = objective.source().clone();
        invocation.inputs.objective_profile = objective.profile().clone();
        invocation.inputs.objective_context = objective.context().clone();
        Ok(invocation)
    }
}

struct LegacyFailure(Arc<AtomicUsize>);

impl AgentdIntelligenceInvocationProviderV1 for LegacyFailure {
    fn build(
        &self,
        _published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Err(AgentdError::Invalid(
            "legacy provider unavailable".to_string(),
        ))
    }
}

struct InputFixture {
    _fixture: Fixture,
    _authority: tempfile::TempDir,
    owner: Arc<AgentdObjectiveInputOwnerV1>,
    request: AuthBusObjectiveIngress,
    client: AgentdClient,
    cancellation: CancellationToken,
    server: tokio::task::JoinHandle<Result<(), AgentdError>>,
}

impl InputFixture {
    async fn start(
        wrap: impl FnOnce(
            Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    ) -> Self {
        Self::start_with_config(wrap, false).await
    }

    async fn start_with_config(
        wrap: impl FnOnce(
            Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        retain_original_config: bool,
    ) -> Self {
        Self::start_with_profile_and_setup(
            wrap,
            retain_original_config,
            ServingProfile::Development,
            |_, _, _| {},
        )
        .await
    }

    async fn start_with_profile_and_setup(
        wrap: impl FnOnce(
            Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        retain_original_config: bool,
        profile: ServingProfile,
        setup: impl FnOnce(
            &Arc<AgentdState>,
            &mut Option<Arc<std::sync::Mutex<crate::AgentdConfig>>>,
            &AuthBusObjectiveIngress,
        ),
    ) -> Self {
        Self::start_with_profile_setup_and_sequence(wrap, retain_original_config, profile, 1, setup)
            .await
    }

    async fn start_with_profile_setup_and_sequence(
        wrap: impl FnOnce(
            Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        retain_original_config: bool,
        profile: ServingProfile,
        signed_sequence: u64,
        setup: impl FnOnce(
            &Arc<AgentdState>,
            &mut Option<Arc<std::sync::Mutex<crate::AgentdConfig>>>,
            &AuthBusObjectiveIngress,
        ),
    ) -> Self {
        assert!(signed_sequence > 0, "real signed sequence");
        let mut fixture = if retain_original_config {
            Fixture::with_profile_and_config(profile, true).await
        } else {
            Fixture::with_profile(profile).await
        };
        let mut request = request(&fixture, /*sequence*/ 1, &["read"]);
        // Keep the tested source/body; reserve an earlier signed publication
        // only for fixtures that explicitly request historical training.
        request.sequence = signed_sequence;
        request.message_id = format!("objective:{signed_sequence}");
        request.body.authority_epoch = 11;
        sign_request(&fixture, &mut request);
        setup(&fixture.state, &mut fixture.config, &request);
        let (authority, runner, provider) =
            crate::intelligence_product::memory_request_invocation_fixture(
                fixture.state.identity(),
                &profile_json(),
                std::slice::from_ref(&request),
            );
        assert!(fixture.state.intelligence_product.set(runner).is_ok());
        assert!(
            fixture
                .state
                .intelligence_invocation
                .set(wrap(provider))
                .is_ok()
        );
        let owner = Arc::new(
            AgentdObjectiveInputOwnerV1::new(
                fixture.state.identity().agent_id.clone(),
                /*generation*/ 1,
                ObjectiveInputCapacityV1 {
                    maximum_records: 4,
                    maximum_objective_bytes: 1_048_576,
                },
            )
            .expect("existing observation owner"),
        );
        let (client, cancellation, server) = attach(&fixture, Arc::clone(&owner)).await;
        Self {
            _fixture: fixture,
            _authority: authority,
            owner,
            request,
            client,
            cancellation,
            server,
        }
    }

    async fn stop(self) {
        self.cancellation.cancel();
        self.server
            .await
            .expect("control task")
            .expect("control shutdown");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_objective_inputs_reach_canonical_provider_and_real_objective_owner() {
    let seen = Arc::new(Mutex::new(Vec::new()));
    let captured = Arc::clone(&seen);
    let test = InputFixture::start(move |inner| {
        Arc::new(CaptureProvider {
            inner,
            seen: captured,
        })
    })
    .await;
    let before = now_ms().expect("clock") * 1_000;
    let admitted = test
        .client
        .objective_start(test.request.clone())
        .await
        .expect("signed start");
    assert!(matches!(
        admitted,
        ObjectiveStartOutcome::Admitted { receipt } if receipt.disposition == "canonical_ready"
    ));
    let after = now_ms().expect("clock") * 1_000;
    let observed = test
        .owner
        .get(&id(&test.request.body.run_id))
        .expect("actual owner read")
        .expect("actual signed publication");
    let values = seen.lock().expect("capture owner").clone();
    let [actual] = values.as_slice() else {
        panic!("one actual provider invocation");
    };
    assert!((before..=after).contains(&actual.context.now_unix_micros));
    let source = decode_source_envelope_json_v1(test.request.body.source_envelope_json.as_bytes())
        .expect("signed request source");
    let profile =
        decode_admission_profile_json_v1(&profile_json()).expect("selected owner profile");
    let expected = CapturedInput {
        record: observed.record().clone(),
        context: ObjectiveAdmissionContextV1 {
            revision: Revision::new(test.request.body.objective_revision).expect("revision"),
            now_unix_micros: actual.context.now_unix_micros,
            selected_profile_digest: profile.digest().expect("profile digest"),
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: id(&test.request.issuer_id),
                source_digest: source.structured_intent.provenance.source_digest,
            },
        },
        source,
        profile,
        publication: (
            observed.publication_sequence(),
            observed.record_digest(),
            observed.chain_digest(),
        ),
    };
    assert_eq!(actual, &expected);
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("actual run owner")
            .is_some()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_objective_inputs_keep_legacy_provider_error_and_publication() {
    let calls = Arc::new(AtomicUsize::new(0));
    let observed_calls = Arc::clone(&calls);
    let test = InputFixture::start(move |_inner| Arc::new(LegacyFailure(observed_calls))).await;
    let error = test
        .client
        .objective_start(test.request.clone())
        .await
        .expect_err("original provider error")
        .to_string();
    assert!(error.contains("legacy provider unavailable"), "{error}");
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert!(
        test.owner
            .get(&id(&test.request.body.run_id))
            .expect("real owner")
            .is_some()
    );
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("actual run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn invalid_signed_objective_never_reaches_published_input_provider() {
    let seen = Arc::new(Mutex::new(Vec::new()));
    let captured = Arc::clone(&seen);
    let test = InputFixture::start(move |inner| {
        Arc::new(CaptureProvider {
            inner,
            seen: captured,
        })
    })
    .await;
    let mut invalid = test.request.clone();
    invalid.signature_hex = "00".repeat(64);
    let error = test
        .client
        .objective_start(invalid)
        .await
        .expect_err("real AuthBus refuses invalid signature")
        .to_string();
    assert!(error.contains("objective signature"), "{error}");
    assert!(seen.lock().expect("capture owner").is_empty());
    assert!(
        test.owner
            .get(&id(&test.request.body.run_id))
            .expect("real owner")
            .is_none()
    );
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("actual run owner")
            .is_none()
    );
    test.stop().await;
}

#[path = "objective_compiled_action_tests.rs"]
mod compiled_actions;

#[path = "objective_provider_budget_tests.rs"]
mod provider_budget;

#[path = "objective_prompt_registry_tests.rs"]
mod prompt_registry;

#[path = "objective_initial_memory_tests.rs"]
mod initial_memory;
