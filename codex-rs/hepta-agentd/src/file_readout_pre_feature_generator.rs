//! Exact pre-feature protocol custody. This signature records the frozen
//! research plan; it is never reused as a Decision, ModelUse or FinalUse grant.
use super::*;
use crate::research_learning_namespace::FrozenResearchReadoutDecisionPlanV1;

pub(crate) struct FileReadoutPreFeatureGeneratorV1 { custody:FileLearningCustodyV1 }
pub(crate) struct ReadoutPreFeatureSignatureAttemptV1 {
    pub(crate) original:SignedLearningEvidenceV1,
    pub(crate) original_archive:Result<()>,
    pub(crate) admission:Result<SignedReadoutPreFeaturePlanV1>,
    pub(crate) elapsed_nanos:u128,
}
pub(crate) struct SignedReadoutPreFeaturePlanV1 {
    custody:FileLearningCustodyV1,original:SignedLearningEvidenceV1,record:Vec<u8>,plan:Digest32,
}
/// Original authentication at the actual feature-call entry. Its private
/// construction does not turn this past check into a future current token.
pub(crate) struct OriginalReadoutPreFeatureEntryV1 { original:Vec<u8> }
impl OriginalReadoutPreFeatureEntryV1 {
    pub(crate) fn original_bytes(&self) -> &[u8] {&self.original}
    pub(crate) fn digest(&self) -> Digest32 {Digest32::of_bytes(&self.original)}
}

impl FileReadoutPreFeatureGeneratorV1 {
    pub(crate) fn open(config:FileLearningSignerConfigV1,learning:Arc<IntuitionPolicyLearningSink>,
        clock:Arc<HostAnchoredAuthorityClockV1>) -> Result<Self> {
        if !(1_000..=60_000).contains(&config.evidence_lifetime_ms) {
            return Err("bounded pre-feature Generator signature window required".into());
        }
        Ok(Self {custody:FileLearningCustodyV1::open(config,Role::Generator,learning,clock)?})
    }
    pub(crate) fn sign_plan(self,plan:&FrozenResearchReadoutDecisionPlanV1) -> Result<ReadoutPreFeatureSignatureAttemptV1> {
        let started=std::time::Instant::now();
        plan.require_signer_owner(&self.custody.learning,&self.custody.clock)?;
        let captured=self.custody.sign_captured(plan.original_bytes(),|writer| {
            plan.require_signer_writer(writer)?;Ok(())
        })?;
        let original=captured.original;
        // No outer ? after the key has signed: preserve the exact original
        // value even if its record, custody or current verification fails.
        let record=serde_json::to_vec(&wire::Record::original(&self.custody,&original));
        let original_archive=(|| -> Result<()> {
            let bytes=record.as_ref().map_err(|e|format!("original plan signature encoding failed: {e}"))?;
            plan.record_signature_return(bytes,&captured.current)
        })();
        let admission=(|| -> Result<_> {
            captured.current?;
            original_archive.as_ref().map_err(|e|format!("original pre-feature signature archive failed: {e}"))?;
            plan.require_signer_owner(&self.custody.learning,&self.custody.clock)?;
            Ok(SignedReadoutPreFeaturePlanV1 {custody:self.custody,original:original.clone(),
                record:record?,plan:plan.digest()})
        })();
        Ok(ReadoutPreFeatureSignatureAttemptV1 {original,original_archive,admission,elapsed_nanos:started.elapsed().as_nanos()})
    }
}
impl SignedReadoutPreFeaturePlanV1 {
    pub(crate) fn original_bytes(&self) -> &[u8] {&self.record}
    pub(crate) fn admit_feature(self,plan:&FrozenResearchReadoutDecisionPlanV1) -> Result<OriginalReadoutPreFeatureEntryV1> {
        plan.require_signer_owner(&self.custody.learning,&self.custody.clock)?;
        if self.plan!=plan.digest() {return Err("pre-feature signature belongs to another frozen plan".into());}
        self.custody.learning.try_with_writer(|writer| -> Result<_> {
            plan.require_signer_writer(writer)?;
            let now=self.custody.current(writer)?;
            let verified=writer.verifier().verify(LearningEvidenceRoleV1::Generator,&self.original,plan.original_bytes(),now)?;
            if verified.principal()!=&self.custody.principal || verified.controller_id()!=&self.custody.controller {
                return Err("pre-feature Generator differs from the actual enrolled signer".into());
            }
            Ok(OriginalReadoutPreFeatureEntryV1 {original:serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.research-readout.pre-feature-original-entry.v1","complete_plan_sha256":self.plan.to_string(),
                "original_signature_utf8":std::str::from_utf8(&self.record)?,"entry_original_unix_ms":now,
                "meaning":"actual Generator verification before the original feature invocation; historical fact only",
                "decision_authority":false,"model_use_authority":false,"final_use_authority":false
            }))?})
        })?
    }
}
