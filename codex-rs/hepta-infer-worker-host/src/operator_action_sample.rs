//! Binary-private association of real teacher choices with their original inputs.
//!
//! The operator authorizes capture/encoding before preparing these tasks. This
//! module grants no Memory/ModelUpdate use and authenticates no policy scores.
//! Requests are descriptive operator input, not Agentd observed invocations.

use codex_hepta_agentd::CalibratedCellActivationProfileV1;
use codex_hepta_agentd::CalibratedCellActivationV1;
use codex_hepta_agentd::CalibratedCellProfileSpecV1;
use codex_hepta_agentd::descriptive_calibrated_request_bytes_v1;
use codex_hepta_infer_worker_host::native_app_server::FrozenNativeActionTaskV1;
use codex_hepta_infer_worker_host::native_app_server::NativeActionOptionV1;
use codex_hepta_infer_worker_host::native_app_server::NativeActionTaskSpecV1;
use codex_hepta_infer_worker_host::native_app_server::NativeObservedActionChoiceV1;
use codex_hepta_infer_worker_host::native_app_server::NativeObservedTurnV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(crate) type OperatorResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

/// The host freezes this partition before issuing the actual request. It is
/// absent from the teacher prompt; no external predecision authority is claimed.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum OperatorSampleUseV1 {
    Training,
    Retention,
}
impl OperatorSampleUseV1 {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::Training => "training",
            Self::Retention => "retention",
        }
    }
}

pub(crate) struct PreparedCalibratedTaskV1 {
    task: FrozenNativeActionTaskV1,
    profile: CalibratedCellActivationProfileV1,
    profile_spec: CalibratedCellProfileSpecV1,
    activation: CalibratedCellActivationV1,
    usage: OperatorSampleUseV1,
    prepared_record: Vec<u8>,
}

/// No constructor, Clone or Deserialize accepts independently supplied features
/// and labels. Only consuming a prepared task with a matching private capture
/// can produce this pair. It is evidence of a physical association, not truth.
pub(crate) struct NativeCalibratedActionSampleV1 {
    choice: NativeObservedActionChoiceV1,
    profile_spec: CalibratedCellProfileSpecV1,
    activation: CalibratedCellActivationV1,
    usage: OperatorSampleUseV1,
    label: [i64; 2],
    source_digest: Digest32,
    source_bytes: Vec<u8>,
}

impl NativeCalibratedActionSampleV1 {
    /// Persist before consuming the pair in dataset construction, including when
    /// a later duplicate/profile check rejects the complete dataset.
    pub(crate) fn evidence_bytes(&self) -> &[u8] {
        &self.source_bytes
    }
}

#[path = "operator_action_dataset.rs"]
mod dataset;
// Other test targets include this source without consuming the binary re-export.
#[allow(unused_imports)]
pub(crate) use dataset::NativeCalibratedDatasetV1;

#[path = "operator_sample_memory.rs"]
mod memory;
// Shared source is also included by tests that do not construct a Memory owner.
#[allow(unused_imports)]
pub(crate) use memory::NativeActionMemoryIngressV1;

/// Freeze the actual supplied score meanings, not an opaque unexplained hash.
pub(crate) fn operator_score_semantics_digest_v1(text: &str) -> OperatorResult<Digest32> {
    if text.is_empty() || text.len() > 4096 {
        return Err("score semantics must contain 1..4096 bytes".into());
    }
    Ok(Digest32::of_parts(&[
        b"hepta.operator.calibrated-score-semantics.v1",
        text.as_bytes(),
    ]))
}

impl PreparedCalibratedTaskV1 {
    pub(crate) fn new(
        config: &NativeWorkerConfig,
        request: &CalibratedDecisionRequestV1,
        profile_spec: CalibratedCellProfileSpecV1,
        ordered_candidates: [NativeActionOptionV1; 2],
        instruction: String,
        score_semantics: &str,
        usage: OperatorSampleUseV1,
    ) -> OperatorResult<Self> {
        Self::new_with_operator_context(
            config,
            request,
            profile_spec,
            ordered_candidates,
            instruction,
            score_semantics,
            usage,
            "",
        )
    }

    /// Additional task material is part of the actual complete input. It is
    /// never represented only by a digest or interpreted after the choice.
    pub(crate) fn new_with_operator_context(
        config: &NativeWorkerConfig,
        request: &CalibratedDecisionRequestV1,
        profile_spec: CalibratedCellProfileSpecV1,
        ordered_candidates: [NativeActionOptionV1; 2],
        instruction: String,
        score_semantics: &str,
        usage: OperatorSampleUseV1,
        operator_context: &str,
    ) -> OperatorResult<Self> {
        if operator_context.len() > 8192 || operator_context.as_bytes().contains(&0) {
            return Err("operator task context exceeds its explicit bound".into());
        }
        if ordered_candidates.each_ref().map(|item| &item.candidate_id)
            != profile_spec.candidate_ids.each_ref()
        {
            return Err("task and encoder candidate order disagree".into());
        }
        if operator_score_semantics_digest_v1(score_semantics)?
            != profile_spec.score_semantics_digest
        {
            return Err("supplied score meanings differ from the frozen encoder profile".into());
        }
        let profile = CalibratedCellActivationProfileV1::new(profile_spec.clone())?;
        let activation = profile.encode(request)?;
        let request_bytes = descriptive_calibrated_request_bytes_v1(request)?;
        // Exhaustive fields make any future profile addition an encoding duty.
        let CalibratedCellProfileSpecV1 {
            candidate_ids,
            action_semantics_digest,
            score_semantics_digest,
            policy_digest,
            policy_generation,
            objective_class_digest,
            maximum_in_domain_ood_score,
            utility_lower,
            utility_upper,
        } = &profile_spec;
        let complete_input = serde_json::to_string(&(
            "hepta.operator.calibrated-task.complete-input.v2",
            "descriptive operator request; no Agentd observation authority",
            operator_context,
            score_semantics,
            "Q24 input: each ordered candidate contributes legal, veto, confidence, OOD score, normalized utility; then three one-hot risk classes low/elevated/high and minimum confidence. Utility uses the stated lower/upper range; probabilities are Q32-to-Q24 round-nearest ties-up. These coordinates are lossy and do not replace the original Q32 policy gates.",
            std::str::from_utf8(&request_bytes)?,
            (
                candidate_ids.each_ref().map(StableId::as_str),
                action_semantics_digest.into_array(),
                score_semantics_digest.into_array(),
                policy_digest.into_array(),
                policy_generation,
                objective_class_digest.into_array(),
                maximum_in_domain_ood_score.raw(),
                utility_lower.raw(),
                utility_upper.raw(),
            ),
            profile.source_profile_digest().into_array(),
            activation.values_q24(),
            activation.request_digest().into_array(),
            activation.input_digest().into_array(),
        ))?;
        let task = FrozenNativeActionTaskV1::new(
            config,
            request.decision_id.clone(),
            NativeActionTaskSpecV1 {
                ordered_candidates,
                instruction,
                complete_input,
            },
        )?;
        if task.interpretation_digest() != profile_spec.action_semantics_digest {
            return Err("task meanings differ from the frozen action profile".into());
        }
        let prepared_record = serde_json::to_vec(&(
            "hepta.operator.prepared-task-split.v1",
            config.agent_id.as_str(),
            config.generation,
            &config.model,
            task.request_id().as_str(),
            task.prompt(),
            task.digest().into_array(),
            task.interpretation_digest().into_array(),
            activation.source_profile_digest().into_array(),
            activation.request_digest().into_array(),
            activation.input_digest().into_array(),
            usage.as_str(),
        ))?;
        Ok(Self {
            task,
            profile,
            profile_spec,
            activation,
            usage,
            prepared_record,
        })
    }

    pub(crate) fn request_id(&self) -> &StableId {
        self.task.request_id()
    }

    pub(crate) fn prompt(&self) -> &str {
        self.task.prompt()
    }

    /// Persist this complete original split record with fsync before the actual
    /// provider call. A descriptor/digest alone is not a durable host checkpoint.
    pub(crate) fn prepared_record_bytes(&self) -> &[u8] {
        &self.prepared_record
    }

    pub(crate) fn input_digest(&self) -> Digest32 {
        self.activation.input_digest()
    }

    /// Never read a separately supplied label, feature vector or output string.
    /// The unique final answer must come from the live item lifecycle capability.
    pub(crate) fn observe(
        self,
        observed: &NativeObservedTurnV1,
    ) -> OperatorResult<NativeCalibratedActionSampleV1> {
        let choice = self.task.observe(observed)?;
        let final_answer = observed
            .final_answer()
            .map_err(|reason| format!("native final answer unavailable: {reason:?}"))?;
        let label = self
            .profile
            .teacher_label(&CalibratedDispositionV1::Selected(
                choice.action_id().clone(),
            ))?;
        let source_digest = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.operator.native-calibrated-action-source.v1",
            choice.source_digest().into_array(),
            final_answer.digest().into_array(),
            self.activation.request_digest().into_array(),
            self.activation.input_digest().into_array(),
            self.activation.source_profile_digest().into_array(),
            Digest32::of_bytes(&self.prepared_record).into_array(),
            self.usage.as_str(),
            label,
        ))?);
        // Retain exact original JSON bytes as strings, not a constructor capable
        // of recovering a private capture. These remain private host data.
        let source_bytes = serde_json::to_vec(&(
            "hepta.operator.native-calibrated-action-evidence.v1",
            source_digest.into_array(),
            observed.owner().as_str(),
            observed.generation(),
            observed.digest().into_array(),
            choice.task_digest().into_array(),
            choice.interpretation_digest().into_array(),
            choice.source_digest().into_array(),
            std::str::from_utf8(&self.prepared_record)?,
            final_answer.digest().into_array(),
            final_answer.message_stream_digest().into_array(),
            final_answer.item_completed_digest().into_array(),
            (
                std::str::from_utf8(observed.request_payload())?,
                std::str::from_utf8(observed.terminal_payload())?,
                std::str::from_utf8(observed.output_payload())?,
                std::str::from_utf8(final_answer.item_completed_payload())?,
            ),
            (
                self.usage.as_str(),
                self.activation.request_digest().into_array(),
                self.activation.input_digest().into_array(),
                self.activation.source_profile_digest().into_array(),
                self.activation.values_q24(),
                label,
            ),
        ))?;
        if source_bytes.len() > 256 * 1024 {
            return Err("native action evidence exceeds the operator source budget".into());
        }
        Ok(NativeCalibratedActionSampleV1 {
            choice,
            profile_spec: self.profile_spec,
            activation: self.activation,
            usage: self.usage,
            label,
            source_digest,
            source_bytes,
        })
    }
}
