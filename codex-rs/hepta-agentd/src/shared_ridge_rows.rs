//! Shared authenticated row construction. Memory wrappers never define row identity.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

use crate::NumericObservationRidgeProfileV1;
use crate::SHARED_RIDGE_OBSERVATION_SCHEMA_V1;
use crate::SharedRidgeCellErrorV1;

/// Meaningful only inside the explicitly bound Ledger/principal/Cell row index.
#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub(crate) struct RidgeRowInstanceKeyV2 {
    pub(crate) record_id: StableId,
    pub(crate) event_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct AuthenticatedRidgeRowV1 {
    pub(crate) member: RidgeRowInstanceKeyV2,
    pub(crate) sample_id: Digest32,
    pub(crate) features_q24: Vec<i64>,
    pub(crate) targets_q24: Vec<i64>,
}

impl AuthenticatedRidgeRowV1 {
    pub(crate) fn training_row(&self) -> HeadTrainingRowV1 {
        HeadTrainingRowV1 {
            sample_id: self.sample_id,
            features_q24: self.features_q24.clone(),
            targets_q24: self.targets_q24.clone(),
        }
    }
}

pub(crate) struct CompiledRidgeRowsV1 {
    pub(crate) statistics: HeadStatisticsV1,
    pub(crate) row_sources: CellRidgeRowSourcesV1,
    pub(crate) rows: Vec<AuthenticatedRidgeRowV1>,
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

pub(crate) fn compile_rows(
    source: &SharedExperienceUseV1,
    dataset: &DatasetSnapshotReceiptV3,
    profile: &NumericObservationRidgeProfileV1,
    records: &[&LedgerRecord],
    relation_digest: Digest32,
) -> Result<CompiledRidgeRowsV1, SharedRidgeCellErrorV1> {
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
                    AuthenticatedRidgeRowV1 {
                        member: RidgeRowInstanceKeyV2 {
                            record_id: decision.record_id.clone(),
                            event_digest: record.event_digest,
                        },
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
    let numerical_rows: Vec<_> = rows
        .iter()
        .map(AuthenticatedRidgeRowV1::training_row)
        .collect();
    let statistics = HeadStatisticsV1::from_rows(profile.contract()?, &numerical_rows)?;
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
    Ok(CompiledRidgeRowsV1 {
        statistics,
        row_sources,
        rows,
    })
}
