//! Actual Memory bytes and authenticated frozen Decisions become bounded rows.

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadRidgeLearnerV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellRidgeInputBindingV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_types::Digest32;

use crate::AgentdSharedReplayHostV1;
use crate::NumericObservationRidgeProfileV1;
use crate::SharedRidgeCellErrorV1;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_ridge_rows::AuthenticatedRidgeRowV1;
use crate::shared_ridge_rows::compile_rows;
use crate::verify_decision_replay_bindings_v1;

/// Immutable numeric inputs captured through actual owners. This retained value
/// is not a renewable permission; fitting always rereads Memory and the Ledger.
pub struct PreparedSharedRidgeInputV1 {
    pub(crate) source: SharedRidgeSourceV1,
    pub(crate) statistics: HeadStatisticsV1,
    pub(crate) prior: CellHeadV1,
}

impl PreparedSharedRidgeInputV1 {
    /// The actual row admission to register with the existing Cell state owner.
    /// This metadata does not renew the source grant or replace owner checks.
    pub fn source_frontier(&self) -> Digest32 {
        self.source.row_sources.digest()
    }

    /// Numerical request fields for the existing Cell update owner. These fields
    /// do not authorize fitting, publication, selection or an external effect.
    pub fn input_binding(
        &self,
        definition: &CellDefinitionV1,
    ) -> Result<CellRidgeInputBindingV1, SharedRidgeCellErrorV1> {
        Ok(CellHeadRidgeLearnerV1::new(
            definition,
            &self.prior,
            &self.statistics,
            self.source.profile.regularization_q24(),
        )?
        .input_binding()
        .clone())
    }
}

#[derive(Clone)]
pub(crate) struct SharedRidgeSourceV1 {
    pub(crate) original: SharedExperienceUseV1,
    pub(crate) dataset: DatasetSnapshotReceiptV3,
    pub(crate) profile: NumericObservationRidgeProfileV1,
    pub(crate) relations: Vec<SignedDecisionReplayBindingV1>,
    pub(crate) row_sources: CellRidgeRowSourcesV1,
    relation_digest: Digest32,
    pub(crate) rows: Vec<AuthenticatedRidgeRowV1>,
}

impl SharedRidgeSourceV1 {
    pub(crate) fn from_current(
        original: SharedExperienceUseV1,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: NumericObservationRidgeProfileV1,
        relations: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
    ) -> Result<PreparedSharedRidgeInputV1, SharedRidgeCellErrorV1> {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = original.purpose()
        else {
            return Err(SharedRidgeCellErrorV1::Binding("Replay purpose"));
        };
        if parameter_scope != &profile.parameter_scope()? {
            return Err(SharedRidgeCellErrorV1::Binding("Replay parameter target"));
        }
        if !(1..=4096).contains(&dataset.snapshot.source_record_digests.len())
            || !(1..=4096).contains(&relations.len())
            || original.memory().content.len() > 1 << 20
        {
            return Err(SharedRidgeCellErrorV1::Binding("source/dataset bounds"));
        }
        let records = ledger.read_dataset_records(dataset, now)?;
        let relation_digest = verify_decision_replay_bindings_v1(
            &original,
            original.consumer(),
            dataset,
            &records,
            ledger.verifier(),
            &relations,
            now,
        )?;
        let compiled = compile_rows(&original, dataset, &profile, &records, relation_digest)?;
        let prior = profile.prior_head()?;
        Ok(PreparedSharedRidgeInputV1 {
            source: Self {
                original,
                dataset: dataset.clone(),
                profile,
                relations,
                row_sources: compiled.row_sources,
                relation_digest,
                rows: compiled.rows,
            },
            statistics: compiled.statistics,
            prior,
        })
    }

    fn revalidate_ledger(
        &self,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedRidgeCellErrorV1> {
        let records = ledger.read_dataset_records(&self.dataset, now)?;
        let relation = verify_decision_replay_bindings_v1(
            &self.original,
            self.original.consumer(),
            &self.dataset,
            &records,
            ledger.verifier(),
            &self.relations,
            now,
        )?;
        if relation != self.relation_digest {
            return Err(SharedRidgeCellErrorV1::Binding("source relation changed"));
        }
        Ok(())
    }
}

impl AgentdSharedReplayHostV1 {
    /// Read one current Replay revision, verify every original Generator
    /// relation, and derive the exact rows from source bytes and frozen Decisions.
    /// Both the Memory grant and host must use `profile.parameter_scope()`.
    /// The supplied `now` retains the existing direct-owner fixed-time semantics.
    pub async fn prepare_ridge(
        &self,
        policy_id: &Sha256Digest,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: NumericObservationRidgeProfileV1,
        relations: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
    ) -> Result<PreparedSharedRidgeInputV1, SharedRidgeCellErrorV1> {
        let current = self.read_source(policy_id).await?;
        let prepared =
            SharedRidgeSourceV1::from_current(current, ledger, dataset, profile, relations, now)?;
        self.revalidate_ridge_source(&prepared.source, ledger, now)
            .await?;
        Ok(prepared)
    }

    pub(crate) async fn revalidate_ridge_source(
        &self,
        source: &SharedRidgeSourceV1,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedRidgeCellErrorV1> {
        // Memory I/O precedes the synchronous Ledger operation. No Ledger mutex
        // is acquired or held by this host across the asynchronous Memory read.
        let current = self.read_source(source.original.policy_id()).await?;
        if current != source.original {
            return Err(SharedRidgeCellErrorV1::Binding(
                "current Replay source changed",
            ));
        }
        source.revalidate_ledger(ledger, now)
    }
}
