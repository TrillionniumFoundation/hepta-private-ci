//! Narrow original-ms selector custody. Only an opaque fully evaluated V4
//! preparation can be signed; a request/hash or ranking proposal cannot enter.
use super::*;
use codex_hepta_intelligence_eval::{PreparedSelfEvolutionSelectionUnixMillisV2,VerifiedSelfEvolutionSelectionUnixMillisV2,
    UnixMillisecondsV1,admit_self_evolution_selection_v2_unix_millis,selection_signing_payload_v1};
use codex_hepta_learning_ledger::{DatasetSnapshotReceiptV3,verify_dataset_snapshot_receipt_against_ledger_v3};

pub struct FileSelfEvolutionSelectorV2 {custody:FileLearningCustodyV1}
pub struct FileSelfEvolutionSelectionAttemptV2 {
    /// Preserve the actual original signature even if a later current gate
    /// rejects admission. The journal never re-signs it with a later lifetime.
    pub original:SignedLearningEvidenceV1,
    pub admission:Result<VerifiedSelfEvolutionSelectionUnixMillisV2>,
}

impl FileSelfEvolutionSelectorV2 {
    pub fn open(config:FileLearningSignerConfigV1,learning:Arc<IntuitionPolicyLearningSink>,
        clock:Arc<HostAnchoredAuthorityClockV1>) -> Result<Self> {
        Ok(Self {custody:FileLearningCustodyV1::open(config,Role::Selector,learning,clock)?})
    }

    /// The supplied Dataset is the independent evaluation Dataset, not the
    /// model's training Dataset. Recheck its exact projection in this actual
    /// writer immediately before signing and again at token admission. Source
    /// Memory, Artifact selection, ModelUse and final effects remain separate.
    pub fn select(&self,prepared:PreparedSelfEvolutionSelectionUnixMillisV2,dataset:&DatasetSnapshotReceiptV3)
        -> Result<FileSelfEvolutionSelectionAttemptV2> {
        let payload=selection_signing_payload_v1(prepared.receipt())?;
        let captured=self.custody.sign_captured(&payload,|writer|self.require(&prepared,dataset,writer).map(|_|()))?;
        let original=captured.original;
        // Nothing after actual signing uses `?` at the outer level: a root,
        // Dataset or role failure must not erase the original signed receipt.
        let admission=(|| -> Result<_> {
            captured.current?;
            self.custody.learning.try_with_writer(|writer| -> Result<_> {
                let now=self.require(&prepared,dataset,writer)?;
                let selected=admit_self_evolution_selection_v2_unix_millis(prepared,&original,writer.verifier(),UnixMillisecondsV1(now))?;
                selected.revalidate_current(writer.verifier(),UnixMillisecondsV1(self.custody.current(writer)?))?;
                Ok(selected)
            })?
        })();
        Ok(FileSelfEvolutionSelectionAttemptV2 {original,admission})
    }

    fn require(&self,prepared:&PreparedSelfEvolutionSelectionUnixMillisV2,dataset:&DatasetSnapshotReceiptV3,writer:&LedgerWriter) -> Result<u64> {
        let now=self.custody.current(writer)?;
        prepared.revalidate_current(writer.verifier(),UnixMillisecondsV1(now))?;
        let receipt=prepared.receipt();
        if receipt.dataset_digest!=dataset.snapshot.dataset_digest || receipt.ledger_head_digest!=dataset.snapshot.ledger_head_digest
            || receipt.objective_digest!=dataset.snapshot.objective_digest {
            return Err("selector requires the exact independently evaluated Dataset and owner head".into());
        }
        verify_dataset_snapshot_receipt_against_ledger_v3(dataset,&writer.snapshot()?,now)?;
        // The writer lock fixes the ledger projection, not elapsed time.
        // Refresh protected authority time after its full replay/hash work.
        let after=self.custody.current(writer)?;
        dataset.producer.validate(after)?;
        prepared.revalidate_current(writer.verifier(),UnixMillisecondsV1(after))?;
        Ok(after)
    }
}

#[cfg(test)]
#[path="file_self_evolution_selector_tests.rs"]
mod tests;
