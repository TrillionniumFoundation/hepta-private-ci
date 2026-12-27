//! Host-selected immutable CPU Reader material consumed through feature V2.
//! Artifact/runtime integrity is not source admission or a Cell/Circuit lease.

use std::fmt;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::LoadedSequenceHeadV1;
use crate::SequenceReaderRuntimeV1;
use crate::model_worker::SequenceReadFenceV3;
use crate::model_worker::evaluate_sequence_heads_v3;
use crate::neuron_microbatch::NeuronFeatureBackendV2;
use crate::neuron_microbatch::NeuronFeatureControlErrorV2;
use crate::neuron_microbatch::NeuronFeatureDispatchV2;
use crate::neuron_microbatch::NeuronFeatureObservedV2;
use crate::neuron_microbatch::NeuronFeaturePlanV2;
use crate::neuron_microbatch::NeuronFrozenFeatureV1;
use crate::neuron_microbatch::NeuronHostResourceSampleV1;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronMicrobatchWorkerV1;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;
use crate::sequence_reader_runtime_v1::sample_process_rss;
use crate::sequence_reader_runtime_v1::unix_ms;

#[path = "sequence_reader_head_bank_v1.rs"]
mod head_bank;
use head_bank::SequenceReaderHeadBankV1;

/// Host configuration, deliberately not an inference-wire deserialization type.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceReaderHostConfigV1 {
    pub model_id: StableId,
    /// Per-dispatch arithmetic cap, not a reusable resource authorization.
    pub maximum_attention_pairs: u64,
}

/// Existing host selections used to form a proposal, not a grant. The actual
/// owner must admit this scope/NDU against the sequence principal/purpose and
/// current Cell/Circuit lease. No default scope, epoch or NDU is supplied here.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceReaderPlanContextV1 {
    pub request_id: StableId,
    pub worker_id: StableId,
    pub reservation_id: StableId,
    pub deadline_unix_ms: u64,
    pub scope_digest: Digest32,
    pub ndu_snapshot_digest: Digest32,
}

pub struct SequenceReaderDispatchV1<'a> {
    pub worker: &'a mut NeuronMicrobatchWorkerV1,
    pub control: &'a mut DurableInferenceControl,
    pub context: &'a SequenceReaderPlanContextV1,
    pub signed: &'a SignedFinalUseGrant,
    pub resources: NeuronHostResourceSampleV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SequenceProviderErrorV1 {
    IncompatibleSource,
    WorkLimit,
    InvalidPlan,
    Control(NeuronFeatureControlErrorV2),
}

impl fmt::Display for SequenceProviderErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for SequenceProviderErrorV1 {}

/// A fixed artifact, local executable profile and original immutable sequence.
/// No latest-tag/path lookup, mutable weights, implicit retry or Encoder call.
pub struct SequenceReaderProviderV1 {
    artifact: LoadedSequenceHeadV1,
    head_bank: Option<SequenceReaderHeadBankV1>,
    sequence: Arc<ImmutableFeatureSequenceV3>,
    selected_runtime: SequenceReaderRuntimeV1,
    config: SequenceReaderHostConfigV1,
    source_binding: Digest32,
    runtime: NeuronModelRuntimeTupleV1,
}

impl SequenceReaderProviderV1 {
    /// Bind data only. Expired material can still reconstruct historical plans;
    /// every new physical computation must pass the real-clock freshness check.
    pub fn bind(
        artifact: LoadedSequenceHeadV1,
        sequence: Arc<ImmutableFeatureSequenceV3>,
        selected_runtime: SequenceReaderRuntimeV1,
        config: SequenceReaderHostConfigV1,
    ) -> Result<Self, SequenceProviderErrorV1> {
        let identity = sequence.identity();
        // This adapter keeps the complete V1 feature wire limit. Never pool,
        // truncate or widen the old wire to fit a larger V3 sequence silently.
        if sequence.values_q24().len() > 512
            || !artifact
                .head()
                .compatible_with(identity, sequence.shape().1)
        {
            return Err(SequenceProviderErrorV1::IncompatibleSource);
        }
        let active = sequence.mask().iter().filter(|value| **value == 1).count() as u64;
        if config.maximum_attention_pairs == 0
            || config.maximum_attention_pairs > 2_000_000
            || artifact.head().attention_pairs_for(active) > config.maximum_attention_pairs
        {
            return Err(SequenceProviderErrorV1::WorkLimit);
        }
        let manifest = Digest32::of_parts(&[
            b"hepta.sequence-reader.model-manifest.v1\0",
            artifact.artifact_digest().as_array(),
            artifact.head().digest().as_array(),
            selected_runtime.runtime_digest().as_array(),
            selected_runtime.device_profile_digest().as_array(),
            config.model_id.as_str().as_bytes(),
        ]);
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: config.model_id.clone(),
            model_manifest_digest: manifest,
            weights_digest: artifact.head().digest(),
            tokenizer_digest: identity.base.tokenizer_digest,
            preprocessor_digest: identity.preprocessing_digest,
            quantization_digest: identity.base.quantization_digest,
            runtime_digest: selected_runtime.runtime_digest(),
            device_digest: selected_runtime.device_profile_digest(),
        };
        let identity_digest = identity
            .digest()
            .map_err(|_| SequenceProviderErrorV1::IncompatibleSource)?;
        let source_binding = Digest32::of_parts(&[
            b"hepta.sequence-reader.source-use.v1\0",
            identity_digest.as_array(),
            sequence.content_digest().as_array(),
            &sequence.expires_at_ms().to_be_bytes(),
            &config.maximum_attention_pairs.to_be_bytes(),
            artifact.artifact_digest().as_array(),
            manifest.as_array(),
        ]);
        Ok(Self {
            artifact,
            head_bank: None,
            sequence,
            selected_runtime,
            config,
            source_binding,
            runtime,
        })
    }

    /// Explicitly bind 2..=32 independently pinned heads in their output order.
    /// The complete bank is one new model identity requiring its own admission
    /// and FinalUse grant. A scalar model's grant cannot authorize this bank.
    pub fn bind_head_bank(
        artifacts: Vec<LoadedSequenceHeadV1>,
        sequence: Arc<ImmutableFeatureSequenceV3>,
        selected_runtime: SequenceReaderRuntimeV1,
        config: SequenceReaderHostConfigV1,
    ) -> Result<Self, SequenceProviderErrorV1> {
        let bank =
            SequenceReaderHeadBankV1::bind(&artifacts, &sequence, config.maximum_attention_pairs)?;
        let first = artifacts
            .into_iter()
            .next()
            .ok_or(SequenceProviderErrorV1::InvalidPlan)?;
        let mut provider = Self::bind(first, sequence, selected_runtime, config)?;
        let profile = Digest32::of_parts(&[
            b"hepta.sequence-reader.ordered-head-bank-profile.v1\0",
            include_bytes!("sequence_reader_head_bank_v1.rs"),
        ]);
        provider.runtime.runtime_digest = Digest32::of_parts(&[
            b"hepta.sequence-reader.ordered-head-bank-runtime.v1\0",
            provider.runtime.runtime_digest.as_array(),
            profile.as_array(),
        ]);
        provider.runtime.weights_digest = bank.weights_digest;
        provider.runtime.model_manifest_digest = Digest32::of_parts(&[
            b"hepta.sequence-reader.ordered-head-bank-manifest.v1\0",
            bank.artifact_digest.as_array(),
            bank.weights_digest.as_array(),
            provider.runtime.runtime_digest.as_array(),
            provider.runtime.device_digest.as_array(),
            provider.config.model_id.as_str().as_bytes(),
            &provider.config.maximum_attention_pairs.to_be_bytes(),
        ]);
        provider.source_binding = Digest32::of_parts(&[
            b"hepta.sequence-reader.ordered-head-bank-source-use.v1\0",
            provider.source_binding.as_array(),
            bank.artifact_digest.as_array(),
            provider.runtime.model_manifest_digest.as_array(),
        ]);
        provider.head_bank = Some(bank);
        Ok(provider)
    }

    /// Exact selected artifact, or the ordered artifact-set identity for a bank.
    pub fn artifact_digest(&self) -> Digest32 {
        self.head_bank.as_ref().map_or_else(
            || self.artifact.artifact_digest(),
            |bank| bank.artifact_digest,
        )
    }
    pub fn output_width(&self) -> usize {
        self.head_bank.as_ref().map_or(1, |bank| bank.heads.len())
    }
    pub fn source_binding(&self) -> Digest32 {
        self.source_binding
    }
    pub fn runtime_profile(&self) -> &SequenceReaderRuntimeV1 {
        &self.selected_runtime
    }
    pub fn runtime(&self) -> &NeuronModelRuntimeTupleV1 {
        &self.runtime
    }

    pub fn request(&self, request_id: StableId) -> NeuronFeatureRequestV1 {
        NeuronFeatureRequestV1 {
            request_id,
            generation: self.sequence.identity().base.generation,
            model_id: self.runtime.model_id.clone(),
            encoder_digest: self.sequence.identity().base.encoder_digest,
            head_digest: self.runtime.weights_digest,
            weights_digest: self.runtime.weights_digest,
            input_digest: self.source_binding,
            feature_vector_q24: self.sequence.values_q24().to_vec(),
            expected_output_width: self.output_width(),
        }
    }

    /// Form the complete V2 plan from these exact held materials. This does not
    /// claim a grant. Historical reconstruction does not extend source expiry.
    pub fn freeze_plan(
        &self,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1> {
        if context.deadline_unix_ms > self.sequence.expires_at_ms() {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        let identity = &self.sequence.identity().base;
        let request = self.request(context.request_id.clone());
        let snapshot = NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: identity.principal_id.clone(),
                scope_digest: context.scope_digest,
                ndu_snapshot_digest: context.ndu_snapshot_digest,
                generation: identity.generation,
                authority_epoch: identity.authority_epoch,
                encoder_digest: identity.encoder_digest,
                tokenizer_digest: identity.tokenizer_digest,
                normalizer_digest: identity.normalizer_digest,
                source_digest: self.source_binding,
            },
            request.feature_vector_q24.clone(),
        )
        .map_err(|_| SequenceProviderErrorV1::InvalidPlan)?;
        NeuronFeaturePlanV2::freeze(
            context.worker_id.clone(),
            Arc::new(snapshot),
            context.deadline_unix_ms,
            context.reservation_id.clone(),
            request,
            self.runtime.clone(),
        )
        .map_err(|_| SequenceProviderErrorV1::InvalidPlan)
    }

    /// The host consumer entry reconstructs its plan from the held provider,
    /// preventing an independently assembled source/subject snapshot. Existing
    /// inference.control + FinalUse own admission and the sole signed claim.
    pub fn run_authorized(
        &self,
        dispatch: SequenceReaderDispatchV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, SequenceProviderErrorV1> {
        let plan = self.freeze_plan(dispatch.context)?;
        let mut backend = SequenceReaderBackend { provider: self };
        dispatch
            .worker
            .run_authorized_feature_v2(
                NeuronFeatureDispatchV2 {
                    control: dispatch.control,
                    plan: &plan,
                    signed: dispatch.signed,
                },
                &mut backend,
                dispatch.resources,
            )
            .map_err(SequenceProviderErrorV1::Control)
    }
}

struct SequenceReaderBackend<'a> {
    provider: &'a SequenceReaderProviderV1,
}

impl NeuronFeatureBackendV2 for SequenceReaderBackend<'_> {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        let provider = self.provider;
        if request != &provider.request(request.request_id.clone())
            || selected_runtime != &provider.runtime
        {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        let now = unix_ms().map_err(|_| NeuronMicrobatchErrorV1::ClockUnavailable)?;
        if now >= provider.sequence.expires_at_ms() {
            return Err(NeuronMicrobatchErrorV1::DeadlineExpired);
        }
        let began = Instant::now();
        let observed = evaluate_sequence_heads_v3(
            &SequenceReadFenceV3 {
                now_ms: now,
                expected_identity: provider.sequence.identity().clone(),
                expected_content_digest: provider.sequence.content_digest(),
                maximum_attention_pairs: provider.config.maximum_attention_pairs,
            },
            &provider.sequence,
            provider.head_bank.as_ref().map_or_else(
                || std::slice::from_ref(provider.artifact.head()),
                |bank| bank.heads.as_slice(),
            ),
        )
        .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        let rss = sample_process_rss().map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        Ok(NeuronFeatureObservedV2 {
            runtime: provider.runtime.clone(),
            observation: NeuronFeatureObservationV1 {
                encoder_digest: provider.sequence.identity().base.encoder_digest,
                head_digest: provider.runtime.weights_digest,
                drive_q24: observed.cells.iter().map(|cell| cell.score_q24).collect(),
                prediction_q24: vec![0; provider.output_width()],
                observed_memory_bytes: rss,
                // Known logical payload sum of the kernel's four per-row
                // scratch Vecs across all heads, not allocator overhead, all
                // temporary objects or peak RSS. Heads execute sequentially.
                transient_allocation_bytes: (4
                    * provider.sequence.shape().0
                    * provider.output_width()
                    * std::mem::size_of::<i64>())
                    as u64,
                // This synchronous provider has no internal waiting queue.
                queue_age_micros: 0,
                latency_micros: u64::try_from(began.elapsed().as_micros())
                    .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        })
    }
}

#[path = "cell_sequence_reader_v1.rs"]
mod cell_reader;
pub use cell_reader::CellSequenceReaderV1;
pub use cell_reader::CellSequenceReadoutV1;

#[cfg(test)]
#[path = "sequence_reader_provider_v1_tests.rs"]
mod tests;
