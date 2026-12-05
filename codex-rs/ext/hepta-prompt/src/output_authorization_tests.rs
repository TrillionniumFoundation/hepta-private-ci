use super::*;

use codex_extension_api::ModelProviderOutputBatch;
use codex_extension_api::ModelProviderOutputDecision;

fn output_batch(sequence: u64) -> ModelProviderOutputBatch {
    ModelProviderOutputBatch {
        sequence,
        event_sha256: provider_digest("bounded-output-event"),
        encoded_bytes: 64,
    }
}

#[derive(Clone, Copy)]
enum OutputWithdrawal {
    Refused,
    Removed,
    Replaced,
}

struct OutputFixture {
    withdrawn: Arc<StdMutex<Option<OutputWithdrawal>>>,
    records: Arc<StdMutex<Vec<PromptRuntimeTerminalRecordV1>>>,
    host: PromptRuntimeHost,
    session_store: ExtensionData,
    thread_store: ExtensionData,
    turn_store: ExtensionData,
}

impl OutputFixture {
    fn new() -> Self {
        let withdrawn = Arc::new(StdMutex::new(None));
        let records = Arc::new(StdMutex::new(Vec::new()));
        let flag = Arc::clone(&withdrawn);
        let terminal_records = Arc::clone(&records);
        let prepared = attachment();
        let host = PromptRuntimeHost::new(
            "prompt-output-fixture",
            move |_| {
                let withdrawal = *flag
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                let result = match withdrawal {
                    None => Ok(Some(prepared.clone())),
                    Some(OutputWithdrawal::Refused) => Err(PromptRuntimeHostError::new(
                        "prompt_final_use_revoked",
                        "selection revoked",
                    )),
                    Some(OutputWithdrawal::Removed) => Ok(None),
                    Some(OutputWithdrawal::Replaced) => {
                        let mut replacement = prepared.clone();
                        replacement.deadline_ms += 1;
                        Ok(Some(replacement))
                    }
                };
                Box::pin(std::future::ready(result))
            },
            |_| Box::pin(std::future::ready(Ok(()))),
            move |record| {
                terminal_records
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner)
                    .push(record);
                Box::pin(std::future::ready(Ok(())))
            },
        )
        .unwrap_or_else(|error| panic!("host: {error}"));
        let (session_store, thread_store, turn_store) = stores();
        Self {
            withdrawn,
            records,
            host,
            session_store,
            thread_store,
            turn_store,
        }
    }

    fn withdraw(&self, withdrawal: OutputWithdrawal) {
        *self
            .withdrawn
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = Some(withdrawal);
    }

    fn restore(&self) {
        *self
            .withdrawn
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = None;
    }

    async fn begin(&self) -> Box<dyn ModelProviderAttemptLease> {
        self.try_begin()
            .await
            .unwrap_or_else(|error| panic!("provider begin: {}", error.detail()))
    }

    async fn try_begin(
        &self,
    ) -> Result<Box<dyn ModelProviderAttemptLease>, ModelProviderPolicyError> {
        let extension = PromptRuntimeExtension {
            host: self.host.clone(),
        };
        let (session_store, thread_store, turn_store) =
            (&self.session_store, &self.thread_store, &self.turn_store);
        let thread_id = ThreadId::from_string(thread_store.level_id())
            .unwrap_or_else(|error| panic!("thread: {error}"));
        let fragments = extension
            .contribute_turn_context(TurnContextContributionInput {
                thread_id,
                turn_id: turn_store.level_id(),
                session_store,
                thread_store,
                turn_store,
                model_context_window: Some(128_000),
            })
            .await;
        assert_eq!(fragments.len(), 1);
        let config = provider_digest("provider-config:output");
        let endpoint = provider_digest("endpoint:output");
        let logical = provider_digest("logical:output");
        let wire = provider_digest("wire:output");
        let decision = extension
            .begin(ModelProviderInvocationInput {
                schema_version: codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION,
                session_store,
                thread_store,
                turn_store,
                attempt_id: "provider-attempt:output",
                request_binding_id: "provider-request:output",
                thread_id: thread_store.level_id(),
                turn_id: turn_store.level_id(),
                request_kind: ModelProviderRequestKind::Turn,
                provider_id: "test-provider",
                provider_config_sha256: &config,
                model: "gpt-test",
                transport: ModelProviderTransport::Http,
                endpoint_sha256: &endpoint,
                logical_request_sha256: &logical,
                wire_semantic_sha256: &wire,
                ephemeral_input_sha256: None,
                ephemeral_input_witness_sha256: None,
                previous_response_id_sha256: None,
                generate: true,
            })
            .await?;
        let ModelProviderPolicyDecision::Allow { lease } = decision else {
            panic!("provider attempt must be admitted");
        };
        Ok(lease)
    }
}

#[tokio::test]
async fn provider_output_revocation_before_first_event_fails_closed() {
    let fixture = OutputFixture::new();
    let mut lease = fixture.begin().await;
    fixture.withdraw(OutputWithdrawal::Refused);
    let error = lease
        .authorize_output(output_batch(/*sequence*/ 1))
        .await
        .expect_err("revocation before the first event must stop release");
    assert_eq!(error.reason_code(), "prompt_final_use_revoked");
    lease
        .finish(ModelProviderTerminal::Indeterminate {
            reason_code: "provider_output_authorization_failed".to_owned(),
            partial_response_sha256: None,
        })
        .await
        .unwrap_or_else(|error| panic!("terminal: {}", error.detail()));
    let records = fixture
        .records
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert_eq!(records.len(), 1);
    assert_eq!(
        (records[0].outcome, records[0].delivery_observation.clone()),
        (PromptRuntimeTerminalOutcomeV1::Indeterminate, None)
    );
}

#[tokio::test]
async fn provider_output_revocation_after_first_event_fails_closed() {
    let fixture = OutputFixture::new();
    let mut lease = fixture.begin().await;
    assert_eq!(
        lease
            .authorize_output(output_batch(/*sequence*/ 1))
            .await
            .unwrap_or_else(|error| panic!("first output: {}", error.detail())),
        ModelProviderOutputDecision::Allow
    );
    fixture.withdraw(OutputWithdrawal::Refused);
    let error = lease
        .authorize_output(output_batch(/*sequence*/ 2))
        .await
        .expect_err("mid-stream revocation must stop the next event");
    assert_eq!(error.reason_code(), "prompt_final_use_revoked");
    lease
        .finish(ModelProviderTerminal::Indeterminate {
            reason_code: "provider_output_authorization_failed".to_owned(),
            partial_response_sha256: Some(provider_digest("partial-response")),
        })
        .await
        .unwrap_or_else(|error| panic!("terminal: {}", error.detail()));
}

#[tokio::test]
async fn provider_output_sequence_replay_fails_closed() {
    let fixture = OutputFixture::new();
    let mut lease = fixture.begin().await;
    assert_eq!(
        lease
            .authorize_output(output_batch(/*sequence*/ 1))
            .await
            .unwrap_or_else(|error| panic!("first output: {}", error.detail())),
        ModelProviderOutputDecision::Allow
    );
    let error = lease
        .authorize_output(output_batch(/*sequence*/ 1))
        .await
        .expect_err("a replayed sequence must stop release");
    assert_eq!(
        error.reason_code(),
        "prompt_runtime_output_sequence_invalid"
    );
    lease
        .finish(ModelProviderTerminal::Indeterminate {
            reason_code: "provider_output_sequence_invalid".to_owned(),
            partial_response_sha256: None,
        })
        .await
        .unwrap_or_else(|error| panic!("terminal: {}", error.detail()));
}

#[tokio::test]
async fn provider_output_withdrawal_remains_closed_for_same_turn_retry() {
    for (withdrawal, expected_reason) in [
        (OutputWithdrawal::Refused, "prompt_final_use_revoked"),
        (
            OutputWithdrawal::Removed,
            "prompt_runtime_cached_attachment_removed",
        ),
        (
            OutputWithdrawal::Replaced,
            "prompt_runtime_cached_binding_changed",
        ),
    ] {
        let fixture = OutputFixture::new();
        let mut lease = fixture.begin().await;
        fixture.withdraw(withdrawal);
        let error = lease
            .authorize_output(output_batch(/*sequence*/ 1))
            .await
            .expect_err("withdrawal must stop this attempt");
        assert_eq!(error.reason_code(), expected_reason);
        fixture.restore();
        let error = lease
            .authorize_output(output_batch(/*sequence*/ 1))
            .await
            .expect_err("restoring the owner must not reopen this attempt");
        assert_eq!(error.reason_code(), expected_reason);
        lease
            .finish(ModelProviderTerminal::Indeterminate {
                reason_code: "provider_output_authorization_failed".to_owned(),
                partial_response_sha256: None,
            })
            .await
            .unwrap_or_else(|error| panic!("terminal: {}", error.detail()));
        let error = match fixture.try_begin().await {
            Err(error) => error,
            Ok(_) => panic!("restoring the owner must not admit another attempt in the same turn"),
        };
        assert_eq!(error.reason_code(), expected_reason);
    }
}
