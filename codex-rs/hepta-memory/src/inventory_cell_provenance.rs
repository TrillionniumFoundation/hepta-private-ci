//! Read original inventory mutations through the configured production owner.
//!
//! Canonical JSON and a generic terminal journal event do not register a typed
//! cell. This reader requires the original lease occurrence, exact semantic
//! inputs, immutable source/projection rows and the private same-transaction
//! marker. It never inserts a marker or changes an unknown outcome.

use super::*;
use crate::CognitiveProjectionReceipt;
use crate::InventoryCellAddressV1;
use crate::InventoryCellRecordV1;
use crate::InventoryCellWriteModeV1;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionRecord;
use crate::MemoryVerification;
use crate::ProjectionGeneration;
use crate::SourceEventId;
use crate::SourceRevisionId;
use crate::cognitive_memory_store::decode_revision;
use crate::cognitive_store::decode_scope;
use crate::cognitive_store::unavailable;
use crate::inventory_cell_owner::inventory_cell_stable_key;
use crate::inventory_cell_owner::write::forget_inputs;
use crate::inventory_cell_owner::write::revision_inputs;
use sqlx::Row;

impl ProductionDurableWriter {
    pub(crate) async fn inventory_cell_committed_revision(
        &self,
        access: &CognitiveAccess,
        memory_id: &StableMemoryId,
        revision: u64,
        address: &InventoryCellAddressV1,
    ) -> Result<ProductionCognitiveMutationReceiptV1, ProductionCognitiveReadbackError> {
        self.verify_current_authority().await?;
        if access.agent_id() != self.owner_agent_id() || revision == 0 {
            return Err(ProductionWriterError::StaleReceipt.into());
        }
        let sql_revision = i64::try_from(revision).map_err(|_| corrupt())?;
        let mut transaction = self.store().pool.begin().await.map_err(unavailable)?;
        let markers = sqlx::query(
            "SELECT operation_digest FROM cognitive_atomic_semantic_commits
             WHERE owner_agent_id = ? AND memory_id = ? AND memory_revision = ? LIMIT 2",
        )
        .bind(self.owner_agent_id().as_str())
        .bind(memory_id.as_str())
        .bind(sql_revision)
        .fetch_all(&mut *transaction)
        .await
        .map_err(unavailable)?;
        let marker = match markers.as_slice() {
            [] => return Err(ProductionCognitiveReadbackError::UnprovenHistoricalCommit),
            [marker] => marker,
            _ => return Err(corrupt().into()),
        };
        let operation_digest = Sha256Digest::parse(
            marker
                .try_get::<String, _>("operation_digest")
                .map_err(unavailable)?,
        )
        .map_err(CognitiveStoreError::Corrupt)?;
        let occurrence = format!("cognitive-mutation:{}", operation_digest.as_str());
        let recorded = self
            .lease
            .read_committed_occurrence_in_transaction(
                &mut transaction,
                &occurrence,
                PRODUCTION_COGNITIVE_MUTATION_TOPIC,
            )
            .await
            .map_err(ProductionWriterError::from)?
            .ok_or(ProductionCognitiveReadbackError::UnprovenHistoricalCommit)?;
        let intent: InventoryIntent =
            serde_json::from_str(&recorded.intent_json).map_err(|_| corrupt())?;
        let commit: InventoryCommit =
            serde_json::from_str(&recorded.commit_json).map_err(|_| corrupt())?;
        intent.verify(
            self,
            revision,
            recorded.generation,
            &operation_digest,
            &recorded.intent_json,
        )?;
        commit.verify(
            memory_id,
            revision,
            &operation_digest,
            &recorded.commit_json,
        )?;

        let row = sqlx::query(
            "SELECT * FROM memory_revisions WHERE memory_id = ? AND revision = ? AND owner_agent_id = ?",
        )
        .bind(memory_id.as_str())
        .bind(sql_revision)
        .bind(self.owner_agent_id().as_str())
        .fetch_optional(&mut *transaction)
        .await
        .map_err(unavailable)?
        .ok_or_else(corrupt)?;
        let scope = decode_scope(&row)?;
        self.store().authorize(access, &scope)?;
        let memory = decode_revision(&mut transaction, row, scope).await?;
        if memory.id.memory_id != *memory_id
            || memory.id.revision != revision
            || StableMemoryId::for_key(
                self.owner_agent_id(),
                &memory.scope,
                &inventory_cell_stable_key(address)?,
            ) != *memory_id
        {
            return Err(corrupt().into());
        }
        let source_draft = verify_canonical_input(&intent, &memory, address)?;
        let source = SourceRevisionId::new(
            SourceEventId::parse(commit.source_id.clone()).map_err(CognitiveStoreError::Corrupt)?,
        );
        if source.source_id
            != SourceEventId::for_event(
                self.owner_agent_id(),
                &source_draft.scope,
                source_draft.kind,
                &source_draft.event_key,
            )
            || memory.citations.as_slice() != std::slice::from_ref(&source)
        {
            return Err(corrupt().into());
        }
        let citation = self
            .store()
            .read_citation_tx(&mut transaction, access, &source)
            .await?;
        if citation.scope != source_draft.scope
            || citation.content != source_draft.content
            || citation.content_sha256 != Sha256Digest::for_bytes(&source_draft.content)
            || citation.content_sha256 != commit.source_content_sha256
            || citation.observed_at_unix_seconds != source_draft.observed_at_unix_seconds
            || citation.observed_at_unix_seconds != commit.source_observed_at_unix_seconds
        {
            return Err(corrupt().into());
        }

        let projection = original_projection(&mut transaction, &memory, &commit).await?;
        let write = CognitiveWriteReceipt {
            memory,
            source,
            projection,
        };
        if production_cognitive_write_digest(&write)? != commit.write_digest {
            return Err(corrupt().into());
        }
        let mut receipt = ProductionCognitiveMutationReceiptV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE.to_owned(),
            mutation_kind: intent.mutation_kind,
            operation_digest,
            input_payload_sha256: intent.input_payload_sha256,
            source_content_sha256: commit.source_content_sha256,
            source_observed_at_unix_seconds: commit.source_observed_at_unix_seconds,
            expected_predecessor_revision: intent.expected_predecessor_revision,
            owner_agent_id: self.owner_agent_id().clone(),
            authority_grant_digest: intent.authority_grant_digest,
            authority_epoch: intent.authority_epoch,
            owner_epoch: intent.owner_epoch,
            lease_id: intent.lease_id,
            generation: intent.generation,
            provenance_event_id: recorded.event_id,
            provenance_outbox_id: recorded.outbox_id,
            provenance_commit_event_id: recorded.commit_event_id,
            write_digest: commit.write_digest,
            write,
            receipt_sha256: Sha256Digest::for_bytes(b"pending"),
            external_effect: false,
        };
        receipt.receipt_sha256 = receipt.compute_receipt_sha256();
        super::cognitive_marker::verify_in_transaction(&mut transaction, &receipt).await?;
        transaction.commit().await.map_err(unavailable)?;
        self.verify_current_authority().await?;
        Ok(receipt)
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct InventoryIntent {
    schema_version: u32,
    namespace: String,
    mutation_kind: String,
    operation_digest: Sha256Digest,
    input_payload_sha256: Sha256Digest,
    expected_predecessor_revision: Option<u64>,
    authority_grant_digest: Sha256Digest,
    authority_epoch: u64,
    owner_epoch: u64,
    lease_id: String,
    generation: u64,
    owner_agent_id: String,
}

impl InventoryIntent {
    fn verify(
        &self,
        writer: &ProductionDurableWriter,
        revision: u64,
        recorded_generation: u64,
        operation: &Sha256Digest,
        original_json: &str,
    ) -> Result<(), ProductionCognitiveReadbackError> {
        let predecessor_matches = match self.mutation_kind.as_str() {
            "remember" => revision == 1 && self.expected_predecessor_revision.is_none(),
            "correct" | "forget" => {
                revision > 1 && self.expected_predecessor_revision == Some(revision - 1)
            }
            _ => false,
        };
        if !predecessor_matches
            || self.schema_version != PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION
            || self.namespace != PRODUCTION_COGNITIVE_MUTATION_NAMESPACE
            || self.operation_digest != *operation
            || self.owner_agent_id != writer.owner_agent_id().as_str()
            || self.lease_id != writer.lease_id()
            || self.generation == 0
            || self.generation > writer.generation()
            || self.generation != recorded_generation
        {
            return Err(corrupt().into());
        }
        let expected_operation = production_cognitive_operation_digest_for_context(
            ProductionCognitiveOperationContext {
                grant_digest: &self.authority_grant_digest,
                authority_epoch: self.authority_epoch,
                owner_epoch: self.owner_epoch,
                lease_id: &self.lease_id,
                generation: self.generation,
            },
            &self.mutation_kind,
            &self.input_payload_sha256,
            self.expected_predecessor_revision,
        );
        let canonical = ProductionCognitiveMutationIntentJournalV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE,
            mutation_kind: &self.mutation_kind,
            operation_digest: &self.operation_digest,
            input_payload_sha256: &self.input_payload_sha256,
            expected_predecessor_revision: self.expected_predecessor_revision,
            authority_grant_digest: &self.authority_grant_digest,
            authority_epoch: self.authority_epoch,
            owner_epoch: self.owner_epoch,
            lease_id: &self.lease_id,
            generation: self.generation,
            owner_agent_id: &self.owner_agent_id,
        };
        if expected_operation != *operation
            || serde_json::to_string(&canonical).map_err(unavailable)? != original_json
        {
            return Err(corrupt().into());
        }
        Ok(())
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct InventoryCommit {
    schema_version: u32,
    namespace: String,
    operation_digest: Sha256Digest,
    write_digest: Sha256Digest,
    source_content_sha256: Sha256Digest,
    source_observed_at_unix_seconds: i64,
    memory_id: String,
    memory_revision: u64,
    source_id: String,
    source_revision: u64,
    projection_output_sha256: Sha256Digest,
}

impl InventoryCommit {
    fn verify(
        &self,
        memory_id: &StableMemoryId,
        revision: u64,
        operation: &Sha256Digest,
        original_json: &str,
    ) -> Result<(), ProductionCognitiveReadbackError> {
        if self.schema_version != PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION
            || self.namespace != PRODUCTION_COGNITIVE_MUTATION_NAMESPACE
            || self.operation_digest != *operation
            || self.memory_id != memory_id.as_str()
            || self.memory_revision != revision
            || self.source_revision != 1
        {
            return Err(corrupt().into());
        }
        let canonical = ProductionCognitiveMutationCommitJournalV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE,
            operation_digest: &self.operation_digest,
            write_digest: &self.write_digest,
            source_content_sha256: &self.source_content_sha256,
            source_observed_at_unix_seconds: self.source_observed_at_unix_seconds,
            memory_id: &self.memory_id,
            memory_revision: self.memory_revision,
            source_id: &self.source_id,
            source_revision: self.source_revision,
            projection_output_sha256: &self.projection_output_sha256,
        };
        if serde_json::to_string(&canonical).map_err(unavailable)? != original_json {
            return Err(corrupt().into());
        }
        Ok(())
    }
}

fn verify_canonical_input(
    intent: &InventoryIntent,
    memory: &MemoryRevisionRecord,
    address: &InventoryCellAddressV1,
) -> Result<SourceDraft, ProductionCognitiveReadbackError> {
    if memory.verification != MemoryVerification::Verified || memory.valid_to_unix_seconds.is_some()
    {
        return Err(corrupt().into());
    }
    let (source, digest) = match intent.mutation_kind.as_str() {
        "remember" | "correct" => {
            let record: InventoryCellRecordV1 =
                serde_json::from_str(&memory.content).map_err(|_| corrupt())?;
            if record.address() != *address || memory.lifecycle != MemoryLifecycleState::Active {
                return Err(corrupt().into());
            }
            let mode = match intent.expected_predecessor_revision {
                None => InventoryCellWriteModeV1::Create,
                Some(expected_revision) => InventoryCellWriteModeV1::Correct { expected_revision },
            };
            let (source, draft) = revision_inputs(&memory.scope, &record, mode)?;
            if memory.content != draft.revision.content
                || memory.valid_from_unix_seconds != draft.revision.valid_from_unix_seconds
            {
                return Err(corrupt().into());
            }
            let facts = KgFactSetDraft::default();
            let digest = match mode {
                InventoryCellWriteModeV1::Create => {
                    production_cognitive_input_digest("remember", &source, &(&draft, &facts))?
                }
                InventoryCellWriteModeV1::Correct { .. } => production_cognitive_input_digest(
                    "correct",
                    &source,
                    &(memory.id.memory_id.as_str(), &draft.revision, &facts),
                )?,
            };
            (source, digest)
        }
        "forget" => {
            let MemoryLifecycleState::Tombstoned { reason } = &memory.lifecycle else {
                return Err(corrupt().into());
            };
            if memory.content != "Memory withdrawn by explicit user request." {
                return Err(corrupt().into());
            }
            let expected_revision = intent.expected_predecessor_revision.ok_or_else(corrupt)?;
            let (source, draft) = forget_inputs(
                &memory.scope,
                address,
                expected_revision,
                reason,
                memory.valid_from_unix_seconds,
            )?;
            let digest = production_cognitive_input_digest(
                "forget",
                &source,
                &(memory.id.memory_id.as_str(), &draft),
            )?;
            (source, digest)
        }
        _ => return Err(corrupt().into()),
    };
    if digest != intent.input_payload_sha256 {
        return Err(corrupt().into());
    }
    Ok(source)
}

async fn original_projection(
    transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    memory: &MemoryRevisionRecord,
    commit: &InventoryCommit,
) -> Result<CognitiveProjectionReceipt, ProductionCognitiveReadbackError> {
    let revision = i64::try_from(memory.id.revision).map_err(|_| corrupt())?;
    let rows = sqlx::query(
        "SELECT r.*, s.generation_sha256, s.publication_sha256
         FROM kg_projection_generation_receipts r JOIN kg_projection_generation_semantics s
         ON s.projection_scope = r.projection_scope AND s.generation = r.generation
         WHERE r.projection_scope = ? AND r.trigger_memory_id = ?
         AND r.trigger_memory_revision = ? AND r.output_sha256 = ? LIMIT 2",
    )
    .bind(memory.scope.projection_key())
    .bind(memory.id.memory_id.as_str())
    .bind(revision)
    .bind(commit.projection_output_sha256.as_str())
    .fetch_all(&mut **transaction)
    .await
    .map_err(unavailable)?;
    let [row] = rows.as_slice() else {
        return Err(corrupt().into());
    };
    let digest = |name: &str| -> Result<Sha256Digest, CognitiveStoreError> {
        Sha256Digest::parse(row.try_get::<String, _>(name).map_err(unavailable)?)
            .map_err(CognitiveStoreError::Corrupt)
    };
    let count = |name: &str| -> Result<u64, CognitiveStoreError> {
        u64::try_from(row.try_get::<i64, _>(name).map_err(unavailable)?).map_err(|_| corrupt())
    };
    Ok(CognitiveProjectionReceipt {
        generation: ProjectionGeneration(count("generation")?),
        fact_set_sha256: digest("fact_set_sha256")?,
        input_heads_sha256: digest("input_heads_sha256")?,
        output_sha256: digest("output_sha256")?,
        generation_sha256: digest("generation_sha256")?,
        publication_sha256: digest("publication_sha256")?,
        entity_count: count("entity_count")?,
        relation_count: count("relation_count")?,
        node_count: count("node_count")?,
        edge_count: count("edge_count")?,
    })
}

fn corrupt() -> CognitiveStoreError {
    CognitiveStoreError::Corrupt("inventory original semantic commit binding differs".to_owned())
}
