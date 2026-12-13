//! Signed source relations for the existing fixed terminal profile.
//! These attestations retain the original production Decision support unchanged.

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::TerminalSourcePrefixV4;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_terminal_cell_from_owner_v1;
use codex_hepta_bellman_operator::freeze_executable_terminal_cell_from_owner_v4;
use codex_hepta_bellman_operator::freeze_terminal_cell_from_owner_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;

use super::AgentdSharedReplayHostV1;
use super::ReplayLayout;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::verify_decision_replay_bindings_v1;
use codex_hepta_bellman_operator::freeze_occurrence_terminal_cell_from_owner_v3;

#[derive(Clone, Debug)]
pub(super) enum SharedTerminalSourceRelationV1 {
    LegacyDirect,
    GeneratorAttested {
        bindings: Vec<SignedDecisionReplayBindingV1>,
        digest: Digest32,
        witnessed_prefix: Option<Box<TerminalSourcePrefixV4>>,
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
            Self::GeneratorAttested {
                bindings,
                digest,
                witnessed_prefix,
            } => {
                let records = if let Some(prefix) = witnessed_prefix {
                    prefix.read_records(ledger, dataset, now)?
                } else {
                    ledger.read_dataset_records(dataset, now)?
                };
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
            Self::GeneratorAttested {
                digest,
                witnessed_prefix,
                ..
            } => {
                let mut bytes = if let Some(prefix) = witnessed_prefix {
                    let anchor = prefix.anchor();
                    let mut bytes = b"hepta.shared-terminal.source-use.v4.witnessed\0".to_vec();
                    bytes.extend_from_slice(&anchor.sequence.to_be_bytes());
                    bytes.extend_from_slice(anchor.chain_digest.as_array());
                    bytes.extend_from_slice(prefix.evaluator_evidence_digest().as_array());
                    bytes
                } else {
                    b"hepta.shared-terminal.source-use.v2\0".to_vec()
                };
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
    ) -> Result<Self, SharedTerminalCellError> {
        let bytes = encode_tabular_payload_v1(&artifact)
            .map_err(|_| SharedTerminalCellError::Binding("artifact encoding"))?;
        Ok(Self {
            artifact,
            dataset: dataset.clone(),
            source,
            source_relation,
            payload_digest: Digest32::of_bytes(&bytes),
            payload_bytes: bytes.len() as u64,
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
        let candidate = Self::fit_bound_from_source(
            source,
            ledger,
            dataset,
            profile,
            bindings,
            ReplayLayout::Pooled,
            now,
        )?;
        self.revalidate(&candidate, ledger, now).await?;
        Ok(candidate)
    }

    pub(crate) fn fit_bound_from_source(
        source: SharedExperienceUseV1,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: TerminalCellProfileV1,
        bindings: Vec<SignedDecisionReplayBindingV1>,
        layout: ReplayLayout,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        // Bound and validate the actual profile before materializing owner records.
        let frozen = match layout {
            ReplayLayout::Pooled => {
                freeze_terminal_cell_from_owner_v1(ledger, dataset, profile, now)?
            }
            ReplayLayout::Partitioned(states) => freeze_occurrence_terminal_cell_from_owner_v3(
                ledger, dataset, profile, &states, now,
            )?,
            ReplayLayout::Executable(receipts, freeze_evidence) => {
                freeze_executable_terminal_cell_from_owner_v4(
                    ledger,
                    dataset,
                    profile,
                    &receipts,
                    &freeze_evidence,
                    now,
                )?
            }
        };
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
        let witnessed_prefix = frozen.witnessed_prefix_v4().cloned().map(Box::new);
        let artifact = fit_terminal_cell_from_owner_v1(ledger, frozen, now)?;
        SharedTerminalCandidateV1::from_artifact(
            artifact,
            dataset,
            source,
            SharedTerminalSourceRelationV1::GeneratorAttested {
                bindings,
                digest,
                witnessed_prefix,
            },
        )
    }
}
