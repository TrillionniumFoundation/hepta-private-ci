use std::fmt;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderTransport;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ProviderBoundDeliveryPreparationRecordV2;
use codex_hepta_context_compiler::ProviderBoundDeliveryPreparationV2;
use codex_hepta_context_compiler::ProviderBoundDeliveryReceiptV2;
use codex_hepta_context_compiler::ProviderBoundTerminalV2;
use codex_hepta_context_compiler::ProviderFinalRequestProofV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotSuccessorV2;
use codex_hepta_context_compiler::prepare_provider_bound_delivery_v2;
use codex_hepta_context_compiler::verify_typed_admission_snapshot_successor_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdMemoryContextRevalidationV1;
use crate::ObjectiveMemoryCandidatesV1;

use super::AgentdMemoryPhysicalAdaptersV1;
use super::AttemptIdentity;
use super::MemoryCompilation;
use super::MemoryPayload;
use super::attempt_id;
use super::invalid;
use super::model_error;
use super::policy_error;
use super::source_now;

pub(super) struct MemoryAttempt<A: AgentdMemoryPhysicalAdaptersV1> {
    pub(super) identity: AttemptIdentity,
    compilation: MemoryCompilation,
    payload: MemoryPayload,
    adapters: Arc<A>,
    state: Mutex<AttemptState>,
}

struct AttemptState {
    phase: Phase,
    reads: Vec<AgentdMemoryContextRevalidationV1>,
}

enum Phase {
    Proposed,
    Busy,
    Bound(EphemeralModelInputFinalUseBinding),
    Encoded(Encoded),
    Terminal {
        encoded: Encoded,
        receipt: ProviderBoundDeliveryReceiptV2,
    },
}

struct Encoded {
    binding: EphemeralModelInputFinalUseBinding,
    preparation: ProviderBoundDeliveryPreparationV2,
}

impl<A: AgentdMemoryPhysicalAdaptersV1> fmt::Debug for MemoryAttempt<A> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("MemoryPhysicalAttempt")
            .finish_non_exhaustive()
    }
}

impl<A: AgentdMemoryPhysicalAdaptersV1> MemoryAttempt<A> {
    pub(super) fn new(
        identity: AttemptIdentity,
        compilation: MemoryCompilation,
        payload: MemoryPayload,
        adapters: Arc<A>,
        contribution_read: AgentdMemoryContextRevalidationV1,
    ) -> Self {
        Self {
            identity,
            compilation,
            payload,
            adapters,
            state: Mutex::new(AttemptState {
                phase: Phase::Proposed,
                reads: vec![contribution_read],
            }),
        }
    }

    #[cfg(test)]
    pub(super) fn compare_source_budget_for_test(
        mut self,
        input: &codex_extension_api::EphemeralModelInputContext<'_>,
        other_cap: u64,
    ) -> Result<
        (
            u64,
            codex_extension_api::ModelProviderSha256Digest,
            codex_extension_api::ModelProviderSha256Digest,
        ),
        AgentdError,
    > {
        let original_cap = self.compilation.maximum_final_request_tokens;
        let original = super::source_binding(
            &self.compilation,
            &self.payload,
            input,
            &self.identity.configuration,
        )?;
        self.compilation.maximum_final_request_tokens = other_cap;
        let changed = super::source_binding(
            &self.compilation,
            &self.payload,
            input,
            &self.identity.configuration,
        )?;
        Ok((original_cap, original, changed))
    }

    pub(super) fn terminal_observation(
        &self,
    ) -> Result<Option<ProviderBoundDeliveryReceiptV2>, AgentdError> {
        let state = self
            .state
            .lock()
            .map_err(|_| invalid("attempt state poisoned"))?;
        Ok(match &state.phase {
            Phase::Terminal { receipt, .. } => Some(receipt.clone()),
            _ => None,
        })
    }

    pub(super) fn predictions(&self) -> &crate::AgentdMemoryRankPredictionsV1 {
        &self.compilation.predictions
    }

    pub(super) fn preparation(
        &self,
    ) -> Result<Option<ProviderBoundDeliveryPreparationRecordV2>, AgentdError> {
        let state = self
            .state
            .lock()
            .map_err(|_| invalid("attempt state poisoned"))?;
        Ok(match &state.phase {
            Phase::Encoded(encoded) | Phase::Terminal { encoded, .. } => {
                Some(encoded.preparation.to_record())
            }
            _ => None,
        })
    }

    pub(super) fn final_request_proof(
        &self,
    ) -> Result<Option<ProviderFinalRequestProofV2>, AgentdError> {
        let state = self
            .state
            .lock()
            .map_err(|_| invalid("attempt state poisoned"))?;
        Ok(match &state.phase {
            Phase::Encoded(encoded) | Phase::Terminal { encoded, .. } => {
                Some(encoded.preparation.final_request_proof().clone())
            }
            _ => None,
        })
    }

    pub(super) fn memory_observations(
        &self,
    ) -> Result<Vec<ObjectiveMemoryCandidatesV1>, AgentdError> {
        let state = self
            .state
            .lock()
            .map_err(|_| invalid("attempt state poisoned"))?;
        let mut observations = vec![
            self.compilation.context.memory_observation().clone(),
            self.compilation.predictions.current_observation().clone(),
        ];
        observations.extend(
            state
                .reads
                .iter()
                .map(|read| read.current_observation().clone()),
        );
        Ok(observations)
    }

    async fn bind(&self, binding: EphemeralModelInputFinalUseBinding) -> Result<(), AgentdError> {
        {
            let mut state = self
                .state
                .lock()
                .map_err(|_| invalid("attempt state poisoned"))?;
            if !matches!(state.phase, Phase::Proposed) {
                return Err(invalid("attempt guard already consumed"));
            }
            state.phase = Phase::Busy;
        }
        if binding.attempt_id != self.identity.attempt_id
            || binding.thread_id != self.identity.thread_id
            || binding.turn_id != self.identity.turn_id
            || binding.provider_id != self.identity.provider_id
            || binding.model != self.identity.model
            || binding.request_kind != ModelProviderRequestKind::Turn
            || !binding.generate
            || binding.transport != ModelProviderTransport::Http
            || binding.ephemeral_input_sha256.is_none()
            || binding.ephemeral_input_witness_sha256.is_none()
            || binding.previous_response_id_sha256.is_some()
        {
            return Err(invalid(
                "finalized host invocation differs from this exact Memory attempt",
            ));
        }
        StableId::new(&binding.attempt_id).map_err(invalid)?;
        StableId::new(&binding.request_binding_id).map_err(invalid)?;
        self.adapters.require_ready_for_physical_attempt(
            &self.identity.attempt_id,
            &self.identity.configuration,
        )?;
        self.identity
            .configuration
            .revalidate_for_request(
                &binding.provider_id,
                &binding.model,
                Some(binding.request_kind),
            )
            .map_err(policy_error)?;
        let read = self.compilation.context.revalidate_memory().await?;
        self.require_final_owners()?;
        self.compilation
            .context
            .observation
            .revalidate_current_cognitive_cut()
            .await?;
        let mut state = self
            .state
            .lock()
            .map_err(|_| invalid("attempt state poisoned"))?;
        state.reads.push(read);
        state.phase = Phase::Bound(binding);
        Ok(())
    }

    fn require_admissions_current(&self, now: u64) -> Result<(), AgentdError> {
        if self.compilation.selected_admissions.is_empty()
            || self
                .compilation
                .selected_admissions
                .iter()
                .any(|record| record.expires_unix_ms <= now || !self.adapters.verify_record(record))
        {
            return Err(invalid(
                "selected Memory admissions expired, withdrawn or changed",
            ));
        }
        Ok(())
    }

    /// Recheck the original model CURRENT after external verifier/tokenizer work.
    /// This uses the original selected policy owner and does not rank, learn,
    /// replace the model, renew an admission or retain a daemon writer.
    fn require_final_owners(&self) -> Result<(), AgentdError> {
        self.adapters.require_ready_for_physical_attempt(
            &self.identity.attempt_id,
            &self.identity.configuration,
        )?;
        let source = &self.compilation.context.observation.source;
        self.require_admissions_current(source_now(source)?)?;
        let state = source
            .owner
            .upgrade()
            .ok_or_else(|| invalid("original Agentd owner retired"))?;
        source.require_current(&state)?;
        let ranker = state
            .cognitive_ranker
            .get()
            .ok_or_else(|| invalid("original Memory ranking owner is unavailable"))?;
        let policy = ranker
            .current_policy_digest(&state.identity().agent_id, source.expected.generation())
            .map_err(invalid)?;
        if policy != self.compilation.predictions.model_pin().payload_digest {
            return Err(invalid(
                "original selected Memory model changed before physical use",
            ));
        }
        self.identity
            .configuration
            .revalidate()
            .map_err(policy_error)?;
        source.require_current(&state)?;
        let now = state.require_current_run_start(source.expected.record())?;
        if self
            .compilation
            .context
            .memory_observation()
            .input
            .deadline_unix_ms
            <= now
            || self
                .compilation
                .selected_admissions
                .iter()
                .any(|record| record.expires_unix_ms <= now)
        {
            return Err(invalid(
                "original source or selected admission expired during final owner checks",
            ));
        }
        Ok(())
    }

    fn successor(
        &self,
    ) -> Result<
        (
            ContextAdmissionSnapshotV2,
            VerifiedAdmissionSnapshotSuccessorV2,
        ),
        AgentdError,
    > {
        let raw = self
            .adapters
            .current_admission_successor(&self.compilation.snapshot)?;
        let verified = verify_typed_admission_snapshot_successor_v2(
            raw.clone(),
            &self.compilation.snapshot,
            self.adapters.as_ref(),
        )
        .map_err(invalid)?;
        let now = source_now(&self.compilation.context.observation.source)?;
        if raw.observed_unix_ms > now {
            return Err(invalid("admission successor is from the future"));
        }
        self.require_admissions_current(now)?;
        Ok((raw, verified))
    }

    async fn observe_body(&self, body: &[u8]) -> Result<(), AgentdError> {
        let binding = {
            let mut state = self
                .state
                .lock()
                .map_err(|_| invalid("attempt state poisoned"))?;
            match std::mem::replace(&mut state.phase, Phase::Busy) {
                Phase::Bound(binding) => binding,
                previous => {
                    state.phase = previous;
                    return Err(invalid("encoded body lacks its unused finalized guard"));
                }
            }
        };
        self.adapters.require_ready_for_physical_attempt(
            &self.identity.attempt_id,
            &self.identity.configuration,
        )?;
        let (raw_snapshot, successor) = self.successor()?;
        let segments = self.payload.segments(body, &binding)?;
        let now = source_now(&self.compilation.context.observation.source)?;
        let proof = ProviderFinalRequestProofV2::from_exact_request(
            attempt_id("proof", &binding.attempt_id)?,
            self.compilation.attachment.attachment_digest(),
            self.compilation
                .canonical
                .serialized_context()
                .receipt()
                .payload_digest(),
            self.compilation.canonical.coverage_digest(),
            binding
                .wire_semantic_sha256
                .as_str()
                .parse()
                .map_err(invalid)?,
            body,
            segments,
            &self.payload.selected_items(),
            self.adapters.as_ref(),
            now,
        )
        .map_err(invalid)?;
        if proof.tokenization().tokenizer_identity()
            != &self.compilation.provider_tokenizer_identity
            || proof.tokenization().token_count() > self.compilation.maximum_final_request_tokens
            || proof.tokenization().token_count()
                > self.compilation.context.profile.maximum_context_tokens
            || self.adapters.identity().map_err(invalid)?
                != self.compilation.provider_tokenizer_identity
        {
            return Err(invalid(
                "actual full request tokenizer identity or complete token budget differs",
            ));
        }
        let preparation = prepare_provider_bound_delivery_v2(
            &self.compilation.context.compiled,
            self.compilation.canonical.serialized_context(),
            &self.compilation.attachment,
            &self.compilation.context.profile,
            &successor,
            proof,
            attempt_id("preparation", &binding.attempt_id)?,
        )
        .map_err(invalid)?;
        // Re-enter the original source after exact tokenization. No worker may
        // turn historical content, a replacement model or an expired run current.
        let read = self.compilation.context.revalidate_memory().await?;
        let (latest_snapshot, _) = self.successor()?;
        if latest_snapshot != raw_snapshot {
            return Err(invalid(
                "admission frontier changed during final-byte preparation",
            ));
        }
        self.require_final_owners()?;
        self.compilation
            .context
            .observation
            .revalidate_current_cognitive_cut()
            .await?;
        let mut state = self
            .state
            .lock()
            .map_err(|_| invalid("attempt state poisoned"))?;
        state.reads.push(read);
        state.phase = Phase::Encoded(Encoded {
            binding,
            preparation,
        });
        Ok(())
    }

    fn finish(&self, terminal: EncodedRequestTerminal) -> Result<(), AgentdError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| invalid("attempt state poisoned"))?;
        let Phase::Encoded(encoded) = &state.phase else {
            return Err(invalid(
                "terminal lacks an unused actual encoded-request proof",
            ));
        };
        // This clock observes an already completed send. It cannot renew any
        // source deadline or authorize another attempt after the original expires.
        let observed_at = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_err(invalid)?
                .as_millis(),
        )
        .map_err(invalid)?;
        let terminal = match terminal {
            EncodedRequestTerminal::Completed { response_id } => {
                if response_id.is_empty() {
                    return Err(invalid("empty actual provider response ID"));
                }
                ProviderBoundTerminalV2::Completed {
                    terminal_evidence_digest: terminal_digest("completed", &response_id),
                }
            }
            EncodedRequestTerminal::Rejected { reason_code } => ProviderBoundTerminalV2::Rejected {
                reason_digest: Digest32::of_bytes(reason_code.as_bytes()),
                terminal_evidence_digest: terminal_digest("rejected", &reason_code),
            },
            EncodedRequestTerminal::Indeterminate { reason_code }
            | EncodedRequestTerminal::Abandoned { reason_code } => {
                ProviderBoundTerminalV2::Indeterminate {
                    reason_digest: Digest32::of_bytes(reason_code.as_bytes()),
                    terminal_evidence_digest: None,
                }
            }
        };
        let receipt = ProviderBoundDeliveryReceiptV2::observe_record(
            &encoded.preparation.to_record(),
            StableId::new(&encoded.binding.attempt_id).map_err(invalid)?,
            StableId::new(&encoded.binding.request_binding_id).map_err(invalid)?,
            terminal,
            observed_at,
        )
        .map_err(invalid)?;
        let Phase::Encoded(encoded) = std::mem::replace(&mut state.phase, Phase::Busy) else {
            return Err(invalid("encoded terminal state changed"));
        };
        state.phase = Phase::Terminal { encoded, receipt };
        Ok(())
    }
}

fn terminal_digest(kind: &str, actual: &str) -> Digest32 {
    let mut bytes = b"hepta.memory-host-terminal.v1".to_vec();
    for part in [kind, actual] {
        bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
        bytes.extend_from_slice(part.as_bytes());
    }
    Digest32::of_bytes(&bytes)
}

pub(super) struct MemoryGuard<A: AgentdMemoryPhysicalAdaptersV1>(pub(super) Arc<MemoryAttempt<A>>);

impl<A: AgentdMemoryPhysicalAdaptersV1 + 'static> EphemeralModelInputFinalUseGuard
    for MemoryGuard<A>
{
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Err(model_error(invalid(
            "actual finalized provider binding is required",
        )))))
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move { self.0.bind(binding).await.map_err(model_error) })
    }
}

impl<A: AgentdMemoryPhysicalAdaptersV1> EncodedRequestBodyObserver for MemoryAttempt<A> {
    fn observe_encoded_body<'a>(
        &'a self,
        body: &'a [u8],
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        Box::pin(async move {
            self.observe_body(body)
                .await
                .map_err(|error| error.to_string())
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        Box::pin(std::future::ready(
            self.finish(terminal).map_err(|error| error.to_string()),
        ))
    }
}
