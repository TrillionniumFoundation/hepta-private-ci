//! Current Native loop inputs and actual original-owner effect observations.
//! Public getters are data only. Construction remains inside the native caller.

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationContinuationReceiptV1;
use codex_hepta_ndu::GenerationExecutionDecisionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::super::super::NativeWorkerConfig;
use super::super::profile::NativeGenerationProfileV1;
use super::Result;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeGenerationActionEntryV1 {
    pub candidate_id: StableId,
    pub action: GenerationActionV1,
    /// Declared solver units, never measured MAC, tokens, billing or RAM.
    pub modeled_cost_units: u32,
    pub eligible: bool,
}

#[derive(Clone, Debug)]
pub struct NativeGenerationStepQueryV1 {
    principal_id: StableId,
    worker_generation: u64,
    model: String,
    maximum_in_flight: usize,
    profile_digest: Digest32,
    decision: GenerationExecutionDecisionV1,
    request_id: String,
    prompt: Option<String>,
    previous: String,
    catalog: Vec<NativeGenerationActionEntryV1>,
    selected_candidate: StableId,
    encoder_input: Vec<u8>,
    encoder_input_digest: Digest32,
    task_digest: Digest32,
    continuation: Option<GenerationContinuationReceiptV1>,
}

impl NativeGenerationStepQueryV1 {
    pub(crate) fn new(
        config: &NativeWorkerConfig,
        profile: &NativeGenerationProfileV1,
        maximum_in_flight: usize,
        decision: GenerationExecutionDecisionV1,
        request_id: String,
        task: &str,
        previous: &str,
        prompt: Option<&str>,
    ) -> Result<Self> {
        let principal_id = StableId::new(config.agent_id.to_string())?;
        let catalog = profile.current_action_catalog(decision.before)?;
        if !(1..=256).contains(&maximum_in_flight)
            || !decision.value.is_finite()
            || prompt.is_none() && decision.action != GenerationActionV1::Emit
        {
            return Err("native step does not match its complete current action catalog".into());
        }
        let selected_candidate = catalog
            .iter()
            .find(|row| {
                row.action == decision.action
                    && row.modeled_cost_units == decision.cost_units
                    && row.eligible
            })
            .ok_or("native step does not match its complete current action catalog")?
            .candidate_id
            .clone();
        let before = decision.before;
        let menu: Vec<_> = catalog
            .iter()
            .map(|row| {
                (
                    row.candidate_id.as_str(),
                    row.modeled_cost_units,
                    row.eligible,
                )
            })
            .collect();
        // The actual source encoder must consume these COMPLETE bytes. HCSQ0001
        // contains the later Q24 rows; it is not interchangeable with this input.
        let encoder_input = serde_json::to_vec(&(
            "hepta.native-generation.cell-input.v1",
            (
                principal_id.as_str(),
                config.generation,
                &config.model,
                &config.agentd_socket,
                config.timeout.as_millis(),
                maximum_in_flight,
            ),
            (
                profile.digest().to_string(),
                before.session_id,
                before.version,
                before.state,
                before.remaining_refinements,
                before.remaining_units,
                before.observation_digest.to_string(),
            ),
            (
                decision.version,
                action_name(decision.action),
                decision.cost_units,
                decision.value.to_bits(),
                &request_id,
                prompt,
                task,
                previous,
            ),
            menu,
        ))?;
        if encoder_input.len() > 128 * 1024 {
            return Err("native complete encoder input exceeds its fixed byte cap".into());
        }
        let encoder_input_digest = Digest32::of_bytes(&encoder_input);
        Ok(Self {
            principal_id,
            worker_generation: config.generation,
            model: config.model.clone(),
            maximum_in_flight,
            profile_digest: profile.digest(),
            decision,
            request_id,
            prompt: prompt.map(str::to_owned),
            previous: previous.to_owned(),
            catalog,
            selected_candidate,
            encoder_input,
            encoder_input_digest,
            task_digest: Digest32::of_bytes(task.as_bytes()),
            continuation: None,
        })
    }

    /// Only the original Native loop attaches the receipt from its own session.
    /// None returns the original query bytes and digest without reserialization.
    pub(crate) fn with_continuation(
        mut self,
        receipt: Option<GenerationContinuationReceiptV1>,
    ) -> Result<Self> {
        let Some(receipt) = receipt else {
            return Ok(self);
        };
        let initial = receipt.initial();
        let scope = receipt.scope();
        if self.continuation.is_some()
            || initial.session_id != self.decision.before.session_id
            || scope.physical_profile_digest != self.profile_digest
            || scope.task_digest != self.task_digest
            || scope.observation_digest != self.task_digest
            || initial.observation_digest != scope.observation_digest
            || receipt.admitted_model_digest().is_zero()
        {
            return Err("Native continuation receipt belongs to another initial problem".into());
        }
        let original: serde_json::Value = serde_json::from_slice(&self.encoder_input)?;
        self.encoder_input = serde_json::to_vec(&(
            "hepta.native-generation.cell-continuation-input.v1",
            original,
            super::super::continuation::receipt_binding(receipt),
        ))?;
        if self.encoder_input.len() > 128 * 1024 {
            return Err("Native complete continuation query exceeds its fixed byte cap".into());
        }
        self.encoder_input_digest = Digest32::of_bytes(&self.encoder_input);
        self.continuation = Some(receipt);
        Ok(self)
    }

    pub fn continuation(&self) -> Option<GenerationContinuationReceiptV1> {
        self.continuation
    }

    pub fn principal_id(&self) -> &StableId {
        &self.principal_id
    }
    pub fn worker_generation(&self) -> u64 {
        self.worker_generation
    }
    pub fn model(&self) -> &str {
        &self.model
    }
    pub fn maximum_in_flight(&self) -> usize {
        self.maximum_in_flight
    }
    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }
    pub fn decision(&self) -> GenerationExecutionDecisionV1 {
        self.decision
    }
    pub fn request_id(&self) -> &str {
        &self.request_id
    }
    pub fn prompt(&self) -> Option<&str> {
        self.prompt.as_deref()
    }
    pub fn previous_output(&self) -> &str {
        &self.previous
    }
    pub fn catalog(&self) -> &[NativeGenerationActionEntryV1] {
        &self.catalog
    }
    pub fn encoder_input_bytes(&self) -> &[u8] {
        &self.encoder_input
    }
    pub fn encoder_input_digest(&self) -> Digest32 {
        self.encoder_input_digest
    }
    pub fn selected_candidate(&self) -> &StableId {
        // Retain the constructor's validated entry; no Cell candidate becomes an action.
        &self.selected_candidate
    }
}

pub(crate) fn action_name(action: GenerationActionV1) -> String {
    match action {
        GenerationActionV1::Emit => "emit".to_owned(),
        GenerationActionV1::Refine(index) => format!("refine:{index}"),
    }
}

/// Original final-use fields captured after claim and durable dispatch, before
/// entering the effect. This value cannot manufacture a VerifiedUseToken.
#[derive(Clone, Debug)]
pub struct NativeGenerationFinalUseV1 {
    binding: FinalUseBinding,
    native_record: NativeRunRecord,
    now_ms: u64,
}

impl NativeGenerationFinalUseV1 {
    pub(crate) fn from_owner(
        binding: FinalUseBinding,
        native_record: NativeRunRecord,
        now_ms: u64,
    ) -> Result<Self> {
        let dispatch = native_record
            .dispatch
            .as_ref()
            .ok_or("native final-use observation lacks original durable dispatch")?;
        if native_record.state != NativeReservationState::Dispatching
            || native_record.turn_id.is_some()
            || native_record.observation.is_some()
            || native_record.cancel_requested
            || native_record.pre_dispatch_stop.is_some()
            || native_record.dispatch_rejection.is_some()
            || dispatch.codex_payload_digest.as_deref()
                != Some(
                    Digest32::from_array(binding.payload_sha256)
                        .to_string()
                        .as_str(),
                )
            || dispatch.codex_request_digest.as_deref()
                != Some(
                    Digest32::from_array(binding.request_sha256)
                        .to_string()
                        .as_str(),
                )
            || dispatch.codex_authority_epoch.is_none()
            || dispatch.codex_revocation_revision.is_none()
            || dispatch.codex_revocation_head_sha256.is_none()
            || dispatch.codex_authority_witness_sha256.is_none()
            || dispatch
                .codex_deadline_ms
                .is_none_or(|deadline| now_ms >= deadline)
        {
            return Err("native final-use fields differ from the original live owner".into());
        }
        Ok(Self {
            binding,
            native_record,
            now_ms,
        })
    }

    pub fn binding(&self) -> &FinalUseBinding {
        &self.binding
    }
    pub fn native_record(&self) -> &NativeRunRecord {
        &self.native_record
    }
    pub fn now_ms(&self) -> u64 {
        self.now_ms
    }
}

/// Admission is not permission. LocalSeal uses only an already observed output.
/// Only the original native caller can construct the FinalUse payload.
#[derive(Clone, Debug)]
pub enum NativeGenerationUseV1 {
    Admission {
        now_ms: u64,
    },
    LocalSeal {
        now_ms: u64,
        source: NativeRunRecord,
    },
    FinalUse(NativeGenerationFinalUseV1),
}

impl NativeGenerationUseV1 {
    pub fn now_ms(&self) -> u64 {
        match self {
            Self::Admission { now_ms } | Self::LocalSeal { now_ms, .. } => *now_ms,
            Self::FinalUse(value) => value.now_ms,
        }
    }

    pub(crate) fn refreshed(&self, now_ms: u64) -> Result<Self> {
        Ok(match self {
            Self::Admission { .. } => Self::Admission { now_ms },
            Self::LocalSeal { source, .. } => Self::LocalSeal {
                now_ms,
                source: source.clone(),
            },
            Self::FinalUse(value) => Self::FinalUse(NativeGenerationFinalUseV1::from_owner(
                value.binding.clone(),
                value.native_record.clone(),
                now_ms,
            )?),
        })
    }

    pub(crate) fn digest(&self) -> Result<Digest32> {
        // Time is checked live but excluded from identity: a later read cannot
        // by itself change the durable semantic request on legitimate recovery.
        let bytes = match self {
            Self::Admission { .. } => serde_json::to_vec(&("hepta.native-step.admission.v1",))?,
            Self::LocalSeal { source, .. } => {
                serde_json::to_vec(&("hepta.native-step.local-seal.v1", source))?
            }
            Self::FinalUse(value) => serde_json::to_vec(&(
                "hepta.native-step.final-use.v1",
                (
                    &value.binding.subject_id,
                    &value.binding.destination_id,
                    value.binding.request_sha256,
                    value.binding.scope_sha256,
                    value.binding.payload_sha256,
                ),
                &value.native_record,
            ))?,
        };
        Ok(Digest32::of_bytes(&bytes))
    }
}
