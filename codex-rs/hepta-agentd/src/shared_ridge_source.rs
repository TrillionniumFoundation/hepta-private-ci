//! Actual Memory bytes and authenticated frozen Decisions become bounded rows.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadRidgeLearnerV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellRidgeInputBindingV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

use crate::AgentdSharedReplayHostV1;
use crate::NumericObservationRidgeProfileV1;
use crate::SHARED_RIDGE_OBSERVATION_SCHEMA_V1;
use crate::SharedRidgeCellErrorV1;
use crate::SignedDecisionReplayBindingV1;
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

pub(crate) struct SharedRidgeSourceV1 {
    pub(crate) original: SharedExperienceUseV1,
    pub(crate) dataset: DatasetSnapshotReceiptV3,
    pub(crate) profile: NumericObservationRidgeProfileV1,
    pub(crate) relations: Vec<SignedDecisionReplayBindingV1>,
    pub(crate) row_sources: CellRidgeRowSourcesV1,
    relation_digest: Digest32,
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
        let (statistics, row_sources) =
            compile_rows(&original, dataset, &profile, &records, relation_digest)?;
        let prior = profile.prior_head()?;
        Ok(PreparedSharedRidgeInputV1 {
            source: Self {
                original,
                dataset: dataset.clone(),
                profile,
                relations,
                row_sources,
                relation_digest,
            },
            statistics,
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

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NumericSourceV1 {
    schema: String,
    feature_ids: Vec<String>,
    action_ids: Vec<String>,
    observations: Vec<NumericObservationV1>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NumericObservationV1 {
    decision_record_id: String,
    features_q24: Vec<i64>,
}

fn compile_rows(
    source: &SharedExperienceUseV1,
    dataset: &DatasetSnapshotReceiptV3,
    profile: &NumericObservationRidgeProfileV1,
    records: &[&LedgerRecord],
    relation_digest: Digest32,
) -> Result<(HeadStatisticsV1, CellRidgeRowSourcesV1), SharedRidgeCellErrorV1> {
    let content = &source.memory().content;
    if content.len() > 1 << 20 {
        return Err(SharedRidgeCellErrorV1::Binding("numeric source byte limit"));
    }
    let parsed: NumericSourceV1 = serde_json::from_str(content)?;
    if parsed.schema != SHARED_RIDGE_OBSERVATION_SCHEMA_V1
        || parsed
            .feature_ids
            .iter()
            .map(String::as_str)
            .collect::<Vec<_>>()
            != profile
                .feature_ids()
                .iter()
                .map(StableId::as_str)
                .collect::<Vec<_>>()
        || parsed
            .action_ids
            .iter()
            .map(String::as_str)
            .collect::<Vec<_>>()
            != profile
                .action_ids()
                .iter()
                .map(StableId::as_str)
                .collect::<Vec<_>>()
        || parsed.observations.is_empty()
        || parsed.observations.len() > 4096
    {
        return Err(SharedRidgeCellErrorV1::Binding("numeric source schema"));
    }
    let mut observations = BTreeMap::new();
    for observation in parsed.observations {
        let id = StableId::new(observation.decision_record_id)
            .map_err(|_| SharedRidgeCellErrorV1::Binding("observation Decision id"))?;
        if observations.insert(id, observation.features_q24).is_some() {
            return Err(SharedRidgeCellErrorV1::Binding("duplicate observation"));
        }
    }
    let mut by_decision = BTreeMap::new();
    let declared_actions: BTreeSet<_> = profile.action_ids().iter().collect();
    for record in records {
        if let LedgerEvent::AuthenticatedDecisionV2(decision) = &record.event {
            // Ledger canonicalizes candidate membership by ID. Model output
            // positions instead follow the fixed profile, matched below by ID.
            // Require the complete same set without accepting duplicate members.
            if decision.candidate_ids.len() != declared_actions.len()
                || decision.candidate_ids.iter().collect::<BTreeSet<_>>() != declared_actions
            {
                return Err(SharedRidgeCellErrorV1::Binding("Decision action schema"));
            }
            let features_q24 = observations
                .remove(&decision.record_id)
                .ok_or(SharedRidgeCellErrorV1::Binding("missing observation"))?;
            let action = profile
                .action_ids()
                .iter()
                .position(|id| id == &decision.selected_candidate_id)
                .ok_or(SharedRidgeCellErrorV1::Binding("selected action"))?;
            let mut targets_q24 = vec![0; profile.action_ids().len()];
            targets_q24[action] = 1 << 24;
            let id = decision.record_id.as_str().as_bytes();
            let sample_id = Digest32::of_parts(&[
                b"hepta.authenticated-decision.sample.v1",
                &(id.len() as u64).to_be_bytes(),
                id,
                record.event_digest.as_array(),
            ]);
            if by_decision
                .insert(
                    decision.record_id.clone(),
                    HeadTrainingRowV1 {
                        sample_id,
                        features_q24,
                        targets_q24,
                    },
                )
                .is_some()
            {
                return Err(SharedRidgeCellErrorV1::Binding("duplicate Decision"));
            }
        }
    }
    if !observations.is_empty() {
        return Err(SharedRidgeCellErrorV1::Binding("extra observation"));
    }
    let rows: Vec<_> = by_decision.into_values().collect();
    let statistics = HeadStatisticsV1::from_rows(profile.contract()?, &rows)?;
    let (snapshot, _) = statistics.snapshot_binding()?;
    let support: Digest32 = source
        .source_support_digest()
        .as_str()
        .parse()
        .map_err(|_| SharedRidgeCellErrorV1::Binding("source support digest"))?;
    let mut bytes = b"hepta.numeric-observation.row-manifest.v1\0".to_vec();
    for digest in [
        relation_digest,
        support,
        dataset.snapshot.dataset_digest,
        statistics.contract().digest()?,
        snapshot,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&(rows.len() as u64).to_be_bytes());
    for row in &rows {
        bytes.extend_from_slice(row.sample_id.as_array());
        for values in [&row.features_q24, &row.targets_q24] {
            bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
            for value in values {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
    }
    let mut sources = vec![support, dataset.snapshot.dataset_digest];
    sources.sort_unstable();
    sources.dedup();
    let row_sources = CellRidgeRowSourcesV1::new(snapshot, Digest32::of_bytes(&bytes), sources)?;
    Ok((statistics, row_sources))
}
