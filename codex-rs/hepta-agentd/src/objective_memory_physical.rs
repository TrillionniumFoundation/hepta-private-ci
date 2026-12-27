//! Read-only Memory contribution for an actual physical provider attempt.
//! Admission, value and tokenizer material must come from explicit host owners.
//! This adapter cannot provide defaults, provider authority or learning writes.

use std::path::PathBuf;
use std::sync::Arc;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_hepta_context_compiler::CanonicalSerializedContextV2;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextAttachmentV2;
use codex_hepta_context_compiler::ContextCompilationRequestV2;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::ProviderBoundDeliveryReceiptV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::build_attachment;
use codex_hepta_context_compiler::record_canonical_text_serialization_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdMemoryRankPredictionsV1;

use super::super::AgentdInitialMemorySourceV1;
use super::super::AgentdOwnedMemoryCandidatesV1;
use super::AgentdCompiledMemoryContextV1;
use super::AgentdMemoryContextAdmissionV1;

#[path = "objective_memory_physical_attempt.rs"]
mod attempt;
#[path = "objective_memory_physical_encoding.rs"]
mod encoding;
#[path = "objective_memory_physical_preparation.rs"]
mod preparation;

#[path = "objective_memory_physical_materials.rs"]
mod materials;
pub use materials::AgentdMemoryPhysicalReadV1;

#[path = "objective_memory_physical_source.rs"]
mod submission_source;

use attempt::MemoryAttempt;
use encoding::MemoryPayload;

/// A caller must obtain all of these from its independently admitted owners.
/// The existing ranker's raw FixedQ32 targets are not Context expected values.
pub struct AgentdMemoryPhysicalMaterialsV1 {
    pub request: ContextCompilationRequestV2,
    /// Complete provider request cap, independent of the Memory-only budget.
    /// The selected profile, actual model window and original Prompt may only narrow it.
    pub maximum_final_request_tokens: u64,
    pub admissions: Vec<AgentdMemoryContextAdmissionV1>,
    pub snapshot: VerifiedAdmissionSnapshotV2,
    pub provider_tokenizer_identity: ExactTokenizerIdentityV2,
}

/// Required production sources, with no default verifier, value or tokenizer.
/// Implementations must enforce their original bounded execution/deadline rules.
/// These interfaces do not attest that a particular implementation is qualified.
pub trait AgentdMemoryPhysicalAdaptersV1:
    ContextAdmissionVerifierV2 + ExactTokenizerV2 + ExactProviderRequestTokenizerV2 + Send + Sync
{
    /// Prepare this exact physical attempt before the first bounded Memory read.
    /// A warm owner must copy the actual attempt/configuration identity before
    /// returning this future, then return one prepared instance used by every
    /// subsequent Context and provider tokenizer call. Preparation must not
    /// renew the signed Objective deadline or start a Memory read lease.
    /// Blocking startup must receive original_deadline and cancelled in its
    /// worker loop; dropping an async future does not preempt blocking work.
    /// Cancellation belongs to cold preparation and is disarmed on success.
    /// The default is only for owners that need no per-attempt preparation.
    fn prepare_for_physical_attempt(
        self: Arc<Self>,
        _request: &EphemeralModelInputContext<'_>,
        _original_deadline: std::time::Instant,
        _cancelled: Arc<std::sync::atomic::AtomicBool>,
    ) -> ModelProviderPolicyFuture<'static, Arc<Self>>
    where
        Self: Sized + 'static,
    {
        Box::pin(async move { Ok(self) })
    }

    /// A prepared warm owner must verify the exact attempt, live worker,
    /// original expiry, and its admitted provider/model/profile/configuration
    /// against this real host observation. This check must never restart or
    /// renew a worker. Default Ok does not attest production readiness.
    fn require_ready_for_physical_attempt(
        &self,
        _attempt_id: &str,
        _configuration: &HostedModelConfigurationObservationV1,
    ) -> Result<(), AgentdError> {
        Ok(())
    }

    /// Explicit issuer phase after the one original Memory read.
    /// Read-only callbacks below must never repeat an authorizing write.
    /// The default is a no-op for owners whose records are already admitted.
    fn issue_for_physical_attempt(
        &self,
        _memory: &AgentdOwnedMemoryCandidatesV1,
        _predictions: &AgentdMemoryRankPredictionsV1,
        _request: &EphemeralModelInputContext<'_>,
    ) -> Result<(), AgentdError> {
        Ok(())
    }

    fn compilation_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError>;

    /// Read the current independently authenticated successor, never mint one
    /// by replacing the timestamp or revocation fields of retained evidence.
    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError>;
}

/// Actual host scope; it does not equate a thread/turn with an Objective run.
/// The private source separately retains its original signed run/publication.
pub struct AgentdMemoryPhysicalScopeV1 {
    pub thread_id: String,
    pub turn_id: String,
    pub cwd: PathBuf,
}

pub struct AgentdMemoryPhysicalInputV1<A: AgentdMemoryPhysicalAdaptersV1> {
    source: AgentdInitialMemorySourceV1,
    scope: AgentdMemoryPhysicalScopeV1,
    query: String,
    limit: u16,
    adapters: Arc<A>,
    canonical_prompt: Option<crate::prompt_runtime::PromptContextObservation>,
}

/// Retain this optional, attempt-specific readback if the host needs evidence.
/// No lookup of an ambient/latest attempt and no durable writer are introduced.
pub struct AgentdMemoryPhysicalEvidenceV1<A: AgentdMemoryPhysicalAdaptersV1>(Arc<MemoryAttempt<A>>);

impl<A: AgentdMemoryPhysicalAdaptersV1> AgentdMemoryPhysicalEvidenceV1<A> {
    // Unit tests consume this evidence only after dropping the proposal's guard
    // and observer. No live attempt or production API can change its budget.
    #[cfg(test)]
    pub(crate) fn compare_source_budget_for_test(
        self,
        input: &EphemeralModelInputContext<'_>,
        other_cap: u64,
    ) -> Result<(u64, ModelProviderSha256Digest, ModelProviderSha256Digest), AgentdError> {
        Arc::try_unwrap(self.0)
            .map_err(|_| invalid("budget regression requires an unshared retired attempt"))?
            .compare_source_budget_for_test(input, other_cap)
    }

    pub fn attempt_id(&self) -> &str {
        &self.0.identity.attempt_id
    }

    pub fn rank_predictions(&self) -> &AgentdMemoryRankPredictionsV1 {
        self.0.predictions()
    }

    pub fn provider_preparation(
        &self,
    ) -> Result<
        Option<codex_hepta_context_compiler::ProviderBoundDeliveryPreparationRecordV2>,
        AgentdError,
    > {
        self.0.preparation()
    }

    pub fn final_request_proof(
        &self,
    ) -> Result<Option<codex_hepta_context_compiler::ProviderFinalRequestProofV2>, AgentdError>
    {
        self.0.final_request_proof()
    }

    /// Exact historical reads in order: compilation, typed prediction refresh,
    /// contribution, guard and encoded-body revalidation. No clock is rewritten.
    pub fn memory_observations(
        &self,
    ) -> Result<Vec<crate::ObjectiveMemoryCandidatesV1>, AgentdError> {
        self.0.memory_observations()
    }

    pub fn terminal_observation(
        &self,
    ) -> Result<Option<ProviderBoundDeliveryReceiptV2>, AgentdError> {
        self.0.terminal_observation()
    }
}

impl AgentdInitialMemorySourceV1 {
    /// Stage this original weak source against IDs already allocated by the
    /// actual front end. The owner must do this before the Core turn starts;
    /// staging cannot create a source, renew a run or grant provider authority.
    pub fn stage_physical_input<A: AgentdMemoryPhysicalAdaptersV1 + 'static>(
        &self,
        owner: &ObjectiveMemoryInputOwnerV1,
        scope: AgentdMemoryPhysicalScopeV1,
        query: String,
        limit: u16,
        adapters: Arc<A>,
    ) -> Result<(), AgentdError> {
        let thread_id = scope.thread_id.clone();
        let turn_id = scope.turn_id.clone();
        let source = self.physical_input(scope, query, limit, adapters)?;
        owner
            .stage(&thread_id, &turn_id, Arc::new(source))
            .map_err(policy_error)
    }

    pub fn physical_input<A: AgentdMemoryPhysicalAdaptersV1>(
        &self,
        scope: AgentdMemoryPhysicalScopeV1,
        query: String,
        limit: u16,
        adapters: Arc<A>,
    ) -> Result<AgentdMemoryPhysicalInputV1<A>, AgentdError> {
        if scope.thread_id.is_empty()
            || scope.thread_id.len() > 256
            || scope.turn_id.is_empty()
            || scope.turn_id.len() > 256
            || !scope.cwd.is_absolute()
            || query.is_empty()
            || query.len() > 2048
            || !(1..=4).contains(&limit)
        {
            return Err(invalid("physical Memory scope or original query bounds"));
        }
        source_now(self)?;
        Ok(AgentdMemoryPhysicalInputV1 {
            source: self.clone(),
            scope,
            query,
            limit,
            adapters,
            canonical_prompt: None,
        })
    }
}

struct AttemptIdentity {
    attempt_id: String,
    thread_id: String,
    turn_id: String,
    provider_id: String,
    model: String,
    configuration: HostedModelConfigurationObservationV1,
}

struct MemoryCompilation {
    context: AgentdCompiledMemoryContextV1,
    canonical: CanonicalSerializedContextV2,
    attachment: ContextAttachmentV2,
    snapshot: VerifiedAdmissionSnapshotV2,
    selected_admissions: Vec<ContextAdmissionRecordV2>,
    provider_tokenizer_identity: ExactTokenizerIdentityV2,
    maximum_final_request_tokens: u64,
    predictions: AgentdMemoryRankPredictionsV1,
}

impl<A: AgentdMemoryPhysicalAdaptersV1 + 'static> EphemeralModelInputContributor
    for AgentdMemoryPhysicalInputV1<A>
{
    fn is_active(&self, thread: &ExtensionData, turn: &ExtensionData) -> bool {
        thread.level_id() == self.scope.thread_id && turn.level_id() == self.scope.turn_id
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            let (proposal, _evidence) = self.prepare_attempt(input).await.map_err(model_error)?;
            Ok(Some(proposal))
        })
    }
}

fn compile_memory<A: AgentdMemoryPhysicalAdaptersV1>(
    memory: AgentdOwnedMemoryCandidatesV1,
    predictions: AgentdMemoryRankPredictionsV1,
    materials: AgentdMemoryPhysicalMaterialsV1,
    adapters: &A,
    input: &EphemeralModelInputContext<'_>,
) -> Result<MemoryCompilation, AgentdError> {
    let AgentdMemoryPhysicalMaterialsV1 {
        request,
        maximum_final_request_tokens,
        admissions,
        snapshot,
        provider_tokenizer_identity,
    } = materials;
    if !request.candidates.is_empty()
        || request.model_profile.provider_id_digest
            != Digest32::of_bytes(input.provider_id.as_bytes())
        || request.model_profile.provider_model_digest != Digest32::of_bytes(input.model.as_bytes())
        || request.model_profile.tokenizer_digest != provider_tokenizer_identity.identity_digest()
        || provider_tokenizer_identity.provider_id() != input.provider_id
        || provider_tokenizer_identity.model() != input.model
        || adapters.identity().map_err(invalid)? != provider_tokenizer_identity
    {
        return Err(invalid(
            "Memory-only compilation or explicit provider/tokenizer binding differs",
        ));
    }
    if maximum_final_request_tokens == 0
        || maximum_final_request_tokens > request.model_profile.maximum_context_tokens
    {
        return Err(invalid(
            "complete request cap exceeds the admitted model profile",
        ));
    }
    let mut maximum_final_request_tokens = maximum_final_request_tokens;
    if let Some(window) = input.model_context_window {
        maximum_final_request_tokens = maximum_final_request_tokens
            .min(u64::try_from(window).map_err(|_| invalid("actual model context window"))?);
    }
    if snapshot.observed_unix_ms() > source_now(&memory.source)? {
        return Err(invalid("initial admission snapshot is from the future"));
    }
    let records: Vec<_> = admissions
        .iter()
        .map(|policy| policy.admission.clone())
        .collect();
    let context = memory.compile_context(request, admissions, &snapshot, adapters, adapters)?;
    if context.memory.is_empty()
        || context.memory.len() != context.compiled.selected_candidates().len()
    {
        return Err(invalid(
            "Memory physical input requires a complete Memory-only selected set",
        ));
    }
    let canonical = record_canonical_text_serialization_v3(
        &context.compiled,
        &context.profile,
        attempt_id("serialization", input.attempt_id)?,
        context.memory.clone(),
        adapters,
    )
    .map_err(invalid)?;
    let attachment = build_attachment(
        &context.compiled,
        canonical.serialized_context(),
        &context.profile,
        &snapshot,
        attempt_id("attachment", input.attempt_id)?,
    )
    .map_err(invalid)?;
    let selected_admissions = records
        .into_iter()
        .filter(|record| {
            context
                .compiled
                .receipt()
                .selected_item_ids()
                .contains(&record.item_id)
        })
        .collect();
    Ok(MemoryCompilation {
        context,
        canonical,
        attachment,
        snapshot,
        selected_admissions,
        provider_tokenizer_identity,
        maximum_final_request_tokens,
        predictions,
    })
}

fn source_binding(
    compiled: &MemoryCompilation,
    payload: &MemoryPayload,
    input: &EphemeralModelInputContext<'_>,
    configuration: &HostedModelConfigurationObservationV1,
) -> Result<ModelProviderSha256Digest, AgentdError> {
    let pin = compiled.predictions.model_pin();
    let actual = configuration.configuration();
    let mut bytes = b"hepta.objective-memory-physical-source.v2".to_vec();
    for part in [
        input.attempt_id,
        input.thread_id,
        input.turn_id,
        input.base_logical_request_sha256.as_str(),
        compiled
            .context
            .memory_observation()
            .candidate_receipt_digest
            .as_str(),
        actual.provider_id.as_str(),
        actual.model.as_str(),
        actual.model_info_sha256.as_str(),
        actual.instructions_sha256.as_str(),
        actual.tools_sha256.as_str(),
        actual.request_settings_sha256.as_str(),
    ] {
        bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
        bytes.extend_from_slice(part.as_bytes());
    }
    for digest in [
        compiled.context.compiled.receipt().receipt_digest(),
        compiled.attachment.attachment_digest(),
        compiled.canonical.coverage_digest(),
        Digest32::of_bytes(payload.content.as_bytes()),
        pin.payload_digest,
        pin.artifact_digest,
        pin.objective_digest,
        pin.dataset_digest,
        pin.sensor_core_digest,
        pin.training_profile_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&pin.generation.get().to_be_bytes());
    bytes.extend_from_slice(&configuration.incarnation().to_be_bytes());
    bytes.extend_from_slice(&compiled.maximum_final_request_tokens.to_be_bytes());
    ModelProviderSha256Digest::parse(Digest32::of_bytes(&bytes).to_string()).map_err(policy_error)
}

fn source_now(source: &AgentdInitialMemorySourceV1) -> Result<u64, AgentdError> {
    let state = source
        .owner
        .upgrade()
        .ok_or_else(|| invalid("original Agentd owner retired"))?;
    source.require_current(&state)?;
    state.require_current_run_start(source.expected.record())
}

fn attempt_id(kind: &str, attempt: &str) -> Result<StableId, AgentdError> {
    StableId::new(format!(
        "memory-{kind}:{}",
        Digest32::of_bytes(attempt.as_bytes())
    ))
    .map_err(invalid)
}

fn invalid(detail: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!("actual Memory physical input: {detail}"))
}

fn policy_error(error: ModelProviderPolicyError) -> AgentdError {
    invalid(format!("{}: {}", error.reason_code(), error.detail()))
}

fn model_error(error: AgentdError) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "objective_memory_physical_input_unavailable",
        error.to_string(),
    )
}
