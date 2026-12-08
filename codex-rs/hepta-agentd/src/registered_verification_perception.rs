//! Closed predeclared inputs for fixed software verification. Feature-only
//! material never fabricates the legacy readout's probability or checkpoint.
use crate::{FrozenSoftwareFeatureBasisV1, FrozenSoftwareFeaturesV1, SemanticEncoderIdentityV1,
    SemanticPredictionResultV1 as Result, SoftwareInferenceRequestV1, SoftwarePredictionObservationV1};
use codex_hepta_types::Digest32;

pub(crate) enum RegisteredPerceptionContractV1 {
    Legacy { checkpoint: Digest32, encoder: SemanticEncoderIdentityV1 },
    Frozen { basis: FrozenSoftwareFeatureBasisV1, implementation: Vec<u8> },
}

/// Producer-owned complete observations. This closed variant is selected by
/// the host, never by an input descriptor or a substituted probability.
pub(crate) enum RegisteredProgramPerceptionV1 {
    Legacy(SoftwarePredictionObservationV1),
    Frozen(FrozenSoftwareFeaturesV1),
}
impl RegisteredProgramPerceptionV1 {
    pub(crate) fn require_plan(&self,plan:&crate::RegisteredVerificationPlanV1) -> Result<()> {
        match self { Self::Legacy(value)=>plan.require_prediction(value),Self::Frozen(value)=>plan.require_features(value) }
    }
    pub(crate) fn source_bytes(&self) -> &[u8] {
        match self { Self::Legacy(value)=>value.source_bytes(),Self::Frozen(value)=>value.source_bytes() }
    }
    pub(crate) fn source_digest(&self) -> Digest32 {
        match self { Self::Legacy(value)=>value.source_digest(),Self::Frozen(value)=>value.source_digest() }
    }
    pub(crate) fn candidate_evidence(&self,candidate:&str) -> Result<Digest32> {
        let evidence=match self {
            Self::Legacy(value)=>value.activations().iter().find(|a|a.candidate_id()==candidate).map(|a|a.evidence_digest()),
            Self::Frozen(value)=>value.activations().iter().find(|a|a.candidate_id()==candidate).map(|a|a.evidence_digest()),
        };
        evidence.ok_or_else(||"original registered candidate feature missing".into())
    }
}

impl RegisteredPerceptionContractV1 {
    pub(crate) fn require_prediction(&self, request: &SoftwareInferenceRequestV1, observed: &SoftwarePredictionObservationV1) -> Result<()> {
        let Self::Legacy { checkpoint, encoder } = self else {
            return Err("feature-only verification cannot consume a legacy trained prediction".into());
        };
        if observed.request().canonical_bytes()? != request.canonical_bytes()?
            || observed.checkpoint_digest() != *checkpoint || observed.encoder() != encoder {
            return Err("independent verification changed its original public semantic input".into());
        }
        Ok(())
    }
    pub(crate) fn require_features(&self, request: &SoftwareInferenceRequestV1, observed: &FrozenSoftwareFeaturesV1) -> Result<()> {
        let Self::Frozen { basis, implementation } = self else {
            return Err("legacy verification cannot substitute feature-only material".into());
        };
        if observed.request().canonical_bytes()? != request.canonical_bytes()?
            || observed.basis() != basis || observed.implementation_manifest() != implementation {
            return Err("feature-only verification changed its predeclared full basis, request or implementation".into());
        }
        Ok(())
    }
}
