//! Actual Core HTTP transport regression with qualification-only source facts.
//! This exercises the real finalization, original policy lease, encoded body
//! and terminal seam. It does not qualify a production Memory admission owner.

use std::fmt;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::HostedModelConfigurationObservationV1;
use futures::future::BoxFuture;
use pretty_assertions::assert_eq;

use super::*;

#[path = "model_provider_policy_objective_submission_tests.rs"]
mod submission_tests;

struct AttemptProbe {
    expected_attempt: String,
    expected_thread: String,
    expected_turn: String,
    configuration: Arc<HostedModelConfigurationObservationV1>,
    policy: Arc<ProviderPolicyState>,
    reject_body: bool,
    guard: Mutex<Option<EphemeralModelInputFinalUseBinding>>,
    bodies: Mutex<Vec<Vec<u8>>>,
    terminals: Mutex<Vec<EncodedRequestTerminal>>,
}

impl fmt::Debug for AttemptProbe {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AttemptProbe").finish_non_exhaustive()
    }
}

struct ProbeGuard(Arc<AttemptProbe>);

impl EphemeralModelInputFinalUseGuard for ProbeGuard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Err(ModelProviderPolicyError::new(
            "fixture_finalized_binding_required",
            "Core must pass its actual physical invocation",
        ))))
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            let probe = &self.0;
            let bindings = probe
                .policy
                .bindings
                .lock()
                .expect("original policy bindings");
            let actual = bindings.last().expect("original policy already admitted");
            assert_eq!(
                (&binding.attempt_id, &binding.request_binding_id),
                (&actual.attempt_id, &actual.request_binding_id)
            );
            assert!(actual.has_ephemeral_input);
            assert_eq!(
                (&binding.attempt_id, &binding.thread_id, &binding.turn_id),
                (
                    &probe.expected_attempt,
                    &probe.expected_thread,
                    &probe.expected_turn
                ),
            );
            assert_eq!(binding.transport, ModelProviderTransport::Http);
            assert!(binding.ephemeral_input_sha256.is_some());
            assert!(binding.ephemeral_input_witness_sha256.is_some());
            assert!(binding.previous_response_id_sha256.is_none());
            probe.configuration.revalidate_for_request(
                &binding.provider_id,
                &binding.model,
                Some(binding.request_kind),
            )?;
            assert!(
                probe
                    .guard
                    .lock()
                    .expect("one-shot guard")
                    .replace(binding)
                    .is_none()
            );
            Ok(())
        })
    }
}

impl EncodedRequestBodyObserver for AttemptProbe {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            assert!(self.guard.lock().expect("guard binding").is_some());
            self.configuration
                .revalidate()
                .map_err(|error| error.detail().to_owned())?;
            let mut bodies = self.bodies.lock().expect("actual bodies");
            assert!(
                bodies.is_empty(),
                "one observer belongs to one physical attempt"
            );
            bodies.push(body.to_vec());
            if self.reject_body {
                Err("fixture refused the actual encoded bytes".to_owned())
            } else {
                Ok(())
            }
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            assert_eq!(self.bodies.lock().expect("body").len(), 1);
            assert!(self.policy.terminal_count.load(Ordering::SeqCst) > 0);
            let mut terminals = self.terminals.lock().expect("actual terminal");
            assert!(terminals.is_empty());
            terminals.push(terminal);
            Ok(())
        })
    }
}

struct ObservedInput {
    calls: AtomicUsize,
    attempts: Mutex<Vec<Arc<AttemptProbe>>>,
    policy: Arc<ProviderPolicyState>,
    reject_body: bool,
}

impl ObservedInput {
    fn new(policy: Arc<ProviderPolicyState>, reject_body: bool) -> Arc<Self> {
        Arc::new(Self {
            calls: AtomicUsize::new(0),
            attempts: Mutex::new(Vec::new()),
            policy,
            reject_body,
        })
    }

    fn attempts(&self) -> Vec<Arc<AttemptProbe>> {
        self.attempts.lock().expect("attempt observations").clone()
    }
}

impl EphemeralModelInputContributor for ObservedInput {
    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        let result = (|| {
            let call = self.calls.fetch_add(1, Ordering::SeqCst) + 1;
            let marker = format!("observer-source-{call}: \"猫\" & <tag>");
            let configuration = input
                .turn_store
                .get::<HostedModelConfigurationObservationV1>()
                .expect("observation from the actual ModelClient owner");
            configuration.revalidate_for_request(
                input.provider_id,
                input.model,
                Some(input.request_kind),
            )?;
            let probe = Arc::new(AttemptProbe {
                expected_attempt: input.attempt_id.to_owned(),
                expected_thread: input.thread_id.to_owned(),
                expected_turn: input.turn_id.to_owned(),
                configuration,
                policy: Arc::clone(&self.policy),
                reject_body: self.reject_body,
                guard: Mutex::new(None),
                bodies: Mutex::new(Vec::new()),
                terminals: Mutex::new(Vec::new()),
            });
            let proposal = EphemeralModelInputProposal::new(
                EphemeralModelInputSource::parse(EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE)?,
                input.attempt_id,
                input.base_logical_request_sha256.clone(),
                input.thread_id,
                input.turn_id,
                digest(b"qualification-observer-source-binding"),
                digest(marker.as_bytes()),
                marker.clone(),
                u32::try_from(marker.len()).expect("bounded qualification content"),
            )?
            .with_final_use_guard(Box::new(ProbeGuard(Arc::clone(&probe))))
            .with_encoded_body_observer(probe.clone());
            self.attempts
                .lock()
                .expect("attempt observations")
                .push(probe);
            Ok(Some(proposal))
        })();
        Box::pin(std::future::ready(result))
    }
}

fn observed_extensions(
    policy: Arc<ProviderPolicyState>,
    source: Arc<ObservedInput>,
) -> Arc<codex_extension_api::ExtensionRegistry<Config>> {
    let mut extensions = ExtensionRegistryBuilder::<Config>::new();
    extensions.model_provider_policy_contributor(test_provider_policy(policy));
    extensions.ephemeral_model_input_contributor(source);
    Arc::new(extensions.build())
}

#[test]
fn proposal_observer_receives_actual_http_bytes_and_same_attempt_terminal() -> Result<()> {
    run_http_policy_test(async {
        let server = start_mock_server().await;
        let response = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created("observer-response"),
                ev_completed("observer-response"),
            ]),
        )
        .await;
        let policy = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
        policy.terminal_release.add_permits(4);
        let source = ObservedInput::new(Arc::clone(&policy), /*reject_body*/ false);
        let test = test_codex()
            .with_config(|config| {
                config.model_provider.supports_websockets = true;
                config.model_provider.request_max_retries = Some(0);
                config.model_provider.stream_max_retries = Some(0);
            })
            .with_extensions(observed_extensions(
                Arc::clone(&policy),
                Arc::clone(&source),
            ))
            .build_with_auto_env(&server)
            .await?;
        test.submit_turn("actual physical observer path").await?;
        assert_eq!(response.requests().len(), 1);
        let attempts = source.attempts();
        assert_eq!(attempts.len(), 1);
        let received = server.received_requests().await.expect("actual HTTP body");
        let physical: Vec<_> = received
            .iter()
            .filter(|request| {
                request.method == Method::POST && request.url.path().ends_with("/responses")
            })
            .collect();
        assert_eq!(physical.len(), 1);
        assert_eq!(
            *attempts[0].bodies.lock().expect("observed bytes"),
            vec![physical[0].body.clone()]
        );
        assert_eq!(
            *attempts[0]
                .terminals
                .lock()
                .expect("same observer terminal"),
            vec![EncodedRequestTerminal::Completed {
                response_id: "observer-response".to_owned()
            },]
        );
        let binding = attempts[0]
            .guard
            .lock()
            .expect("guard")
            .clone()
            .expect("binding");
        let policy_bindings = policy.bindings.lock().expect("original policy").clone();
        assert_eq!(
            (&binding.attempt_id, &binding.request_binding_id),
            (
                &policy_bindings[0].attempt_id,
                &policy_bindings[0].request_binding_id
            )
        );
        assert_eq!(policy.begin_count.load(Ordering::SeqCst), 1);
        assert_eq!(policy.terminal_count.load(Ordering::SeqCst), 1);
        let body = response.single_request().body_json();
        assert_eq!(body["store"], false);
        assert!(body.get("prompt_cache_key").is_none());
        assert_eq!(
            body["input"]
                .as_array()
                .expect("input")
                .last()
                .expect("ephemeral user item")["role"],
            "user"
        );
        test.codex.flush_rollout().await?;
        let rollout = std::fs::read_to_string(test.codex.rollout_path().expect("rollout"))?;
        assert!(!rollout.contains("observer-source-"));
        Ok(())
    })
}

#[test]
fn proposal_observer_rejection_prevents_actual_http_after_finalized_guard() -> Result<()> {
    run_http_policy_test(async {
        let server = start_mock_server().await;
        let policy = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
        policy.terminal_release.add_permits(4);
        let source = ObservedInput::new(Arc::clone(&policy), /*reject_body*/ true);
        let test = test_codex()
            .with_config(|config| {
                config.model_provider.request_max_retries = Some(0);
                config.model_provider.stream_max_retries = Some(0);
            })
            .with_extensions(observed_extensions(
                Arc::clone(&policy),
                Arc::clone(&source),
            ))
            .build_with_auto_env(&server)
            .await?;
        test.submit_turn("observer rejection must fence the real transport")
            .await?;
        let attempts = source.attempts();
        assert_eq!(attempts.len(), 1);
        assert!(attempts[0].guard.lock().expect("guard").is_some());
        assert_eq!(attempts[0].bodies.lock().expect("actual body").len(), 1);
        assert_eq!(
            *attempts[0]
                .terminals
                .lock()
                .expect("same attempt rejection terminal"),
            vec![EncodedRequestTerminal::Rejected {
                reason_code: "provider_http_not_dispatched".to_owned(),
            },]
        );
        assert!(
            server
                .received_requests()
                .await
                .unwrap_or_default()
                .is_empty()
        );
        assert_eq!(policy.begin_count.load(Ordering::SeqCst), 1);
        assert_eq!(policy.terminal_count.load(Ordering::SeqCst), 1);
        Ok(())
    })
}

#[test]
fn auth_retry_gets_a_fresh_proposal_observer_and_never_replays_the_previous_one() -> Result<()> {
    run_http_policy_test(async {
        let server = start_mock_server().await;
        let response = mount_response_sequence(
            &server,
            vec![
                ResponseTemplate::new(401).set_body_string("unauthorized"),
                ResponseTemplate::new(200)
                    .insert_header("content-type", "text/event-stream")
                    .set_body_string(sse(vec![
                        ev_response_created("observer-retry"),
                        ev_completed("observer-retry"),
                    ])),
            ],
        )
        .await;
        let auth_fixture = super::super::client::ProviderAuthCommandFixture::new(&[
            "catalog-token",
            "first-token",
            "second-token",
        ])?;
        let auth = auth_fixture.auth();
        let policy = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
        policy.terminal_release.add_permits(4);
        let source = ObservedInput::new(Arc::clone(&policy), /*reject_body*/ false);
        let test = test_codex()
            .with_config(move |config| {
                config.model_provider.auth = Some(auth);
                config.model_provider.env_key = None;
                config.model_provider.experimental_bearer_token = None;
                config.model_provider.requires_openai_auth = false;
                config.model_provider.request_max_retries = Some(0);
                config.model_provider.stream_max_retries = Some(0);
            })
            .with_extensions(observed_extensions(
                Arc::clone(&policy),
                Arc::clone(&source),
            ))
            .build_with_auto_env(&server)
            .await?;
        test.submit_turn("fresh physical observer after authorization recovery")
            .await?;
        assert_eq!(response.requests().len(), 2);
        let attempts = source.attempts();
        assert_eq!(attempts.len(), 2);
        assert_ne!(attempts[0].expected_attempt, attempts[1].expected_attempt);
        let received = server.received_requests().await.expect("physical requests");
        let physical: Vec<_> = received
            .iter()
            .filter(|request| {
                request.method == Method::POST && request.url.path().ends_with("/responses")
            })
            .collect();
        assert_eq!(physical.len(), 2);
        for (index, attempt) in attempts.iter().enumerate() {
            assert_eq!(
                *attempt.bodies.lock().expect("exact current bytes"),
                vec![physical[index].body.clone()]
            );
            let text = String::from_utf8(physical[index].body.clone())?;
            assert!(text.contains(&format!("observer-source-{}", index + 1)));
            assert!(!text.contains(&format!("observer-source-{}", 2 - index)));
        }
        // Immediate HTTP rejection closes this physical attempt with Rejected.
        // It must neither become completed delivery nor reach the fresh observer.
        assert_eq!(
            *attempts[0]
                .terminals
                .lock()
                .expect("same attempt rejection terminal"),
            vec![EncodedRequestTerminal::Rejected {
                reason_code: "provider_http_unauthorized".to_owned(),
            },]
        );
        assert_eq!(
            *attempts[1].terminals.lock().expect("fresh stream terminal"),
            vec![EncodedRequestTerminal::Completed {
                response_id: "observer-retry".to_owned()
            },]
        );
        assert_eq!(policy.begin_count.load(Ordering::SeqCst), 2);
        assert_eq!(policy.terminal_count.load(Ordering::SeqCst), 2);
        Ok(())
    })
}
