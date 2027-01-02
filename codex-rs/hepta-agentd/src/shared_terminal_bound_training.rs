//! Signed source relations for the existing fixed terminal profile.
//! These attestations retain the original production Decision support unchanged.

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_terminal_cell_from_owner_v1;
use codex_hepta_bellman_operator::freeze_terminal_cell_from_owner_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;

use super::AgentdSharedReplayHostV1;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::verify_decision_replay_bindings_v1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) enum SharedTerminalSourceRelationV1 {
    LegacyDirect,
    GeneratorAttested {
        bindings: Vec<SignedDecisionReplayBindingV1>,
        digest: Digest32,
    },
}

impl SharedTerminalSourceRelationV1 {
    pub(super) fn revalidate(
        &self,
        source: &SharedExperienceUseV1,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        match self {
            Self::LegacyDirect => Ok(()),
            Self::GeneratorAttested { bindings, digest } => {
                let records = ledger.read_dataset_records(dataset, now)?;
                let current = verify_decision_replay_bindings_v1(
                    source,
                    source.consumer(),
                    dataset,
                    &records,
                    ledger.verifier(),
                    bindings,
                    now,
                )?;
                if current != *digest {
                    return Err(SharedTerminalCellError::Binding("source relation changed"));
                }
                Ok(())
            }
        }
    }

    pub(super) fn bind_replay_use(&self, replay: Digest32) -> Digest32 {
        match self {
            Self::LegacyDirect => replay,
            Self::GeneratorAttested { digest, .. } => {
                let mut bytes = b"hepta.shared-terminal.source-use.v2\0".to_vec();
                bytes.extend_from_slice(replay.as_array());
                bytes.extend_from_slice(digest.as_array());
                Digest32::of_bytes(&bytes)
            }
        }
    }
}

impl SharedTerminalCandidateV1 {
    pub(super) fn from_artifact(
        artifact: TabularOperatorArtifactV1,
        dataset: &DatasetSnapshotReceiptV3,
        source: SharedExperienceUseV1,
        source_relation: SharedTerminalSourceRelationV1,
        training_samples: usize,
    ) -> Result<Self, SharedTerminalCellError> {
        let bytes = encode_tabular_payload_v1(&artifact)
            .map_err(|_| SharedTerminalCellError::Binding("artifact encoding"))?;
        Ok(Self {
            artifact,
            dataset: dataset.clone(),
            source,
            source_relation,
            retrieval_dataset: None,
            retrieval_training_profile: None,
            payload_digest: Digest32::of_bytes(&bytes),
            payload_bytes: bytes.len() as u64,
            training_samples,
        })
    }
}

impl AgentdSharedReplayHostV1 {
    /// Train from separately attested production Decisions. The caller supplies
    /// signatures from their original Generator; this host owns no signing key.
    pub async fn train_bound(
        &self,
        policy_id: &Sha256Digest,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: TerminalCellProfileV1,
        bindings: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        let source = self.read_source(policy_id).await?;
        let candidate =
            Self::fit_bound_from_source(source, ledger, dataset, profile, bindings, now)?;
        self.revalidate(&candidate, ledger, now).await?;
        Ok(candidate)
    }

    pub(crate) fn fit_bound_from_source(
        source: SharedExperienceUseV1,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: TerminalCellProfileV1,
        bindings: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        // Bound and validate the actual profile before materializing owner records.
        let frozen = freeze_terminal_cell_from_owner_v1(ledger, dataset, profile, now)?;
        let records = ledger.read_dataset_records(dataset, now)?;
        let digest = verify_decision_replay_bindings_v1(
            &source,
            source.consumer(),
            dataset,
            &records,
            ledger.verifier(),
            &bindings,
            now,
        )?;
        let training_samples = frozen.sample_count();
        let artifact = fit_terminal_cell_from_owner_v1(ledger, frozen, now)?;
        SharedTerminalCandidateV1::from_artifact(
            artifact,
            dataset,
            source,
            SharedTerminalSourceRelationV1::GeneratorAttested { bindings, digest },
            training_samples,
        )
    }

    pub(crate) fn fit_supported_bound_from_source(
        source: SharedExperienceUseV1,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: codex_hepta_bellman_operator::TerminalSupportedCellProfileV1,
        bindings: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        // Bound and validate the actual profile before materializing owner records.
        let frozen = codex_hepta_bellman_operator::freeze_supported_terminal_cells_from_owner_v1(
            ledger, dataset, profile, now,
        )?;
        let records = ledger.read_dataset_records(dataset, now)?;
        let digest = verify_decision_replay_bindings_v1(
            &source,
            source.consumer(),
            dataset,
            &records,
            ledger.verifier(),
            &bindings,
            now,
        )?;
        let training_samples = frozen.sample_count();
        let artifact = fit_terminal_cell_from_owner_v1(ledger, frozen, now)?;
        SharedTerminalCandidateV1::from_artifact(
            artifact,
            dataset,
            source,
            SharedTerminalSourceRelationV1::GeneratorAttested { bindings, digest },
            training_samples,
        )
    }
}
