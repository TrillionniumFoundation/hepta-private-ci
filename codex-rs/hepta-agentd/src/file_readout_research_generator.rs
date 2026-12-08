//! One exact learned-research Decision signature, with no qualified-selection
//! claim. The returned original still needs live-source admission and real
//! native ledger ACK; this module never dispatches a program or appends a row.
use super::*;
use crate::research_learning_namespace::ResearchReadoutDecisionMaterialV1;
use codex_hepta_learning_ledger::{ProductionDecisionV2,decision_signing_payload_v2};

pub(crate) struct FileReadoutResearchGeneratorV1 {
    custody:FileLearningCustodyV1,decision:ProductionDecisionV2,payload:Vec<u8>,semantic:Digest32,
}
pub(crate) struct CapturedResearchDecisionSignatureV1 {
    pub(crate) decision:ProductionDecisionV2,pub(crate) original:SignedLearningEvidenceV1,
    pub(crate) generator_current:Result<()>,pub(crate) original_archive:Result<()>,pub(crate) elapsed_nanos:u128,
}
impl FileReadoutResearchGeneratorV1 {
    pub(crate) fn open(config:FileLearningSignerConfigV1,learning:Arc<IntuitionPolicyLearningSink>,
        clock:Arc<HostAnchoredAuthorityClockV1>,material:&ResearchReadoutDecisionMaterialV1) -> Result<Self> {
        if !(1_000..=60_000).contains(&config.evidence_lifetime_ms) {return Err("bounded research Decision Generator required".into());}
        material.require_signer_owner(&learning,&clock)?;
        let custody=FileLearningCustodyV1::open(config,Role::Generator,learning,clock)?;
        let decision=material.expected_decision(&custody.principal)?;
        let payload=decision_signing_payload_v2(&decision)?;
        Ok(Self {custody,decision,payload,semantic:material.semantic_digest()})
    }
    /// Diagnostic signature capture only. In particular, a current Generator
    /// check is not a replacement for the actual Memory/Dataset/ModelUse gate.
    pub(crate) fn capture_unadmitted(&self,material:&ResearchReadoutDecisionMaterialV1) -> Result<CapturedResearchDecisionSignatureV1> {
        let started=std::time::Instant::now();
        material.require_signer_owner(&self.custody.learning,&self.custody.clock)?;
        if self.semantic!=material.semantic_digest() || self.decision!=material.expected_decision(&self.custody.principal)? {
            return Err("research Generator refuses different selected action, mass, source or complete support".into());
        }
        let captured=self.custody.sign_captured(&self.payload,|writer|material.require_signer_writer(writer))?;
        let original=captured.original;
        let original_archive=(|| -> Result<()> {
            let record=serde_json::to_vec(&wire::Record::original(&self.custody,&original))?;
            material.record_generator_return(&self.payload,&record,&captured.current)
        })();
        Ok(CapturedResearchDecisionSignatureV1 {decision:self.decision.clone(),original,
            generator_current:captured.current,original_archive,elapsed_nanos:started.elapsed().as_nanos()})
    }
}
