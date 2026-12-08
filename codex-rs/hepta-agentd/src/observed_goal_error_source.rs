//! Original CurrentCut/Observer/ledger material for the new feedback recipe.
//! A caller cannot supply an unrelated feature array and reward array here.

use super::fit::ObservedGoalErrorRow;
use super::model::ObservedGoalErrorModelV1;
use super::model::RECIPE;
use crate::HostCurrentCutMemoryV1;
use crate::IntuitionPolicyLearningSink;
use crate::SemanticPredictionResultV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_types::Digest32;
use std::collections::BTreeSet;
use std::sync::Arc;

#[path = "observed_goal_error_source_join.rs"]
mod join;
#[path = "observed_goal_error_source_recovery.rs"]
mod recovery;

/// Cold descriptor for an original Memory revision. It grants no source use.
pub struct ObservedGoalErrorSourceReferenceV1 {
    pub memory_id: StableMemoryId,
    pub revision: u64,
    pub content_digest: Digest32,
}

/// The actual original owners, not caller-provided verification booleans.
pub struct ObservedGoalErrorSourceOwnerV1 {
    pub(super) memory: Arc<HostCurrentCutMemoryV1>,
    pub(super) access: CognitiveAccess,
    pub(super) learning: Arc<IntuitionPolicyLearningSink>,
    pub(super) clock: Arc<dyn AuthorityClock>,
}

pub struct ObservedGoalErrorDatasetV1 {
    pub(super) owner: Arc<ObservedGoalErrorSourceOwnerV1>,
    pub(super) frozen: DatasetSnapshotReceiptV3,
    pub(super) parent_digest: Digest32,
    pub(super) original_checkpoint: Vec<u8>,
    pub(super) original_source_archive: Vec<u8>,
    pub(super) rows: Vec<ObservedGoalErrorRow>,
    pub(super) originals: Vec<MemoryRevisionRecord>,
    verified_sources: Vec<join::Original>,
    pub(super) digest: Digest32,
    pub(super) preprocessing_elapsed_nanos: u128,
    recovery_descriptor: Vec<u8>,
}

impl ObservedGoalErrorSourceOwnerV1 {
    pub fn new(
        memory: Arc<HostCurrentCutMemoryV1>,
        access: CognitiveAccess,
        learning: Arc<IntuitionPolicyLearningSink>,
        clock: Arc<dyn AuthorityClock>,
    ) -> SemanticPredictionResultV1<Self> {
        if memory.owner_agent_id() != access.agent_id() {
            return Err("observed GoalError source owner differs".into());
        }
        Ok(Self {
            memory,
            access,
            learning,
            clock,
        })
    }

    /// An actual enrolled Evaluator signs this payload. This method cannot
    /// issue evidence; a later append changes it and makes the signature stale.
    pub async fn freeze_signing_payload(
        &self,
        plan: &DatasetFreezePlanV2,
    ) -> SemanticPredictionResultV1<Vec<u8>> {
        self.memory.current_anchor().await?;
        self.learning
            .with_writer(|writer| -> SemanticPredictionResultV1<_> {
                Ok(dataset_freeze_signing_payload_v2(
                    &writer.snapshot()?,
                    plan,
                )?)
            })?
    }

    /// Owner-authorized descriptive preprocessing only. Actual fitting later
    /// needs exact Memory Replay plus its independent new ModelUpdate lease.
    pub async fn prepare(
        self: &Arc<Self>,
        parent: &ObservedGoalErrorModelV1,
        original_checkpoint: &[u8],
        plan: DatasetFreezePlanV2,
        evaluator: &SignedLearningEvidenceV1,
        references: &[ObservedGoalErrorSourceReferenceV1],
    ) -> SemanticPredictionResultV1<ObservedGoalErrorDatasetV1> {
        let started = std::time::Instant::now();
        if !(1..=16).contains(&references.len())
            || plan.inclusion_policy_digest != Digest32::of_bytes(RECIPE.as_bytes())
        {
            return Err("explicit selected-program feedback inclusion law required".into());
        }
        parent.validate()?;
        let recovery_descriptor = recovery::encode(&plan, evaluator, references)?;
        if original_checkpoint.len() > 1024 * 1024
            || Digest32::of_bytes(original_checkpoint) != parent.original_checkpoint()?
        {
            return Err("original frozen semantic checkpoint changed".into());
        }
        let checkpoint: serde_json::Value = serde_json::from_slice(original_checkpoint)?;
        let mut originals = Vec::new();
        let mut material = Vec::new();
        let mut archive = b"hepta.observed-program-original-source-archive.v1".to_vec();
        archive.extend_from_slice(&(references.len() as u64).to_le_bytes());
        let mut unique = BTreeSet::new();
        for reference in references {
            if !unique.insert(reference.memory_id.as_str()) {
                return Err("duplicate observed feedback Memory".into());
            }
            let index = self
                .memory
                .read_memory_head(&self.access, &reference.memory_id)
                .await?;
            if index.id.revision != reference.revision
                || index.citations.len() != 3
                || index.lifecycle != MemoryLifecycleState::Active
                || index.verification != MemoryVerification::Verified
                || Digest32::of_bytes(index.content.as_bytes()) != reference.content_digest
            {
                return Err("original observed feedback index changed or withdrawn".into());
            }
            let mut citations = Vec::new();
            for reference in &index.citations {
                let citation = self.memory.read_citation(&self.access, reference).await?;
                if citation.content.len() > 1024 * 1024 {
                    return Err("original feedback source exceeds bound".into());
                }
                citations.push(citation.content);
            }
            material.push(join::read_original(
                &index,
                &citations,
                parent,
                &checkpoint,
            )?);
            for source in &citations {
                archive.extend_from_slice(&(source.len() as u64).to_le_bytes());
                archive.extend_from_slice(source);
            }
            if archive.len() > 16 * 1024 * 1024 {
                return Err("complete original feedback archive exceeds bound".into());
            }
            originals.push(index);
        }
        let (frozen, rows) =
            self.learning
                .with_writer(|writer| -> SemanticPredictionResultV1<_> {
                    let now = self.clock.now_unix_ms()?;
                    let frozen = writer.freeze_dataset(plan, evaluator, now)?;
                    let records = writer.read_dataset_records(&frozen, now)?;
                    if records.len() != material.len() * 2 {
                        return Err(
                            "complete observed Decision/Outcome source coverage required".into(),
                        );
                    }
                    let mut rows = Vec::new();
                    let mut consumed = BTreeSet::new();
                    for original in &material {
                        let row = join::verify_original(writer, &records, original, now)?;
                        if !consumed.insert(row.decision_event_sha256.clone())
                            || !consumed.insert(row.outcome_event_sha256.clone())
                        {
                            return Err("actual Decision/Outcome used more than once".into());
                        }
                        rows.push(row);
                    }
                    if records
                        .iter()
                        .any(|record| !consumed.contains(&record.event_digest.to_string()))
                    {
                        return Err("feedback rows do not cover this exact frozen dataset".into());
                    }
                    rows.sort_by(|a, b| a.relation_sha256.cmp(&b.relation_sha256));
                    Ok((frozen, rows))
                })??;
        let parent_digest = parent.digest()?;
        let bytes = serde_json::to_vec(&(
            RECIPE,
            parent_digest.to_string(),
            frozen.snapshot.dataset_digest.to_string(),
            &rows,
        ))?;
        if bytes.len() > 1024 * 1024 {
            return Err("bounded actual observed feedback batch required".into());
        }
        Ok(ObservedGoalErrorDatasetV1 {
            owner: Arc::clone(self),
            frozen,
            parent_digest,
            original_checkpoint: original_checkpoint.to_vec(),
            original_source_archive: archive,
            rows,
            originals,
            verified_sources: material,
            digest: Digest32::of_bytes(&bytes),
            preprocessing_elapsed_nanos: started.elapsed().as_nanos(),
            recovery_descriptor,
        })
    }
}

impl ObservedGoalErrorDatasetV1 {
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn observed_program_count(&self) -> usize {
        self.rows.len()
    }
    pub fn target_recipe(&self) -> &str {
        RECIPE
    }
    pub fn preprocessing_elapsed_nanos(&self) -> u128 {
        self.preprocessing_elapsed_nanos
    }
    pub(crate) fn require_current_replay_sources(
        &self,
        memory: &HostCurrentCutMemoryV1,
        entry: &codex_hepta_memory::SharedReplayConsumerEntryV1,
    ) -> SemanticPredictionResultV1<()> {
        if !std::ptr::eq(memory, self.owner.memory.as_ref())
            || entry.sources().len() != self.originals.len()
            || entry
                .sources()
                .iter()
                .any(|source| !self.originals.contains(source.usage().memory()))
        {
            return Err("actual original feedback owner or Memory changed or was withdrawn".into());
        }
        self.owner
            .learning
            .try_with_writer(|writer| -> SemanticPredictionResultV1<_> {
                let now = self.owner.clock.now_unix_ms()?;
                let records = writer.read_dataset_records(&self.frozen, now)?;
                for source in &self.verified_sources {
                    let row = join::verify_original(writer, &records, source, now)?;
                    if !self.rows.contains(&row) {
                        return Err("current original feedback row changed".into());
                    }
                }
                Ok(())
            })?
    }
}
