use super::*;
use crate::client::ModelClient;
use crate::config::RolloutBudgetConfig;
use crate::session::tests::make_session_and_context;
use crate::state::TaskKind;
use crate::tasks::SessionTask;
use crate::tasks::SessionTaskResult;
use codex_login::auth::AgentIdentityAuthPolicy;
use codex_model_provider_info::ModelProviderInfo;
use codex_protocol::protocol::Event;
use codex_protocol::protocol::TokenUsage;
use codex_protocol::protocol::TurnAbortReason;
use core_test_support::responses::ev_completed_with_tokens;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_sequence;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::skip_if_no_network;
use pretty_assertions::assert_eq;
use std::future::Future;
use std::sync::Mutex;
use std::task::Context;
use std::time::Duration;
use tokio::time::timeout;

fn budget_config() -> RolloutBudgetConfig {
    RolloutBudgetConfig {
        limit_tokens: 100,
        reminder_at_remaining_tokens: vec![75, 50, 25],
        sampling_token_weight: 1.0,
        prefill_token_weight: 1.0,
    }
}

fn remaining_tokens(session: &Session) -> i64 {
    session
        .services
        .agent_control
        .rollout_budget()
        .pending_reminder(session.thread_id(), "completed-accounting")
        .expect("configured budget")
        .remaining_tokens
}

struct SamplingTask {
    step_context: Arc<StepContext>,
    client: Mutex<Option<ModelClientSession>>,
    metadata: CodexResponsesMetadata,
    body_dropped: CancellationToken,
}

impl SessionTask for SamplingTask {
    fn kind(&self) -> TaskKind {
        TaskKind::Regular
    }

    fn span_name(&self) -> &'static str {
        "session_task.completed_accounting_test"
    }

    async fn run(
        self: Arc<Self>,
        session: Arc<Session>,
        context: Arc<TurnContext>,
        _input: Vec<TurnInput>,
        cancellation_token: CancellationToken,
    ) -> SessionTaskResult {
        let _body = self.body_dropped.clone().drop_guard();
        let mut client = self.client.lock().unwrap().take().expect("one task run");
        let tracker = Arc::new(tokio::sync::Mutex::new(TurnDiffTracker::new()));
        let runtime = ToolCallRuntime::new(
            Arc::clone(&session),
            Arc::clone(&self.step_context),
            Arc::clone(&tracker),
        );
        let result = try_run_sampling_request(
            runtime,
            session,
            Arc::clone(&self.step_context),
            Arc::clone(&context.extension_data),
            &mut client,
            &self.metadata,
            tracker,
            Arc::new(TurnRecoveryAuthority::default()),
            /*recovery_checkpoint*/ None,
            &Prompt::default(),
            cancellation_token,
        )
        .await?;
        Ok(result.last_agent_message)
    }
}

#[tokio::test]
async fn completed_usage_survives_abort_while_raw_event_delivery_is_blocked() -> anyhow::Result<()> {
    skip_if_no_network!(Ok(()));
    let server = start_mock_server().await;
    let responses = mount_sse_sequence(
        &server,
        vec![sse(vec![
            ev_response_created("accounted-before-abort"),
            ev_completed_with_tokens("accounted-before-abort", /*total_tokens*/ 30),
        ])],
    )
    .await;
    let (mut session, context) = make_session_and_context().await;
    assert!(!session.enabled(Feature::HeptaTurnRecovery));
    session.services.agent_control.rollout_budget().configure(budget_config());
    let (sender, receiver) = async_channel::bounded(/*cap*/ 1);
    session.tx_event = sender;
    let session = Arc::new(session);
    let context = Arc::new(context);
    let setup_cancel = CancellationToken::new();
    // Drain setup events before placing the deliberate output barrier.
    let step_context = timeout(Duration::from_secs(/*secs*/ 10), async {
        let capture = session.capture_step_context(Arc::clone(&context), &setup_cancel);
        tokio::pin!(capture);
        loop {
            tokio::select! {
                result = &mut capture => break result,
                event = receiver.recv() => { event.expect("session sender stays open"); }
            }
        }
    })
    .await??;
    let mut provider = ModelProviderInfo::create_openai_provider(Some(format!("{}/v1", server.uri())));
    provider.supports_websockets = false;
    let client = ModelClient::new(
        Some(Arc::clone(&session.services.auth_manager)),
        AgentIdentityAuthPolicy::JwtOnly,
        session.thread_id(),
        provider,
        context.session_source.clone(),
        "completed-accounting-test".to_string(),
        /*model_verbosity*/ None,
        /*content_item_kinds_enabled*/ false,
        /*enable_request_compression*/ false,
        /*include_timing_metrics*/ false,
        /*beta_features_header*/ None,
        /*concurrent_reasoning_summaries_enabled*/ false,
        /*attestation_provider*/ None,
        context.config.http_client_factory(),
    )
    .new_session();
    let (window_id, context_window_id) = session.current_window().await;
    let mut metadata = context.turn_metadata_state.to_responses_metadata(
        session.installation_id.clone(),
        window_id,
        CodexResponsesRequestKind::Turn,
    );
    metadata.context_window_id = Some(context_window_id);
    while receiver.try_recv().is_ok() {}
    session.tx_event.try_send(Event {
        id: "output-barrier".to_string(),
        msg: EventMsg::Warning(WarningEvent { message: "held by test".to_string() }),
    })?;
    let body_dropped = CancellationToken::new();
    session
        .spawn_task(
            Arc::clone(&context),
            Vec::new(),
            SamplingTask {
                step_context,
                client: Mutex::new(Some(client)),
                metadata,
                body_dropped: body_dropped.clone(),
            },
        )
        .await?;
    timeout(Duration::from_secs(/*secs*/ 10), async {
        while remaining_tokens(&session) != 70 {
            assert!(!body_dropped.is_cancelled(), "sampling exited before charging");
            tokio::task::yield_now().await;
        }
    })
    .await?;
    assert_eq!(receiver.len(), 1);
    assert!(!body_dropped.is_cancelled());
    let abort_session = Arc::clone(&session);
    let abort = tokio::spawn(async move {
        abort_session.abort_all_tasks(TurnAbortReason::Interrupted).await;
    });
    timeout(Duration::from_secs(/*secs*/ 10), body_dropped.cancelled()).await?;
    assert_eq!(remaining_tokens(&session), 70);
    assert_eq!(receiver.recv().await?.id, "output-barrier");
    timeout(Duration::from_secs(/*secs*/ 10), async {
        loop {
            let event = receiver.recv().await.expect("session sender stays open");
            if let EventMsg::TurnAborted(event) = event.msg {
                assert_eq!(event.turn_id, Some(context.sub_id.clone()));
                assert_eq!(event.reason, TurnAbortReason::Interrupted);
                break;
            }
        }
    })
    .await?;
    timeout(Duration::from_secs(/*secs*/ 10), abort).await??;
    assert_eq!(responses.requests().len(), 1);
    assert_eq!(remaining_tokens(&session), 70);
    Ok(())
}

#[tokio::test]
async fn usage_accounting_survives_drop_while_session_state_is_locked() {
    let (session, context) = make_session_and_context().await;
    session.services.agent_control.rollout_budget().configure(budget_config());
    let usage = TokenUsage {
        input_tokens: 30,
        cached_input_tokens: 0,
        cache_write_input_tokens: 0,
        output_tokens: 0,
        reasoning_output_tokens: 0,
        total_tokens: 30,
        codex_rollout_budget_units: None,
    };
    let state = session.state.lock().await;
    let mut record = Box::pin(session.record_token_usage_info(&context, Some(&usage)));
    let mut poll_context = Context::from_waker(futures::task::noop_waker_ref());
    assert!(Future::poll(record.as_mut(), &mut poll_context).is_pending());
    assert_eq!(remaining_tokens(&session), 70);
    drop(record);
    drop(state);
    assert_eq!(remaining_tokens(&session), 70);
}
