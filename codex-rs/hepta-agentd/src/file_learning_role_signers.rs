//! Concrete sealed-Outcome and exact native-Dataset snapshot roles.
use super::*;
use codex_hepta_learning_ledger::{DatasetFreezePlanV2, dataset_freeze_signing_payload_v2, outcome_signing_payload_v2};

pub struct FileRegisteredProgramObserverV1 { custody: FileLearningCustodyV1 }
impl FileRegisteredProgramObserverV1 {
    pub fn open(config:FileLearningSignerConfigV1, learning:Arc<IntuitionPolicyLearningSink>,clock:Arc<HostAnchoredAuthorityClockV1>) -> Result<Self> {
        Ok(Self { custody:FileLearningCustodyV1::open(config,Role::Observer,learning,clock)? })
    }
}
impl crate::RegisteredSoftwareObserverV1 for FileRegisteredProgramObserverV1 {
    fn principal(&self) -> AuthenticatedPrincipalV1 { self.custody.principal.clone() }
    fn sign_observed(&self,material:&crate::RegisteredSoftwareOutcomeSigningV1) -> Result<crate::RegisteredSoftwareOutcomeSignaturesV1> {
        if material.outcome().observer!=self.custody.principal || material.now()>self.custody.clock.now_unix_ms()? {
            return Err("sealed original Outcome belongs to another current Observer or future clock".into());
        }
        Ok(crate::RegisteredSoftwareOutcomeSignaturesV1 {
            outcome:self.custody.sign(&outcome_signing_payload_v2(material.outcome()),|_| Ok(()))?,
            relation:self.custody.sign(material.relation_payload(),|_| Ok(()))?,
        })
    }
}

/// One host-selected freeze plan. A raw caller payload must equal the actual
/// current ledger's freeze-signing payload for this exact plan.
pub struct FileSnapshotEvaluatorV1 { custody:FileLearningCustodyV1, plan:DatasetFreezePlanV2 }
impl FileSnapshotEvaluatorV1 {
    pub fn open(config:FileLearningSignerConfigV1, learning:Arc<IntuitionPolicyLearningSink>,clock:Arc<HostAnchoredAuthorityClockV1>,plan:DatasetFreezePlanV2) -> Result<Self> {
        learning.try_with_writer(|writer|dataset_freeze_signing_payload_v2(&writer.snapshot()?,&plan))??;
        Ok(Self { custody:FileLearningCustodyV1::open(config,Role::Evaluator,learning,clock)?,plan })
    }
}
impl crate::ObservedGoalErrorEvaluatorV1 for FileSnapshotEvaluatorV1 {
    fn sign_original_snapshot(&self,payload:&[u8],now:u64) -> Result<SignedLearningEvidenceV1> {
        if now>self.custody.clock.now_unix_ms()? { return Err("snapshot signer was given a future clock".into()); }
        self.custody.sign(payload,|writer| {
            if dataset_freeze_signing_payload_v2(&writer.snapshot()?,&self.plan)?!=payload {
                return Err("Evaluator refuses a payload outside its actual current freeze plan".into());
            }
            Ok(())
        })
    }
}
