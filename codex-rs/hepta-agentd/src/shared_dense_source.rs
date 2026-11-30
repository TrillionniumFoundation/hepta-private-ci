//! Actual shared-source consent and authenticated ledger projection for dense Cells.
//! This verifies the source identity/revision and decision/outcome records. Input
//! features remain source assertions; original-agent input capture is not proven.
//! There is no training, adoption, durable retry or external-effect authority here.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_against_ledger_v3;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::NumericProfileV1;
use codex_hepta_types::NumericSignalSchemaV1;
use codex_hepta_types::NumericSignalV1;
use codex_hepta_types::SignalUnitV1;
use codex_hepta_types::StableId;
use codex_hepta_types::rescale_signal;

#[path = "shared_dense_source_wire.rs"]
mod wire;
pub use wire::SHARED_DENSE_PROJECTION_PROFILE_V1;
pub use wire::SHARED_DENSE_SOURCE_PROFILE_V1;
pub use wire::SharedDenseInputOriginV1;
pub use wire::SharedDenseRowRoleV1;
pub use wire::SharedDenseSourceDocumentV1;
pub use wire::SharedDenseSourceRowV1;

const MAX_SOURCE_BYTES: usize = 1_048_576;
const MAX_SOURCE_RECORDS: usize = 4096;

#[derive(Debug, thiserror::Error)]
pub enum SharedDenseSourceError {
    #[error("shared dense source: {0}")]
    Source(#[from] CognitiveStoreError),
    #[error("shared dense ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("shared dense binding: {0}")]
    Binding(&'static str),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedDenseSampleV1 {
    pub row_id: Digest32,
    pub source_digest: Digest32,
    pub episode_id: StableId,
    pub role: SharedDenseRowRoleV1,
    pub input_features_q24: Vec<i64>,
    /// Ordered action one-hot scores followed by the terminal utility value.
    pub targets_q24: Vec<i64>,
}

/// Immutable projection from the actual owners. Source revalidation is required
/// again at every later train/load/use boundary. Readback grants no authority.
#[derive(Clone, Debug)]
pub struct FrozenSharedDenseSourceV1 {
    pub(crate) source: SharedExperienceUseV1,
    pub(crate) dataset: DatasetSnapshotReceiptV3,
    pub(crate) cell_id: StableId,
    pub(crate) encoder_digest: Digest32,
    pub(crate) action_ids: Vec<StableId>,
    pub(crate) projection_digest: Digest32,
    pub(crate) rows: Vec<SharedDenseSampleV1>,
}

impl FrozenSharedDenseSourceV1 {
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }
    pub fn cell_id(&self) -> &StableId {
        &self.cell_id
    }
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }
    pub async fn revalidate(
        &self,
        source_owner: &CognitiveStore,
        consumer: &FederationConsumerAccess,
        purpose: &SharedExperiencePurposeV1,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedDenseSourceError> {
        let current = source_owner
            .read_shared_experience(consumer, self.source.policy_id(), purpose)
            .await?;
        if current != self.source {
            return Err(SharedDenseSourceError::Binding("source use changed"));
        }
        ledger.revalidate_dataset_snapshot(&self.dataset, now)?;
        Ok(())
    }
    pub fn rows(&self) -> &[SharedDenseSampleV1] {
        &self.rows
    }
    pub fn action_ids(&self) -> &[StableId] {
        &self.action_ids
    }
    pub fn projection_digest(&self) -> Digest32 {
        self.projection_digest
    }
    pub fn input_origin(&self) -> SharedDenseInputOriginV1 {
        SharedDenseInputOriginV1::AuthorizedSourceAssertion
    }
}

/// The existing owner composition supplies consumer identity and Replay purpose;
/// neither is inferred from source prose. A Recall grant cannot enter this path.
pub async fn freeze_shared_dense_source_v1(
    source_owner: &CognitiveStore,
    consumer: &FederationConsumerAccess,
    policy_id: &Sha256Digest,
    purpose: &SharedExperiencePurposeV1,
    ledger: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<FrozenSharedDenseSourceV1, SharedDenseSourceError> {
    // Refuse oversized caller receipts before any ledger validation or lookup.
    if dataset.snapshot.source_record_digests.len() > MAX_SOURCE_RECORDS {
        return Err(SharedDenseSourceError::Binding("dataset receipt bound"));
    }
    if !matches!(purpose, SharedExperiencePurposeV1::Replay { artifact_consumer, .. }
        if artifact_consumer == consumer.agent_id())
    {
        return Err(SharedDenseSourceError::Binding("Replay purpose"));
    }
    let source = source_owner
        .read_shared_experience(consumer, policy_id, purpose)
        .await?;
    // Initial admission recomputes all provenance from the current owner. The
    // full owner snapshot cost is distinct from the bounded receipt/source size.
    // This does not authenticate a caller's evaluator-signature claim.
    verify_dataset_snapshot_receipt_against_ledger_v3(dataset, &ledger.snapshot()?, now)
        .map_err(|_| SharedDenseSourceError::Binding("current owner dataset"))?;
    let projected = project(source, ledger, dataset, now)?;
    projected
        .revalidate(source_owner, consumer, purpose, ledger, now)
        .await?;
    Ok(projected)
}

fn project(
    source: SharedExperienceUseV1,
    ledger: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<FrozenSharedDenseSourceV1, SharedDenseSourceError> {
    use SharedDenseSourceError::Binding;
    let content = source.memory().content.as_bytes();
    if content.is_empty()
        || content.len() > MAX_SOURCE_BYTES
        || dataset.snapshot.source_record_digests.len() > MAX_SOURCE_RECORDS
    {
        return Err(Binding("source bounds"));
    }
    let document: SharedDenseSourceDocumentV1 =
        serde_json::from_slice(content).map_err(|_| Binding("source encoding"))?;
    if serde_json::to_vec(&document).map_err(|_| Binding("source encoding"))? != content
        || document.profile != SHARED_DENSE_SOURCE_PROFILE_V1
        || document.rows.is_empty()
        || document.rows.len() > 512
        || document.action_ids.is_empty()
        || document.action_ids.len() > 16
        || Digest32::from_array(document.objective_digest) != dataset.snapshot.objective_digest
        || document.encoder_digest == [0; 32]
        || document.unit_profile_digest == [0; 32]
    {
        return Err(Binding("source profile"));
    }
    let cell_id = StableId::new(&document.cell_id).map_err(|_| Binding("cell identity"))?;
    let action_ids: Vec<_> = document
        .action_ids
        .iter()
        .map(|id| StableId::new(id).map_err(|_| Binding("action identity")))
        .collect::<Result<_, _>>()?;
    let actions: BTreeSet<_> = action_ids.iter().cloned().collect();
    if actions.len() != action_ids.len() {
        return Err(Binding("duplicate action"));
    }
    let support: Digest32 = source
        .source_support_digest()
        .as_str()
        .parse()
        .map_err(|_| Binding("source support"))?;
    let frozen: BTreeSet<_> = dataset
        .snapshot
        .source_record_digests
        .iter()
        .copied()
        .collect();
    let mut found = BTreeSet::new();
    let mut decisions = BTreeMap::new();
    let mut outcomes = BTreeMap::new();
    for record in ledger.read_dataset_records(dataset, now)? {
        if !frozen.contains(&record.event_digest) {
            continue;
        }
        found.insert(record.event_digest);
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV2(value) => {
                if value.objective_digest != dataset.snapshot.objective_digest
                    || value.support_digest != support
                    || value.candidate_ids.len() != action_ids.len()
                    || value.candidate_ids.iter().cloned().collect::<BTreeSet<_>>() != actions
                    || decisions
                        .insert(
                            value.episode_id.clone(),
                            (value.clone(), record.event_digest),
                        )
                        .is_some()
                {
                    return Err(Binding("decision source/objective/actions"));
                }
            }
            LedgerEvent::AuthenticatedOutcomeV2(value)
                if (value.terminality != AuthenticatedOutcomeTerminality::Terminal
                    || value.value.is_none()
                    || value.finalized_at.is_none()
                    || value.unit_profile_digest
                        != Digest32::from_array(document.unit_profile_digest)
                    || outcomes
                        .insert(
                            value.episode_id.clone(),
                            (value.clone(), record.event_digest),
                        )
                        .is_some()) =>
            {
                return Err(Binding("terminal outcome"));
            }
            // Other authenticated causal facts stay bound by the exact dataset.
            _ => {}
        }
    }
    if found != frozen
        || decisions.len() != document.rows.len()
        || outcomes.len() != decisions.len()
    {
        return Err(Binding("complete episode coverage"));
    }
    let mut rows = Vec::with_capacity(document.rows.len());
    let mut episodes = BTreeSet::new();
    let mut inputs = BTreeSet::new();
    let mut counts = [0_usize; 3];
    for row in document.rows {
        let episode_id = StableId::new(row.episode_id).map_err(|_| Binding("episode identity"))?;
        if !episodes.insert(episode_id.clone())
            || row.run_snapshot_digest == [0; 32]
            || row.input_features_q24.is_empty()
            || row.input_features_q24.len() > 64
            || row
                .input_features_q24
                .iter()
                .any(|value| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(value))
            || !inputs.insert(canonical_shared_encoder_input_digest_v1(
                &row.input_features_q24,
            ))
        {
            return Err(Binding("row identity/input isolation"));
        }
        let (decision, decision_digest) = decisions
            .get(&episode_id)
            .ok_or(Binding("missing decision"))?;
        let (outcome, outcome_digest) = outcomes
            .get(&episode_id)
            .ok_or(Binding("missing outcome"))?;
        if decision.run_snapshot_digest != Digest32::from_array(row.run_snapshot_digest)
            || decision.generator_controller_id == outcome.observer_controller_id
        {
            return Err(Binding("run or independent observer"));
        }
        let action = action_ids
            .iter()
            .position(|id| id == &decision.selected_candidate_id)
            .ok_or(Binding("selected action"))?;
        let normalization =
            Digest32::of_bytes(b"hepta.shared-dense.utility.identity-normalization.v1");
        let raw = outcome.value.ok_or(Binding("missing value"))?.raw();
        let (converted, conversion) = rescale_signal(
            &NumericSignalV1 {
                schema: NumericSignalSchemaV1 {
                    profile: NumericProfileV1::SignedQ32NearestTiesEven,
                    unit: SignalUnitV1::Utility,
                    shape: Vec::new(),
                    minimum_raw: -8 * (1_i64 << 32),
                    maximum_raw: 8 * (1_i64 << 32),
                    normalization_digest: normalization,
                },
                values: vec![raw],
            },
            &NumericSignalSchemaV1 {
                profile: NumericProfileV1::SignedQ24NearestTiesEven,
                unit: SignalUnitV1::Utility,
                shape: Vec::new(),
                minimum_raw: -MAX_CELL_HEAD_Q24_V1,
                maximum_raw: MAX_CELL_HEAD_Q24_V1,
                normalization_digest: normalization,
            },
        )
        .map_err(|_| Binding("terminal value conversion"))?;
        let mut targets_q24 = vec![0; action_ids.len() + 1];
        targets_q24[action] = 1 << 24;
        targets_q24[action_ids.len()] = converted.values[0];
        let row_id = Digest32::of_parts(&[
            b"hepta.shared-dense.episode.v1",
            support.as_array(),
            episode_id.as_str().as_bytes(),
        ]);
        let source_digest = Digest32::of_parts(&[
            SHARED_DENSE_PROJECTION_PROFILE_V1.as_bytes(),
            support.as_array(),
            decision_digest.as_array(),
            outcome_digest.as_array(),
            conversion.evidence_digest.as_array(),
        ]);
        match row.role {
            SharedDenseRowRoleV1::Training => counts[0] += 1,
            SharedDenseRowRoleV1::ParentAnchor => counts[1] += 1,
            SharedDenseRowRoleV1::Retention => counts[2] += 1,
        }
        rows.push(SharedDenseSampleV1 {
            row_id,
            source_digest,
            episode_id,
            role: row.role,
            input_features_q24: row.input_features_q24,
            targets_q24,
        });
    }
    if counts[0] == 0 || counts[0] + counts[1] > 256 || counts[2] == 0 || counts[2] > 256 {
        return Err(Binding("training/anchor/retention counts"));
    }
    // FixedQ32 arithmetic is toward-zero. Only its raw Q32 scale is rescaled
    // here; the explicit target numeric profile rounds ties to even.
    let projection_digest = Digest32::of_parts(&[
        SHARED_DENSE_PROJECTION_PROFILE_V1.as_bytes(),
        support.as_array(),
        dataset.snapshot.dataset_digest.as_array(),
    ]);
    Ok(FrozenSharedDenseSourceV1 {
        source,
        dataset: dataset.clone(),
        cell_id,
        encoder_digest: Digest32::from_array(document.encoder_digest),
        action_ids,
        projection_digest,
        rows,
    })
}
