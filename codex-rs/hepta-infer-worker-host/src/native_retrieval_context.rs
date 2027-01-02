//! Explicit retrieval-only profile over the original native journal and Agentd.
//! It never starts an App Server thread or turn. History cannot recreate a lease.
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdRequest;
use codex_hepta_agentd::CognitiveContextLearningTransportErrorV2;
use codex_hepta_agentd::PreparedCognitiveContextLearningRequestV2;
use codex_hepta_agentd::PreparedCognitiveRetrievalCommitStatusV2;
use codex_hepta_agentd::cognitive_learning as wire;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::NativeRetrievalAdmissionV1;
use codex_hepta_infer_core::durable_control::NativeRetrievalInputV1;
use codex_hepta_infer_core::durable_control::NativeRetrievalIntentV1;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio::time::Instant;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeAdmission;
use super::NativeIntelligenceRunBinding;
use super::control::bind_thread_history;
use super::control::native_source_payload_digest;

#[path = "native_retrieval_context_types.rs"]
mod types;
use types::FreshWindow;
pub use types::NativeRetrievalExchangeErrorV1;
pub use types::NativeRetrievalFailureV1;
pub use types::NativeRetrievalObservationV1;
pub use types::NativeRetrievalReplyV1;
use types::Progress;

enum Prepared<'a> {
    Initial(PreparedCognitiveContextLearningRequestV2<'a>),
    History(PreparedCognitiveRetrievalCommitStatusV2<'a>),
}

impl Prepared<'_> {
    fn request(&self) -> &AgentdRequest {
        match self {
            Self::Initial(value) => value.request(),
            Self::History(value) => value.request(),
        }
    }

    async fn send(
        self,
    ) -> Result<NativeRetrievalReplyV1, CognitiveContextLearningTransportErrorV2> {
        match self {
            Self::Initial(value) => value.send().await.map(NativeRetrievalReplyV1::Initial),
            Self::History(value) => value.send().await.map(NativeRetrievalReplyV1::History),
        }
    }
}

impl AppServerModelDriver {
    /// Opt in to durable retrieval admission. Only this owner's fresh admission
    /// can send one initial read. Repeating the exact call performs status only.
    /// The supplied run fields are retained claims, not authenticated RunStart.
    pub async fn read_native_retrieval_v1(
        &self,
        control: &mut DurableInferenceControl,
        admission: NativeAdmission,
        prompt: &str,
        input: NativeRetrievalInputV1,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<NativeRetrievalObservationV1, NativeRetrievalExchangeErrorV1> {
        let progress = Progress::default();
        window(deadline, cancellation).map_err(|cause| progress.fail(cause))?;
        if prompt.is_empty() || prompt.len() > super::MAX_PROMPT_BYTES {
            return Err(progress.fail(NativeRetrievalFailureV1::Input(
                "prompt must contain 1..32768 bytes".into(),
            )));
        }
        // Bound raw caller data before cloning or serializing the native payload.
        // The original journal subsequently validates the full identity syntax.
        if input.query.is_empty()
            || input.query.len() > 2048
            || !(1..=4).contains(&input.limit)
            || input.run_id.is_empty()
            || input.run_id.len() > 128
            || input.run_revision == 0
            || input.ledger_binding_digest.len() != 64
            || input.run_context_digest.len() != 64
            || input.run_envelope_digest.len() != 64
        {
            return Err(progress.fail(NativeRetrievalFailureV1::Input(
                "bounded original retrieval input required".into(),
            )));
        }
        let binding = NativeIntelligenceRunBinding {
            run_id: input.run_id.clone(),
            expected_revision: input.run_revision,
            context_digest: input.run_context_digest.clone(),
            envelope_digest: input.run_envelope_digest.clone(),
        };
        let request = NativeRequest {
            request_id: admission.request_id,
            principal_id: self.config.agent_id.to_string(),
            worker_generation: self.config.generation,
            model: self.config.model.clone(),
            payload_digest: native_source_payload_digest(
                prompt,
                &Some(input.query.clone()),
                &self.config.agentd_socket,
                self.config.timeout.as_millis(),
                Some(&binding),
            )
            .and_then(|digest| bind_thread_history(digest, self.persistent_thread_history))
            .map_err(|error| progress.fail(NativeRetrievalFailureV1::Input(error.to_string())))?,
        };
        let admitted = control
            .reserve_native_retrieval_v1(&request, &input, admission.maximum_in_flight)
            .map_err(|error| progress.fail(NativeRetrievalFailureV1::Control(error)))?;
        self.exchange_native_retrieval(control, admitted, deadline, cancellation)
            .await
    }

    /// Read the original intent from the same owner. Even NotObserved never
    /// authorizes a new retrieval, and retained old reply bytes are not reused.
    pub async fn recover_native_retrieval_v1(
        &self,
        control: &mut DurableInferenceControl,
        native_request_id: &str,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<NativeRetrievalObservationV1, NativeRetrievalExchangeErrorV1> {
        let progress = Progress::default();
        let intent = control
            .native_retrieval_intent_v1(native_request_id)
            .map_err(|error| progress.fail(NativeRetrievalFailureV1::Control(error)))?
            .ok_or_else(|| {
                progress.fail(NativeRetrievalFailureV1::Input(
                    "original native retrieval intent unavailable".into(),
                ))
            })?
            .clone();
        self.exchange_native_retrieval(
            control,
            NativeRetrievalAdmissionV1::Existing(intent),
            deadline,
            cancellation,
        )
        .await
    }

    async fn exchange_native_retrieval(
        &self,
        control: &mut DurableInferenceControl,
        admission: NativeRetrievalAdmissionV1,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<NativeRetrievalObservationV1, NativeRetrievalExchangeErrorV1> {
        let fresh_window =
            matches!(&admission, NativeRetrievalAdmissionV1::Fresh(_)).then(|| FreshWindow {
                deadline,
                cancellation: cancellation.clone(),
            });
        let intent = match &admission {
            NativeRetrievalAdmissionV1::Fresh(first) => first.intent().clone(),
            NativeRetrievalAdmissionV1::Existing(intent) => intent.clone(),
        };
        let mut progress = Progress {
            intent: Some(intent.clone()),
            ..Progress::default()
        };
        window(deadline, cancellation).map_err(|cause| progress.fail(cause))?;
        if intent.request().principal_id != self.config.agent_id.to_string() {
            return Err(progress.fail(NativeRetrievalFailureV1::Input(
                "original native principal does not match this host".into(),
            )));
        }
        let client = AgentdClient::new(
            self.config.agentd_socket.clone(),
            self.config.agent_id.clone(),
            self.config.generation,
        )
        .map_err(|error| progress.fail(NativeRetrievalFailureV1::Agentd(error)))?;
        let query = recovery_query(&intent).map_err(|cause| progress.fail(cause))?;
        let prepared = match &admission {
            NativeRetrievalAdmissionV1::Fresh(_) => {
                let operation = StableId::new(intent.operation_id()).map_err(|error| {
                    progress.fail(NativeRetrievalFailureV1::Input(error.to_string()))
                })?;
                Prepared::Initial(
                    client
                        .prepare_cognitive_context_with_learning_v2(
                            operation,
                            intent.input().query.clone(),
                            intent.input().limit,
                            query.ledger_binding_digest,
                        )
                        .map_err(|error| progress.fail(NativeRetrievalFailureV1::Agentd(error)))?,
                )
            }
            NativeRetrievalAdmissionV1::Existing(_) => Prepared::History(
                client
                    .prepare_cognitive_retrieval_commit_status_v2(query)
                    .map_err(|error| progress.fail(NativeRetrievalFailureV1::Agentd(error)))?,
            ),
        };
        let request = prepared.request().clone();
        progress.request = Some(request.clone());
        let request_bytes = serde_json::to_vec(prepared.request())
            .map_err(|error| progress.fail(NativeRetrievalFailureV1::Encoding(error)))?;
        window(deadline, cancellation).map_err(|cause| progress.fail(cause))?;
        let ticket = match admission {
            NativeRetrievalAdmissionV1::Fresh(first) => {
                control.begin_native_retrieval_exchange_v1(first, request_bytes)
            }
            NativeRetrievalAdmissionV1::Existing(_) => control
                .begin_native_retrieval_history_v1(&intent.request().request_id, request_bytes),
        }
        .map_err(|error| progress.fail(NativeRetrievalFailureV1::Control(error)))?;
        let sequence = ticket.sequence();
        progress.sequence = Some(sequence);
        window(deadline, cancellation).map_err(|cause| progress.fail(cause))?;
        let reply = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(progress.fail(NativeRetrievalFailureV1::Cancelled)),
            result = tokio::time::timeout_at(deadline, prepared.send()) => match result {
                Ok(Ok(reply)) => reply,
                Ok(Err(error)) => return Err(progress.fail(NativeRetrievalFailureV1::Transport(error))),
                Err(_) => return Err(progress.fail(NativeRetrievalFailureV1::TimedOut)),
            },
        };
        // From this point every failure retains the already received typed data.
        progress.reply = Some(reply.clone());
        let reply_bytes = reply
            .encode_custody()
            .map_err(|error| progress.fail(NativeRetrievalFailureV1::Encoding(error)))?;
        let custody = control
            .record_native_retrieval_reply_with_receipt_v1(ticket, reply_bytes)
            .map_err(|error| progress.fail(NativeRetrievalFailureV1::Control(error)))?;
        let context_digest = context_digest(&reply).map_err(|cause| progress.fail(cause))?;
        window(deadline, cancellation).map_err(|cause| progress.fail(cause))?;
        Ok(NativeRetrievalObservationV1 {
            intent,
            request,
            sequence,
            reply,
            context_digest,
            custody,
            fresh_window,
        })
    }
}

fn recovery_query(
    intent: &NativeRetrievalIntentV1,
) -> Result<wire::CognitiveRetrievalCommitQueryV2, NativeRetrievalFailureV1> {
    let parse = |value: &str| {
        Sha256Digest::parse(value.to_string()).map_err(NativeRetrievalFailureV1::Input)
    };
    Ok(wire::CognitiveRetrievalCommitQueryV2 {
        ledger_binding_digest: parse(&intent.input().ledger_binding_digest)?,
        original_body_generation: intent.request().worker_generation,
        operation_id: intent.operation_id().to_string(),
        request_digest: parse(intent.retrieval_request_digest())?,
    })
}

fn window(
    deadline: Instant,
    cancellation: &CancellationToken,
) -> Result<(), NativeRetrievalFailureV1> {
    if cancellation.is_cancelled() {
        return Err(NativeRetrievalFailureV1::Cancelled);
    }
    if Instant::now() >= deadline {
        return Err(NativeRetrievalFailureV1::TimedOut);
    }
    Ok(())
}

fn context_digest(
    reply: &NativeRetrievalReplyV1,
) -> Result<Option<Digest32>, NativeRetrievalFailureV1> {
    let NativeRetrievalReplyV1::Initial(value) = reply else {
        return Ok(None);
    };
    let Some(context) = &value.context else {
        return Ok(None);
    };
    let assignment = match &value.learning.evidence {
        wire::RetrievalCommitEvidenceV2::Committed {
            assignment: Some(assignment),
            witness_acknowledged: true,
            ..
        } => assignment,
        _ => {
            return Err(NativeRetrievalFailureV1::Protocol(
                "Context lacks a witnessed original assignment",
            ));
        }
    };
    let bytes = serde_json::to_vec(context).map_err(NativeRetrievalFailureV1::Encoding)?;
    let digest = Digest32::of_bytes(&bytes);
    let encoded_digest = digest.to_string();
    let matches = if context.items.is_empty() {
        !assignment.context_exposed && assignment.published_context_digest.is_none()
    } else {
        assignment.context_exposed
            && assignment.published_context_digest.as_deref() == Some(encoded_digest.as_str())
    };
    if value.failure.is_some() || !matches {
        return Err(NativeRetrievalFailureV1::Protocol(
            "Context does not match the original assignment",
        ));
    }
    Ok(Some(digest))
}

impl NativeRetrievalObservationV1 {
    // Borrow original private custody and window only inside this physical host.
    // These references are preconditions, never a newly minted send capability.
    pub(super) fn continuation_custody_v1(
        &self,
    ) -> Result<
        (
            &codex_hepta_infer_core::durable_control::NativeRetrievalReplyReceiptV1,
            Instant,
            &CancellationToken,
        ),
        NativeRetrievalFailureV1,
    > {
        let original = self
            .fresh_window
            .as_ref()
            .ok_or(NativeRetrievalFailureV1::Protocol(
                "history has no original delivery window",
            ))?;
        window(original.deadline, &original.cancellation)?;
        Ok((&self.custody, original.deadline, &original.cancellation))
    }
}

#[cfg(all(test, unix))]
#[path = "native_retrieval_history_binding_tests.rs"]
mod history_binding_tests;
