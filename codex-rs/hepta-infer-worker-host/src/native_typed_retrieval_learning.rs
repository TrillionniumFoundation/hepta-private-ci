//! Explicit capture of an already completed typed retrieval turn.
//! This path never reserves, serves context, invokes a model, or retries an append.
use super::super::NativeIntelligenceRunBinding;
use super::super::observer_wire::VersionedNativeObserverPayload;
use super::AppServerModelDriver;
use super::NativeDurableCaptureV1;
use super::NativeDurableTerminalLearningV1;
use super::Result;
use super::capture_prepared;
use super::journal_unavailable;
use super::no_attempt;
use super::pending;
use super::retrieval::PreparedCapture;
use super::stored;
use codex_hepta_agentd::NativeTypedRetrievalCaptureBindingV3;
use codex_hepta_agentd::NativeTypedRetrievalInputV3;
use codex_hepta_agentd::NativeTypedRetrievalUseV3;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::cognitive_learning as wire;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::NativeRetrievalExchangeKindV1;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_types::Digest32;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

impl AppServerModelDriver {
    /// Opt-in post-terminal capture through the original native and learning
    /// owners. Existing typed attempts reconcile their original response; a
    /// missing response may be queried and recorded in the local capture journal.
    /// Reconciliation never resubmits or appends another Outcome.
    pub async fn capture_native_typed_retrieval_terminal_v3(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        learning: &NativeDurableTerminalLearningV1,
        cancellation: &CancellationToken,
    ) -> NativeDurableCaptureV1 {
        match control.native_capture_record(request_id) {
            Ok(Some(record)) => {
                if !matches!(
                    VersionedNativeObserverPayload::decode(&record.request.request_json),
                    Ok(VersionedNativeObserverPayload::TypedRetrieval(_))
                ) {
                    return if record.response.is_some() {
                        stored(record, "existing attempt is not typed retrieval V3")
                    } else {
                        pending(record, "existing attempt is not typed retrieval V3")
                    };
                }
                return learning
                    .reconcile_capture(control, request_id, cancellation)
                    .await;
            }
            Ok(None) => {}
            Err(error) => return journal_unavailable(/*attempt_id*/ None, error.to_string()),
        }
        let deadline = Instant::now() + learning.recovery.timeout;
        let prepare = async {
            let (input, run) = typed_input(control, request_id)?;
            let output = control
                .native_record(request_id)
                .and_then(|row| row.observation.clone())
                .ok_or("missing original typed terminal")?;
            let observation = self.capture_observation(control, request_id, &run, &output)?;
            input.validate(&observation)?;
            let reply = learning
                .recovery
                .runtime
                .call(Request::PrepareNativeTypedRetrievalTerminal {
                    policy_id: learning.policy_id.clone(),
                    observation: Box::new(observation),
                    decision: Box::new(learning.decision.clone()),
                    input: Box::new(input),
                })
                .await?;
            let Reply::NativeTypedRetrievalTerminalPrepared(prepared) = reply else {
                return Err("unexpected typed capture preparation reply".into());
            };
            Ok::<_, Box<dyn std::error::Error + Send + Sync>>((
                PreparedCapture::TypedRetrieval(prepared),
                output,
            ))
        };
        let result = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return no_attempt("typed capture cancelled before preparation"),
            result = timeout_at(deadline, prepare) => match result {
                Ok(result) => result,
                Err(_) => return no_attempt("typed capture preparation timed out"),
            },
        };
        match result {
            Err(error) => no_attempt(error.to_string()),
            Ok((prepared, output)) => {
                capture_prepared(
                    control,
                    request_id,
                    &output,
                    learning,
                    prepared,
                    deadline,
                    cancellation,
                )
                .await
            }
        }
    }
}

pub(super) fn require_current_typed_binding(
    control: &DurableInferenceControl,
    request_id: &str,
    binding: &NativeTypedRetrievalCaptureBindingV3,
) -> Result<()> {
    let (input, run) = typed_input(control, request_id)?;
    let observed = &binding.terminal.observation;
    if input != binding.input
        || run.run_id != observed.run_id.as_str()
        || run.expected_revision != observed.handoff_revision
        || run.context_digest != observed.context_digest.to_string()
        || run.envelope_digest != observed.envelope_digest.to_string()
    {
        return Err("typed capture original native owner view changed".into());
    }
    Ok(())
}

fn typed_input(
    control: &DurableInferenceControl,
    request_id: &str,
) -> Result<(NativeTypedRetrievalInputV3, NativeIntelligenceRunBinding)> {
    let intent = control
        .native_retrieval_intent_v1(request_id)?
        .ok_or("original typed intent missing")?;
    let prepared = control
        .native_retrieval_prepared_dispatch_v1(request_id)?
        .ok_or("original typed preparation missing")?;
    let exchange = control
        .native_retrieval_exchange_v1(request_id, prepared.sequence())?
        .ok_or("original typed exchange missing")?;
    let native = control
        .native_record(request_id)
        .ok_or("original native record missing")?;
    let dispatch = native
        .dispatch
        .as_ref()
        .ok_or("original native dispatch missing")?;
    let reply = exchange.reply_bytes().ok_or("original typed ACK missing")?;
    let context_digest = Digest32::of_bytes(&prepared.input().context);
    let physical = control.current_native_retrieval_terminal(
        request_id,
        native_capture_record_digest_v1(native)?,
        context_digest,
    )?;
    if prepared.current() != native
        || native.request != *intent.request()
        || native.cancel_requested
        || native
            .observation
            .as_ref()
            .is_none_or(|output| !output.succeeded())
        || dispatch != &prepared.input().dispatch
        || prepared.intent_digest() != intent.intent_digest()
        || exchange.kind() != NativeRetrievalExchangeKindV1::Initial
        || exchange.request_digest() != prepared.request_digest()
        || exchange.reply_digest() != Some(prepared.reply_digest())
        || Digest32::of_bytes(exchange.request_bytes()).to_string() != prepared.request_digest()
        || Digest32::of_bytes(reply).to_string() != prepared.reply_digest()
        || dispatch.codex_payload_digest.as_deref()
            != Some(
                Digest32::of_bytes(&prepared.input().turn_payload)
                    .to_string()
                    .as_str(),
            )
    {
        return Err("typed capture requires the original completed uncancelled exchange".into());
    }
    let original: wire::CognitiveContextWithLearningV2 = serde_json::from_slice(reply)?;
    let context = original
        .context
        .as_ref()
        .ok_or("original typed Context missing")?;
    let key = &original.learning.key;
    if original.failure.is_some()
        || context.items.is_empty()
        || serde_json::to_vec(context)? != prepared.input().context
        || key.owner_agent_id.as_str() != native.request.principal_id
        || key.original_body_generation != native.request.worker_generation
        || key.operation_id != intent.operation_id()
        || key.request_digest != intent.retrieval_request_digest()
        || key.ledger_binding_digest != intent.input().ledger_binding_digest
    {
        return Err("typed capture original reply/key/context differs".into());
    }
    let input = NativeTypedRetrievalInputV3 {
        retrieval: original.learning,
        native_use: NativeTypedRetrievalUseV3 {
            native_request_id: request_id.to_owned(),
            physical_record_digest: physical.physical_record_digest().to_string(),
            intent_digest: prepared.intent_digest().to_owned(),
            preparation_digest: prepared.preparation_digest().to_owned(),
            exchange_request_digest: prepared.request_digest().to_owned(),
            exchange_reply_digest: prepared.reply_digest().to_owned(),
            native_request_digest: Digest32::of_bytes(&serde_json::to_vec(&native.request)?)
                .to_string(),
            native_dispatch_digest: Digest32::of_bytes(&serde_json::to_vec(dispatch)?).to_string(),
            owner_context_digest: context_digest.to_string(),
            additional_context_digest: Digest32::of_bytes(&prepared.input().additional_context)
                .to_string(),
            turn_payload_digest: Digest32::of_bytes(&prepared.input().turn_payload).to_string(),
            dispatch_revision: prepared.dispatch_revision(),
            started_revision: physical.started_revision(),
            terminal_revision: native.revision,
        },
    };
    let original = intent.input();
    Ok((
        input,
        NativeIntelligenceRunBinding {
            run_id: original.run_id.clone(),
            expected_revision: original.run_revision,
            context_digest: original.run_context_digest.clone(),
            envelope_digest: original.run_envelope_digest.clone(),
        },
    ))
}
