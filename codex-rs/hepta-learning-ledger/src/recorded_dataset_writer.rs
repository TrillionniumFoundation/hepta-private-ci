//! Read an original signed freeze as a past fact. Never reconstruct its source
//! prefix from a caller list: only this actual writer's canonical ledger is used.
use super::*;
use crate::{VerifiedRecordedDatasetFreezeV1,verify_dataset_snapshot_receipt_against_ledger_v3};

impl LedgerWriter {
    pub fn verify_recorded_dataset_freeze_v1(&self,receipt:&DatasetSnapshotReceiptV3,
        evidence:&SignedLearningEvidenceV1,now:u64) -> Result<VerifiedRecordedDatasetFreezeV1,ProductionLedgerError> {
        self.verifier().require_current(now)?;
        self.require_recorded_dataset_owner_v1(self.backend.binding(),receipt,now)?;
        let current=self.backend.core()?.records();
        let last=current.iter().position(|record|record.chain_digest==receipt.snapshot.ledger_head_digest)
            .ok_or(ProductionLedgerError::Binding("original Dataset prefix absent from current writer"))?;
        let prefix=LedgerSnapshot {records:current[..=last].to_vec(),head_digest:receipt.snapshot.ledger_head_digest};
        verify_dataset_snapshot_receipt_against_ledger_v3(receipt,&prefix,now)?;
        let plan=DatasetFreezePlanV2 {snapshot_id:receipt.snapshot.snapshot_id.clone(),objective_digest:receipt.snapshot.objective_digest,
            inclusion_policy_digest:receipt.inclusion_policy_digest};
        let payload=dataset_freeze_signing_payload_v2(&prefix,&plan)?;
        let recorded=VerifiedRecordedDatasetFreezeV1::authenticate(self.verifier(),self.backend.binding(),receipt,evidence,&payload,now)?;
        recorded.revalidate_current_owner(self,now)?;
        Ok(recorded)
    }

    pub(crate) fn require_recorded_dataset_owner_v1(&self,binding:Digest32,receipt:&DatasetSnapshotReceiptV3,now:u64)
        -> Result<(),ProductionLedgerError> {
        if self.backend.binding()!=binding { return Err(ProductionLedgerError::Binding("recorded Dataset original writer differs")); }
        self.revalidate_dataset_snapshot(receipt,now)?;
        self.recorded_dataset_projection_v1(receipt).map(|_|())
    }

    pub(crate) fn require_recorded_source_cut_v1(&self,binding:Digest32,receipt:&DatasetSnapshotReceiptV3)
        -> Result<(),ProductionLedgerError> {
        if self.backend.binding()!=binding { return Err(ProductionLedgerError::Binding("recorded Dataset original writer differs")); }
        let ledger=self.backend.core()?;
        for digest in &receipt.snapshot.source_record_digests {
            if ledger.active_record_by_digest(digest)?.is_none() {
                return Err(ProductionLedgerError::Binding("dataset source revoked, corrected or unavailable"));
            }
        }
        if self.recorded_dataset_projection_v1(receipt)?!=0 {return Err(ProductionLedgerError::WitnessLag);}
        Ok(())
    }

    fn recorded_dataset_projection_v1(&self,receipt:&DatasetSnapshotReceiptV3) -> Result<u64,ProductionLedgerError> {
        let current=self.backend.core()?.records();let witness=self.witness.frontier()?;
        let lag=validate_witness_state(current,self.backend.frontier()?,witness)?;
        let last=current.iter().find(|record|record.chain_digest==receipt.snapshot.ledger_head_digest)
            .ok_or(ProductionLedgerError::Binding("recorded Dataset prefix disappeared"))?;
        if last.sequence.get()>witness.anchor.sequence { return Err(ProductionLedgerError::WitnessLag); }
        Ok(lag)
    }
}
