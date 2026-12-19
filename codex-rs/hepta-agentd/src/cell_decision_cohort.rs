//! Bounded, current owner observations for a complete original Dataset.
//! No dataset slicing, grants, target construction, fitting or activation occurs.

use std::borrow::Borrow;
use std::collections::BTreeMap;
use std::io::Write;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHistoricalAdmissionV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellWitnessedAdmissionHistoryV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIntuitionPolicyError;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::cell_decision_source::CellDecisionSourceErrorV1 as Error;
use crate::cell_decision_source::Manifest;
use crate::cell_decision_source::decision_support;
use crate::shared_terminal_source_binding::complete_decision_records;
use crate::verify_keyed_decision_replay_bindings_v1;

const MAX_DECISIONS: usize = 64;
const MAX_MEMORY_MATERIAL_BYTES: usize = 1024 * 1024;

struct Row {
    record: usize,
    source: usize,
    admission: usize,
}

/// Owner-created successive observations, not a cross-owner atomic snapshot or
/// continuing authority. Re-observe the original complete dataset and bindings
/// at every fit/publication/use boundary. Common training scope, feature/target
/// contracts, policy qualification and deployment remain separate requirements.
/// Sources and witnessed admissions are retained once, even when shared by
/// several Decisions. The one Cell history call enforces its original 1 MiB
/// material limit; complete serialized Memory/grant material has a separate
/// 1 MiB limit. These are source-material bounds, not heap measurements.
pub struct CellDecisionReplayCohortV1 {
    dataset: DatasetSnapshotReceiptV3,
    bindings: Vec<SignedDecisionReplayBindingV1>,
    records: Vec<LedgerRecord>,
    sources: Vec<SharedExperienceUseV1>,
    history: CellWitnessedAdmissionHistoryV1,
    rows: Vec<Row>,
    signed_replay_relations_digest: Digest32,
}

/// Borrowed data only; copying a view never creates source-use authority.
pub struct CellDecisionReplayCohortEntryV1<'a> {
    pub decision: &'a LedgerRecord,
    pub cell: &'a CellHistoricalAdmissionV1,
    pub source: &'a SharedExperienceUseV1,
}

impl CellDecisionReplayCohortV1 {
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 { &self.dataset }
    pub fn bindings(&self) -> &[SignedDecisionReplayBindingV1] { &self.bindings }
    pub fn records(&self) -> &[LedgerRecord] { &self.records }
    pub fn signed_replay_relations_digest(&self) -> Digest32 { self.signed_replay_relations_digest }

    /// Original Ledger sequence order, independent of the supplied binding order.
    pub fn entries(&self) -> impl ExactSizeIterator<Item = CellDecisionReplayCohortEntryV1<'_>> {
        self.rows.iter().map(|row| CellDecisionReplayCohortEntryV1 {
            decision: &self.records[row.record],
            cell: &self.history.admissions[row.admission],
            source: &self.sources[row.source],
        })
    }
}

impl AgentdSharedReplayHostV1 {
    /// Resolve every authenticated Decision through this existing Replay host
    /// and one actual Cell owner/definition. Policy IDs come from original signed
    /// bindings; the source and all Cell data come from their owners. The original
    /// Generator's episode, conditioning and propensity claims remain unchanged.
    pub async fn observe_cell_decision_cohort_v1<W: AnchorWitnessStore>(
        &self,
        owner: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        dataset: &DatasetSnapshotReceiptV3,
        bindings: &[SignedDecisionReplayBindingV1],
    ) -> Result<CellDecisionReplayCohortV1, Error> {
        if bindings.is_empty() || bindings.len() > MAX_DECISIONS
            || dataset.snapshot.source_record_digests.len() > 4096
        {
            return Err(Error::Binding("Cell cohort bounds"));
        }
        // No owner borrow escapes this lock or crosses a Memory await.
        let records = learning.with_writer(|writer| -> Result<Vec<LedgerRecord>, Error> {
            let now = crate::authbus_ingress::now_ms().map_err(AgentdIntuitionPolicyError::FinalClock)?;
            let records = writer.read_dataset_records(dataset, now)?;
            complete_decision_records(dataset, &records, writer.verifier(), bindings, now)
                .map_err(SharedTerminalCellError::from)?;
            Ok(records.into_iter().cloned().collect())
        })??;
        let bindings_by_id: BTreeMap<_, _> = bindings.iter()
            .map(|signed| (&signed.binding.decision_record_id, signed)).collect();
        let mut source_indices = BTreeMap::new();
        let mut sources = Vec::new();
        let mut manifests = Vec::new();
        let mut queries = Vec::new();
        let mut source_admissions = Vec::new();
        let mut rows = Vec::new();
        let mut memory_material = MaterialBudget(0);
        for (index, record) in records.iter().enumerate() {
            let LedgerEvent::AuthenticatedDecisionV2(decision) = &record.event else { continue };
            let signed = bindings_by_id.get(&decision.record_id)
                .ok_or(Error::Binding("complete Decision relation set"))?;
            let policy_digest = signed.binding.source_policy_id;
            let source_index = if let Some(index) = source_indices.get(&policy_digest) {
                *index
            } else {
                let policy_id = Sha256Digest::parse(policy_digest.to_string())
                    .map_err(|_| Error::Binding("source policy digest"))?;
                let source = self.read_source(&policy_id).await?;
                let SharedExperiencePurposeV1::Replay { parameter_scope, artifact_consumer } = source.purpose()
                    else { return Err(Error::Binding("Replay purpose")) };
                // Count all retained Memory fields plus all grant/consumer fields,
                // using a bounded writer rather than allocating serialized copies.
                serde_json::to_writer(&mut memory_material, &(
                    source.memory(), source.policy_id().as_str(), source.policy_revision(),
                    source.owner_id().as_str(), source.consumer().agent_id().as_str(),
                    source.consumer().workspace_sha256().as_str(), "Replay", parameter_scope,
                    artifact_consumer.as_str(), source.expires_at_unix_seconds(),
                )).map_err(|_| Error::Binding("cohort Memory material bound"))?;
                let (manifest, query) = Manifest::parse(&source, definition)?;
                let admission = if let Some(index) = queries.iter().position(|value| value == &query) {
                    index
                } else {
                    queries.push(query);
                    queries.len() - 1
                };
                let index = sources.len();
                source_indices.insert(policy_digest, index);
                source_admissions.push(admission);
                sources.push(source);
                manifests.push(manifest);
                index
            };
            rows.push(Row { record: index, source: source_index,
                admission: source_admissions[source_index] });
        }
        // One call, one shared material bound; never a loop of singleton reads.
        let history = owner.witnessed_admission_history(&queries)?;
        for row in &rows {
            let manifest = &manifests[row.source];
            let admission = &history.admissions[row.admission];
            manifest.require_history(history.journal_header_digest, admission)?;
            let LedgerEvent::AuthenticatedDecisionV2(decision) = &records[row.record].event
                else { return Err(Error::Binding("authenticated Decision")) };
            manifest.require_decision(decision.objective_digest, &decision.candidate_ids,
                &decision.selected_candidate_id, admission)?;
            if decision.support_digest != decision_support(&sources[row.source])? {
                return Err(Error::Binding("original signed Cell support"));
            }
        }
        for source in &sources {
            if &self.read_source(source.policy_id()).await? != source {
                return Err(Error::Binding("current Memory source changed"));
            }
        }
        let keyed_sources = rows.iter().map(|row| (
            records[row.record].event.record_id().clone(), &sources[row.source],
        )).collect();
        let relations_digest = learning.with_writer(|writer| -> Result<Digest32, Error> {
            let read_now = crate::authbus_ingress::now_ms().map_err(AgentdIntuitionPolicyError::FinalClock)?;
            let current = writer.read_dataset_records(dataset, read_now)?;
            if current.len() != records.len() || current.iter().zip(&records).any(|(a, b)| *a != b) {
                return Err(Error::Binding("current dataset records changed"));
            }
            // Last Ledger I/O and every Memory await precede this actual clock.
            let now = crate::authbus_ingress::now_ms().map_err(AgentdIntuitionPolicyError::FinalClock)?;
            validate_final_sources(&keyed_sources, dataset, &current, writer.verifier(), bindings, now)
        })??;
        Ok(CellDecisionReplayCohortV1 { dataset: dataset.clone(), bindings: bindings.to_vec(),
            records, sources, history, rows, signed_replay_relations_digest: relations_digest })
    }
}

fn validate_final_sources(
    sources: &BTreeMap<StableId, &SharedExperienceUseV1>,
    dataset: &DatasetSnapshotReceiptV3,
    records: &[impl Borrow<LedgerRecord>],
    verifier: &LearningEvidenceVerifierV1,
    bindings: &[SignedDecisionReplayBindingV1],
    now: u64,
) -> Result<Digest32, Error> {
    let seconds = i64::try_from(now / 1000).map_err(|_| Error::Binding("source clock range"))?;
    let first = sources.values().next().ok_or(Error::Binding("Cell cohort bounds"))?;
    for source in sources.values() {
        source.revalidate_time_window(seconds).map_err(SharedTerminalCellError::from)?;
    }
    Ok(verify_keyed_decision_replay_bindings_v1(sources, first.consumer(), dataset, records,
        verifier, bindings, now).map_err(SharedTerminalCellError::from)?)
}

struct MaterialBudget(usize);

impl Write for MaterialBudget {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        let next = self.0.checked_add(bytes.len())
            .filter(|value| *value <= MAX_MEMORY_MATERIAL_BYTES)
            .ok_or_else(|| std::io::Error::other("cohort Memory material bound"))?;
        self.0 = next;
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> { Ok(()) }
}

#[cfg(test)]
#[path = "cell_decision_cohort_tests.rs"]
mod tests;
