//! Current selection trust and dataset custody from the original shared writer.
use std::sync::Arc;
use std::time::SystemTime;

use codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_against_ledger_v3;

use super::codec::Claim;
use super::descriptor::TrustClaims;
use super::descriptor::pinned_bytes;
use crate::CurrentCognitiveSelectionTrust;
use crate::IntuitionPolicyLearningSink;

pub(super) struct OriginalSelectionCurrent {
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub trust: TrustClaims,
    pub dataset: DatasetSnapshotReceiptV3,
}

pub(super) fn clock() -> Result<SelfEvolutionSelectionClockV1, String> {
    SelfEvolutionSelectionClockV1::from_system_time(SystemTime::now())
        .map_err(|error| error.to_string())
}

impl CurrentCognitiveSelectionTrust for OriginalSelectionCurrent {
    fn current(&self) -> Result<ActivatedLearningTrustV1, String> {
        let bytes = pinned_bytes(
            &self.trust.distribution.path,
            self.trust.distribution.digest,
        )
        .map_err(|error| error.to_string())?;
        let claim = super::json::parse(&bytes).map_err(|error| error.to_string())?;
        let distribution =
            SignedLearningTrustDistributionV1::read(&claim).map_err(|error| error.to_string())?;
        if distribution.distribution.generation < self.trust.minimum_generation {
            return Err("selected startup trust generation regressed".into());
        }
        // The synchronous guard never escapes to asynchronous I/O. The current
        // snapshot is read from this owner's original ledger and witness files.
        self.learning
            .with_writer(|writer| -> Result<(), String> {
                let snapshot = writer
                    .read_current_durable_snapshot()
                    .map_err(|error| error.to_string())?;
                let now = clock()?;
                writer
                    .revalidate_dataset_snapshot(&self.dataset, now.ledger_unix_millis())
                    .map_err(|error| error.to_string())?;
                verify_dataset_snapshot_receipt_against_ledger_v3(
                    &self.dataset,
                    &snapshot,
                    now.ledger_unix_millis(),
                )
                .map_err(|error| error.to_string())
            })
            .map_err(|error| error.to_string())??;
        // The native producer's signed fields retain milliseconds. Selection,
        // evaluator and Observer evidence retain their original microseconds.
        activate_learning_trust(
            &self.trust.root,
            distribution,
            None,
            clock()?.evidence_unix_micros(),
        )
        .map_err(|error| error.to_string())
    }
}
