//! Historical freeze attestation bound by the original writer to its actual
//! ledger prefix. This is not a fresh Evaluator operation or training grant.
use super::*;
use crate::{DatasetSnapshotReceiptV3,LedgerWriter,ProductionLedgerError};

#[derive(Debug,Eq,PartialEq)]
pub struct VerifiedRecordedDatasetFreezeV1 {
    original:VerifiedLearningEvidenceV1,
    receipt:DatasetSnapshotReceiptV3,
    ledger_binding:Digest32,
}
/// A current source projection borrowed from the actual writer. Its immutable
/// receipt was fully authenticated before this type could be constructed. Keep
/// the writer's host lock until the bounded consumer returns; this proves no
/// Replay, ModelUse, ModelUpdate or adoption permission.
pub struct RecordedDatasetCurrentCutV1<'a> {
    recorded:&'a VerifiedRecordedDatasetFreezeV1,
    writer:&'a LedgerWriter,
}
impl RecordedDatasetCurrentCutV1<'_> {
    /// Finish any intervening I/O with the host's newly read protected time.
    /// The borrowed writer excludes ledger/trust mutation; scheduled expiry
    /// and revocation still need this final check. No receipt bytes are hashed.
    pub fn recheck_current_time(&self,now:u64) -> Result<(),ProductionLedgerError> {
        if now<self.recorded.original.issued_at {return Err(SignedEvidenceError::ValidityWindow.into());}
        self.recorded.original.revalidate_owner_context(self.writer.verifier(),now)?;
        self.recorded.receipt.producer.validate(now).map_err(crate::DatasetReceiptError::from)?;
        Ok(())
    }
}
impl VerifiedRecordedDatasetFreezeV1 {
    pub(crate) fn authenticate(verifier:&LearningEvidenceVerifierV1,ledger_binding:Digest32,receipt:&DatasetSnapshotReceiptV3,
        evidence:&SignedLearningEvidenceV1,payload:&[u8],now:u64) -> Result<Self,SignedEvidenceError> {
        let original=verifier.verify(LearningEvidenceRoleV1::Evaluator,evidence,payload,evidence.issued_at)?;
        if original.principal()!=&receipt.producer || original.objective_digest()!=receipt.snapshot.objective_digest
            || now<evidence.issued_at { return Err(SignedEvidenceError::ContextMismatch); }
        original.revalidate_owner_context(verifier,now)?;
        Ok(Self {original,receipt:receipt.clone(),ledger_binding})
    }
    pub fn principal(&self) -> &AuthenticatedPrincipalV1 { self.original.principal() }
    pub fn controller_id(&self) -> &StableId { self.original.controller_id() }
    pub fn payload_digest(&self) -> Digest32 { self.original.payload_digest() }
    pub fn receipt(&self) -> &DatasetSnapshotReceiptV3 { &self.receipt }

    /// A current real writer is required each time. Original role/root/trust,
    /// current credentials and revocations, and actual Dataset corrections
    /// remain enforced; this does not reopen Replay or ModelUpdate rights.
    pub fn revalidate_current_owner(&self,writer:&LedgerWriter,now:u64) -> Result<(),ProductionLedgerError> {
        if now<self.original.issued_at { return Err(SignedEvidenceError::ValidityWindow.into()); }
        self.original.revalidate_owner_context(writer.verifier(),now)?;
        writer.require_recorded_dataset_owner_v1(self.ledger_binding,&self.receipt,now)
    }

    /// Reuse only this private, immutable receipt's already verified contents.
    /// Read the real active source projection, original binding and complete
    /// backend/witness frontier again. Even one unacknowledged event refuses
    /// numerical entry; the historical read API above remains unchanged.
    pub fn current_source_cut_v1<'a>(&'a self,writer:&'a LedgerWriter,now:u64)
        -> Result<RecordedDatasetCurrentCutV1<'a>,ProductionLedgerError> {
        let cut=RecordedDatasetCurrentCutV1 {recorded:self,writer};
        cut.recheck_current_time(now)?;
        writer.require_recorded_source_cut_v1(self.ledger_binding,&self.receipt)?;
        Ok(cut)
    }
}
