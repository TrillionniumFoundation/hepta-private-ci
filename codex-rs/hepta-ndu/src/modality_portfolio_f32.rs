//! F32 Encoder returns entering the original MP1 joint-choice owner.
//!
//! Canonical tensors/latent blocks/output bytes use text, image, audio, video.
//! The unchanged owner/wire order is text, audio, image, video. This adapter
//! makes that permutation explicit; it neither invents a joint law nor decodes.

use std::error::Error;
use std::fmt;

use codex_hepta_neuron::MultimodalF32BindingV1;
use codex_hepta_neuron::MultimodalF32Error;
use codex_hepta_neuron::MultimodalF32RequestV1;
use codex_hepta_neuron::MultimodalStemProjectionV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PolicyV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;
use crate::modality_portfolio_protocol::choose_joint_from_encoder_v1;

pub const PORTFOLIO_F32_MODALITIES_V1: [&str; 4] = ["text", "image", "audio", "video"];
const OWNER_TO_CANONICAL: [usize; 4] = [0, 2, 1, 3];
const MAX_OUTPUT_BYTES: usize = 1 << 20;

/// Caller-admitted upper bound for the supplied driver's one forward.
/// This declaration needs an external model/cost contract; it is not a meter.
/// Conversion, hashing, allocation and joint-table CPU need their own budget.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct F32PortfolioCostAdmissionV1 {
    pub encoder_macs_upper_bound: u64,
    pub cost_contract_digest: Digest32,
}

/// The driver must agree on the ordered stem and output block semantics.
/// Shape/digest checks cannot establish learned compatibility.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32PortfolioLayoutV1 {
    encoder_digest: Digest32,
    generation: Generation,
    stem_digest: Digest32,
    input_binding_digest: Digest32,
    widths: [usize; 4],
    digest: Digest32,
}

impl F32PortfolioLayoutV1 {
    pub fn new(
        stem: &MultimodalStemProjectionV1,
        binding: &MultimodalF32BindingV1,
        encoder_digest: Digest32,
        widths: [usize; 4],
        admission: F32PortfolioCostAdmissionV1,
    ) -> Result<Self, F32PortfolioError> {
        if stem.projectors().len() != 4
            || stem
                .projectors()
                .iter()
                .zip(PORTFOLIO_F32_MODALITIES_V1)
                .any(|(p, name)| p.modality_id().as_str() != name)
        {
            return Err(F32PortfolioError::Layout("canonical stem order"));
        }
        let width = widths
            .iter()
            .try_fold(/*init*/ 0_usize, |sum, n| sum.checked_add(*n));
        if widths.contains(&0) || width.is_none_or(|n| n > 4_096) {
            return Err(F32PortfolioError::Layout("output widths"));
        }
        let macs = stem
            .projectors()
            .iter()
            .try_fold(admission.encoder_macs_upper_bound, |sum, p| {
                sum.checked_add(p.weights_q24().len() as u64)
            });
        if encoder_digest.is_zero()
            || admission.cost_contract_digest.is_zero()
            || macs.is_none_or(|n| n > 3_584)
        {
            return Err(F32PortfolioError::Layout(
                "registered initialization MAC bound",
            ));
        }
        let mut bytes = b"hepta.mp1.f32-layout.v1\0".to_vec();
        bytes.extend_from_slice(stem.manifest_digest().as_array());
        bytes.extend_from_slice(encoder_digest.as_array());
        bytes.extend_from_slice(binding.binding_digest().as_array());
        bytes.extend_from_slice(admission.cost_contract_digest.as_array());
        bytes.extend_from_slice(&admission.encoder_macs_upper_bound.to_be_bytes());
        for n in widths {
            bytes.extend_from_slice(&(n as u64).to_be_bytes());
        }
        Ok(Self {
            encoder_digest,
            generation: stem.generation(),
            stem_digest: stem.manifest_digest(),
            input_binding_digest: binding.binding_digest(),
            widths,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    fn encode<D: SharedEncoderDriver>(
        &self,
        owner: &mut SharedEncoderOwnerV1<D>,
        input: F32PortfolioInputV1<'_>,
    ) -> Result<[F32PortfolioLatentV1; 4], F32PortfolioError> {
        if self.encoder_digest != owner.encoder_digest()
            || self.generation != owner.generation()
            || self.stem_digest != input.stem.manifest_digest()
            || self.input_binding_digest != input.binding.binding_digest()
        {
            return Err(F32PortfolioError::Layout("encoder/stem binding"));
        }
        let cells = PORTFOLIO_F32_MODALITIES_V1
            .into_iter()
            .map(StableId::new)
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| F32PortfolioError::Layout("canonical cell ids"))?;
        let returned = input
            .binding
            .encode_for_cells(owner, input.request_id, input.stem, &input.request, &cells)
            .map_err(F32PortfolioError::Input)?;
        let features = returned.batch().features().feature_vector_q24();
        if features.len() != self.widths.iter().sum::<usize>() {
            // A genuine driver call already happened; no automatic retry.
            return Err(F32PortfolioError::Layout("returned output width"));
        }
        let mut offset = 0;
        Ok(std::array::from_fn(|slot| {
            let values_q24 = features[offset..offset + self.widths[slot]].to_vec();
            offset += self.widths[slot];
            let mut bytes = b"hepta.mp1.f32-latent.v1\0".to_vec();
            bytes.extend_from_slice(self.digest.as_array());
            bytes.extend_from_slice(returned.binding_digest().as_array());
            bytes.push(slot as u8);
            for value in &values_q24 {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
            F32PortfolioLatentV1 {
                values_q24,
                digest: Digest32::of_bytes(&bytes),
                encoder_binding_digest: returned.binding_digest(),
            }
        }))
    }
}

/// Named source tensors; no manually supplied latent or output digest.
pub struct F32PortfolioInputV1<'a> {
    pub binding: &'a MultimodalF32BindingV1,
    pub stem: &'a MultimodalStemProjectionV1,
    pub request_id: StableId,
    pub request: MultimodalF32RequestV1<'a>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32PortfolioParametersV1 {
    pub session_id: u64,
    pub q_index: u32,
    pub q_digest: Digest32,
    pub policy: PolicyV1,
}

/// A slice of one actual validated shared-Encoder return.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32PortfolioLatentV1 {
    values_q24: Vec<i64>,
    digest: Digest32,
    encoder_binding_digest: Digest32,
}

impl F32PortfolioLatentV1 {
    pub fn values_q24(&self) -> &[i64] {
        &self.values_q24
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn encoder_binding_digest(&self) -> Digest32 {
        self.encoder_binding_digest
    }
}

/// One fixed MP1 profile, initialized only from the concrete supplied Encoder.
/// Initialization/refinement errors after driver entry do not imply zero work.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32PortfolioSessionV1 {
    owner: SessionV1,
    layout: F32PortfolioLayoutV1,
    latents: [F32PortfolioLatentV1; 4],
}

impl F32PortfolioSessionV1 {
    pub fn encode_and_initialize<D: SharedEncoderDriver>(
        parameters: F32PortfolioParametersV1,
        layout: F32PortfolioLayoutV1,
        encoder: &mut SharedEncoderOwnerV1<D>,
        input: F32PortfolioInputV1<'_>,
    ) -> Result<Self, F32PortfolioError> {
        if parameters.session_id == 0
            || parameters.q_index >= 8
            || parameters.q_digest.is_zero()
            || matches!(&parameters.policy, PolicyV1::Committed(p) if p.len() > 2)
        {
            return Err(F32PortfolioError::Owner(
                PortfolioError::InvalidConfiguration,
            ));
        }
        let latents = layout.encode(encoder, input)?;
        let owner = SessionV1::new(ConfigV1 {
            session_id: parameters.session_id,
            q_index: parameters.q_index,
            q_digest: parameters.q_digest,
            budget_macs: 351_232,
            init_macs: 3_584,
            max_refinements: 2,
            decoder_macs: [6_656, 69_632, 53_248, 200_704],
            refine_macs: [8_704; 4],
            latent_digests: OWNER_TO_CANONICAL.map(|i| latents[i].digest),
            policy: parameters.policy,
        })
        .map_err(F32PortfolioError::Owner)?;
        Ok(Self {
            owner,
            layout,
            latents,
        })
    }

    /// Snapshot arrays retain the original owner order: text/audio/image/video.
    pub fn snapshot(&self) -> SnapshotV1 {
        self.owner.snapshot()
    }

    /// Latents always use the declared canonical text/image/audio/video order.
    /// After a refinement they can originate in different Encoder invocations.
    pub fn latents(&self) -> &[F32PortfolioLatentV1; 4] {
        &self.latents
    }

    /// The suffix is the existing eta/target/continuations/joint-samples wire.
    /// It must describe an externally admitted complete joint law for this
    /// snapshot. Tensor values do not establish that law. Original evaluator,
    /// 4 KiB limit, table control, MAC charge and pending state are preserved.
    pub fn choose_joint(
        &mut self,
        expected: SnapshotV1,
        law_suffix: &str,
    ) -> Result<String, F32PortfolioError> {
        if expected != self.snapshot() {
            return Err(F32PortfolioError::Owner(PortfolioError::SnapshotMismatch));
        }
        if law_suffix.contains(['\n', '\r']) || law_suffix.len() > 4_096 {
            return Err(F32PortfolioError::Layout("joint wire bound"));
        }
        let mut wire = format!(
            "MP1\tJOINT_CHOOSE_V1\t{}\t{}\t{}",
            expected.session_id, expected.version, expected.remaining_macs,
        );
        for count in expected.counts {
            wire.push_str(&format!("\t{count}"));
        }
        for digest in expected.latent_digests {
            wire.push_str(&format!("\t{digest}"));
        }
        wire.push('\t');
        wire.push_str(law_suffix);
        if wire.len() > 4_096 {
            return Err(F32PortfolioError::Layout("joint wire bound"));
        }
        choose_joint_from_encoder_v1(&mut self.owner, &wire.split('\t').collect::<Vec<_>>())
            .map_err(F32PortfolioError::Joint)
    }

    /// Explicit Riccati profile, separate from the fixed-eta joint-law wire.
    /// Caller-owned clock/terminal-cost records must describe this exact snapshot.
    /// A projected completion ledger does not acknowledge physical completion.
    pub fn choose_riccati_common_clock(
        &mut self,
        expected: SnapshotV1,
        table: &crate::RiccatiActionTableV1,
    ) -> Result<crate::RiccatiChoiceReceiptV1, crate::RiccatiChoiceErrorV1> {
        crate::modality_portfolio_riccati::choose_riccati_common_clock_v1(
            &mut self.owner,
            expected,
            table,
        )
    }

    /// Complete counted-law alternative; errors retain the caller's work prefix.
    /// This data-only surface does not settle fees or advance a physical clock.
    pub fn choose_counted_riccati(
        &mut self,
        expected: SnapshotV1,
        model: &codex_hepta_bellman_operator::JointWorldModelV1,
        action_map: &crate::CountedPortfolioActionMapV1,
        table: &crate::CountedPortfolioTableV1,
        control: &codex_hepta_bellman_operator::WorkControlV1,
        work: &mut crate::CountedPortfolioWorkV1,
    ) -> Result<crate::CountedPortfolioChoiceV1, crate::CountedPortfolioErrorV1> {
        crate::modality_portfolio_counted::choose_counted_portfolio_v1(
            &mut self.owner,
            expected,
            model,
            action_map,
            table,
            control,
            work,
        )
    }

    pub(crate) fn choose_counted_riccati_metered(
        &mut self,
        expected: SnapshotV1,
        model: &codex_hepta_bellman_operator::JointWorldModelV1,
        action_map: &crate::CountedPortfolioActionMapV1,
        table: &crate::CountedPortfolioTableV1,
        meter: &mut dyn crate::episode_work_meter::WorkMeter,
        work: &mut crate::CountedPortfolioWorkV1,
    ) -> Result<crate::CountedPortfolioChoiceV1, crate::CountedPortfolioErrorV1> {
        crate::modality_portfolio_counted::choose_counted_portfolio_metered_v1(
            &mut self.owner,
            expected,
            model,
            action_map,
            table,
            meter,
            work,
        )
    }

    /// Run one admitted forward only while the original owner awaits refinement.
    /// Commit just the selected block; keep the other three values/provenance.
    /// A failed call keeps the paid pending state and requires explicit recovery.
    pub fn refine_from_f32<D: SharedEncoderDriver>(
        &mut self,
        expected: SnapshotV1,
        encoder: &mut SharedEncoderOwnerV1<D>,
        input: F32PortfolioInputV1<'_>,
    ) -> Result<(), F32PortfolioError> {
        if expected != self.snapshot() {
            return Err(F32PortfolioError::Owner(PortfolioError::SnapshotMismatch));
        }
        let PhaseV1::AwaitRefinement(modality) = expected.phase else {
            return Err(F32PortfolioError::Owner(PortfolioError::PendingExecution));
        };
        let returned = self.layout.encode(encoder, input)?;
        let slot = OWNER_TO_CANONICAL[modality as usize];
        let mut hashes = expected.latent_digests;
        hashes[modality as usize] = returned[slot].digest;
        self.owner
            .confirm_refinement(expected.session_id, expected.version, modality, hashes)
            .map_err(F32PortfolioError::Owner)?;
        self.latents[slot] = returned[slot].clone();
        Ok(())
    }

    /// Acknowledge four already-produced byte artifacts, canonical order.
    /// This does not execute/authenticate a decoder or establish its semantics.
    /// The caller must bind actual decoder outputs and the original cost law.
    pub fn confirm_output_bytes(
        &mut self,
        expected: SnapshotV1,
        outputs: [&[u8]; 4],
    ) -> Result<(), F32PortfolioError> {
        if expected != self.snapshot() {
            return Err(F32PortfolioError::Owner(PortfolioError::SnapshotMismatch));
        }
        if outputs.iter().any(|bytes| bytes.len() > MAX_OUTPUT_BYTES) {
            return Err(F32PortfolioError::Layout("output byte bound"));
        }
        if expected.phase != PhaseV1::AwaitOutputs {
            return Err(F32PortfolioError::Owner(PortfolioError::PendingExecution));
        }
        let hashes = OWNER_TO_CANONICAL.map(|i| Digest32::of_bytes(outputs[i]));
        self.owner
            .confirm_emission(
                expected.session_id,
                expected.version,
                expected.joint_digest(),
                hashes,
            )
            .map_err(F32PortfolioError::Owner)
    }

    /// Original owner order, distinct from canonical output argument order.
    pub fn output_digests(&self) -> Option<[Digest32; 4]> {
        self.owner.output_digests()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum F32PortfolioError {
    Layout(&'static str),
    Input(MultimodalF32Error),
    Owner(PortfolioError),
    Joint(String),
}

impl fmt::Display for F32PortfolioError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for F32PortfolioError {}

#[cfg(test)]
#[path = "modality_portfolio_f32_tests.rs"]
mod tests;
