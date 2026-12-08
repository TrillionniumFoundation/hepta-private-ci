//! Past Observer attestation authenticity under the same current owner trust.
//! This is not VerifiedLearningEvidenceV1 and grants no new role operation,
//! Dataset eligibility, Replay, ModelUpdate, effect or adoption.
use super::*;

#[derive(Debug,Eq,PartialEq)]
pub struct VerifiedRecordedObserverV1 { original:VerifiedLearningEvidenceV1 }
impl VerifiedRecordedObserverV1 {
    pub fn principal(&self) -> &AuthenticatedPrincipalV1 { self.original.principal() }
    pub fn controller_id(&self) -> &StableId { self.original.controller_id() }
    pub fn payload_digest(&self) -> Digest32 { self.original.payload_digest() }
    /// Does not convert this historical attestation into a current signing or
    /// use capability. The caller still needs the exact original writer ACK,
    /// current Dataset correction/revocation cut, and live Memory permission.
    pub fn revalidate_current_owner(&self,verifier:&LearningEvidenceVerifierV1,now:u64) -> Result<(),SignedEvidenceError> {
        if now<self.original.issued_at { return Err(SignedEvidenceError::ValidityWindow); }
        self.original.revalidate_owner_context(verifier,now)
    }
}
impl LearningEvidenceVerifierV1 {
    /// Verify the original signed bytes at their original issued time, then
    /// check the real current root, unchanged trust, role, credential and
    /// scheduled revocation. Expired credential/root or changed trust refuse.
    /// A signature alone does not establish that an event was recorded: the
    /// consumer must separately join its exact original acknowledged ledger.
    pub fn verify_recorded_observer_v1(&self,evidence:&SignedLearningEvidenceV1,payload:&[u8],now:u64)
        -> Result<VerifiedRecordedObserverV1,SignedEvidenceError> {
        let original=self.verify(LearningEvidenceRoleV1::Observer,evidence,payload,evidence.issued_at)?;
        let value=VerifiedRecordedObserverV1 {original};
        value.revalidate_current_owner(self,now)?;
        Ok(value)
    }
}
