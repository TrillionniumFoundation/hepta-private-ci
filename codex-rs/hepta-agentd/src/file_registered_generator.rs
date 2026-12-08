//! Concrete one-plan Generator. It signs only the complete fixed decision
//! computed from an actual typed feature source and its predeclared task.
use super::*;
use crate::{FrozenSoftwareFeaturesV1,RegisteredVerificationPlanV1,RegisteredVerificationGeneratorV1};
use codex_hepta_learning_ledger::{ProductionDecisionV2,decision_signing_payload_v2};

pub struct FileRegisteredVerificationGeneratorV1 {
    custody:FileLearningCustodyV1,
    expected_payload:Vec<u8>,
    original:std::sync::Mutex<Option<SignedLearningEvidenceV1>>,
}
impl FileRegisteredVerificationGeneratorV1 {
    pub fn open(config:FileLearningSignerConfigV1,learning:Arc<IntuitionPolicyLearningSink>,clock:Arc<HostAnchoredAuthorityClockV1>,
        plan:Arc<RegisteredVerificationPlanV1>,features:&FrozenSoftwareFeaturesV1) -> Result<Self> {
        plan.require_features(features)?;
        learning.try_with_writer(|writer| -> Result<()> {
            if writer.verifier().objective_digest()!=plan.intent.objective {
                return Err("fixed Generator plan belongs to another actually enrolled objective".into());
            }
            Ok(())
        })??;
        let custody=FileLearningCustodyV1::open(config,Role::Generator,learning,clock)?;
        let decision=crate::registered_fixed_decision::original_fixed_decision(&plan,features.source_digest(),&custody.principal)?;
        Ok(Self {custody,expected_payload:decision_signing_payload_v2(&decision)?,original:std::sync::Mutex::new(None)})
    }
    /// Original value produced by this concrete signer, not a cached grant or
    /// CURRENT proof. The effect issuer re-verifies it against the real writer.
    pub(crate) fn original_evidence(&self) -> Result<SignedLearningEvidenceV1> {
        self.custody.journal.current()?;
        self.original.lock().map_err(|_|"original Generator receipt lock poisoned")?.clone()
            .ok_or_else(||"this Generator has not produced its original Decision signature".into())
    }
}
impl RegisteredVerificationGeneratorV1 for FileRegisteredVerificationGeneratorV1 {
    fn principal(&self) -> AuthenticatedPrincipalV1 { self.custody.principal.clone() }
    fn sign_decision(&self,decision:&ProductionDecisionV2,now:u64) -> Result<SignedLearningEvidenceV1> {
        let payload=decision_signing_payload_v2(decision)?;
        if now>self.custody.clock.now_unix_ms()? || payload!=self.expected_payload {
            return Err("Generator refuses a different decision or a future authority time".into());
        }
        let value=self.custody.sign(&payload,|_|Ok(()))?;
        let mut retained=self.original.lock().map_err(|_|"original Generator receipt lock poisoned")?;
        if retained.as_ref().is_some_and(|original|original!=&value) {
            return Err("Generator original signature changed; reconcile only".into());
        }
        *retained=Some(value.clone()); Ok(value)
    }
}
