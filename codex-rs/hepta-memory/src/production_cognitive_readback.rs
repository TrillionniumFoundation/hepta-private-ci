//! Exact historical readback, never a source-use or mutation capability.
//!
//! Tokens are prepared before a write. A missing admission describes only the
//! observed SQLite cut; it does not prove that no in-flight write can commit.
//! Reopen requires the same lease ID and the original authenticated store cut.
//! A legal successor can read a terminal predecessor through the original lease
//! rules. A different lease is rejected, never treated as a missing mutation.
//! Legacy terminal events without the private atomic marker are explicitly
//! unproven. Neither generic reconciliation nor migration can backfill proof.

use super::*;
use crate::CognitiveProjectionReceipt;
use crate::MemoryRevisionId;
use crate::ProjectionGeneration;
use crate::SourceEventId;
use crate::SourceRevisionId;
use crate::cognitive_memory_store::decode_revision;
use crate::cognitive_store::decode_scope;
use crate::cognitive_store::unavailable;
use sqlx::Row;

/// Untrusted, serializable historical coordinates. Possession grants nothing.
/// The actual owner checks every field against its original journal and rows.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ProductionCognitiveMutationQueryV1 {
    pub schema_version: u32,
    pub owner_agent_id: AgentId,
    pub lease_id: String,
    pub generation: u64,
    pub authority_grant_digest: Sha256Digest,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub operation_digest: Sha256Digest,
    pub input_payload_sha256: Sha256Digest,
    pub source_content_sha256: Sha256Digest,
    pub source_observed_at_unix_seconds: i64,
    pub memory_id: String,
    pub source_id: String,
}

/// Readback of an original committed mutation. Contains no source text and no
/// current eligibility statement. Later correction/revocation does not erase it.
/// This is distinct from the full original mutation receipt and a Replay grant.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct ProductionCognitiveCommitAcknowledgementV1 {
    pub query: ProductionCognitiveMutationQueryV1,
    pub memory: MemoryRevisionId,
    pub source: SourceRevisionId,
    pub provenance_event_id: String,
    pub provenance_outbox_id: String,
    pub provenance_commit_event_id: String,
    pub write_digest: Sha256Digest,
    pub projection_output_sha256: Sha256Digest,
}

/// Historical observation failures do not change the original mutation API.
#[derive(Debug, thiserror::Error)]
pub enum ProductionCognitiveReadbackError {
    #[error(transparent)]
    Authority(#[from] ProductionWriterError),
    #[error(transparent)]
    Store(#[from] CognitiveStoreError),
    #[error("historical semantic commit has no atomic provenance marker")]
    UnprovenHistoricalCommit,
}

pub type ProductionCognitiveQueryFuture<'a> = Pin<
    Box<
        dyn Future<
                Output = Result<
                    ProductionCognitiveMutationQueryV1,
                    ProductionCognitiveMutationError,
                >,
            > + Send
            + 'a,
    >,
>;
pub type ProductionCognitiveReadFuture<'a> = Pin<
    Box<
        dyn Future<
                Output = Result<
                    Option<ProductionCognitiveCommitAcknowledgementV1>,
                    ProductionCognitiveReadbackError,
                >,
            > + Send
            + 'a,
    >,
>;

impl ProductionCognitiveMutationCapability {
    pub(super) async fn prepare_remember_readback(
        &self,
        access: &CognitiveAccess,
        source: &SourceDraft,
        draft: &MemoryDraft,
        facts: &KgFactSetDraft,
    ) -> Result<ProductionCognitiveMutationQueryV1, ProductionCognitiveMutationError> {
        self.writer.verify_current_authority().await?;
        self.writer.store().authorize(access, &source.scope)?;
        self.writer
            .store()
            .authorize(access, &draft.revision.scope)?;
        crate::cognitive_store::validate_key(&source.event_key, "source event key")?;
        crate::cognitive_store::validate_key(&draft.stable_key, "stable memory key")?;
        crate::cognitive_memory_store::validate_revision_draft(&draft.revision)?;
        if source.scope != draft.revision.scope
            || source.content != draft.revision.content.as_bytes()
        {
            return Err(CognitiveStoreError::Invalid(
                "remember source/content binding differs".into(),
            )
            .into());
        }
        let prepared = self.prepare_semantic_mutation(
            "remember",
            source,
            /*expected_predecessor_revision*/ None,
            &(draft, facts),
        )?;
        Ok(ProductionCognitiveMutationQueryV1 {
            schema_version: 1,
            owner_agent_id: self.writer.owner_agent_id().clone(),
            lease_id: self.writer.lease_id().to_owned(),
            generation: self.writer.generation(),
            authority_grant_digest: self.writer.authority.grant_digest.clone(),
            authority_epoch: self.writer.authority.authority_epoch,
            owner_epoch: self.writer.authority.owner_epoch,
            operation_digest: prepared.operation_digest,
            input_payload_sha256: prepared.input_payload_sha256,
            source_content_sha256: prepared.source_content_sha256,
            source_observed_at_unix_seconds: source.observed_at_unix_seconds,
            memory_id: StableMemoryId::for_key(
                self.writer.owner_agent_id(),
                &draft.revision.scope,
                &draft.stable_key,
            )
            .as_str()
            .to_owned(),
            source_id: SourceEventId::for_event(
                self.writer.owner_agent_id(),
                &source.scope,
                source.kind,
                &source.event_key,
            )
            .as_str()
            .to_owned(),
        })
    }

    pub(super) async fn read_remember_readback(
        &self,
        access: &CognitiveAccess,
        query: &ProductionCognitiveMutationQueryV1,
    ) -> Result<Option<ProductionCognitiveCommitAcknowledgementV1>, ProductionCognitiveReadbackError>
    {
        self.writer.verify_current_authority().await?;
        if query.schema_version != 1
            || query.owner_agent_id != *self.writer.owner_agent_id()
            || access.agent_id() != self.writer.owner_agent_id()
            || query.lease_id != self.writer.lease_id()
            || query.generation == 0
            || query.generation > self.writer.generation()
        {
            return Err(ProductionWriterError::StaleReceipt.into());
        }
        let operation = production_cognitive_operation_digest_for_context(
            ProductionCognitiveOperationContext {
                grant_digest: &query.authority_grant_digest,
                authority_epoch: query.authority_epoch,
                owner_epoch: query.owner_epoch,
                lease_id: &query.lease_id,
                generation: query.generation,
            },
            "remember",
            &query.input_payload_sha256,
            /*expected_predecessor_revision*/ None,
        );
        if operation != query.operation_digest {
            return Err(ProductionWriterError::StaleReceipt.into());
        }
        let source = SourceRevisionId::new(
            SourceEventId::parse(query.source_id.clone()).map_err(CognitiveStoreError::Invalid)?,
        );
        let memory_id =
            StableMemoryId::parse(&query.memory_id).map_err(CognitiveStoreError::Invalid)?;
        let expected_intent = serde_json::to_string(&ProductionCognitiveMutationIntentJournalV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE,
            mutation_kind: "remember",
            operation_digest: &query.operation_digest,
            input_payload_sha256: &query.input_payload_sha256,
            expected_predecessor_revision: None,
            authority_grant_digest: &query.authority_grant_digest,
            authority_epoch: query.authority_epoch,
            owner_epoch: query.owner_epoch,
            lease_id: &query.lease_id,
            generation: query.generation,
            owner_agent_id: query.owner_agent_id.as_str(),
        })
        .map_err(|_| ProductionWriterError::StaleReceipt)?;
        let mut transaction = self
            .writer
            .store()
            .pool
            .begin()
            .await
            .map_err(unavailable)?;
        let occurrence = format!("cognitive-mutation:{}", query.operation_digest.as_str());
        let Some(record) = self
            .writer
            .lease
            .read_committed_occurrence_in_transaction(
                &mut transaction,
                &occurrence,
                PRODUCTION_COGNITIVE_MUTATION_TOPIC,
            )
            .await
            .map_err(ProductionWriterError::from)?
        else {
            transaction.commit().await.map_err(unavailable)?;
            return Ok(None);
        };
        let commit: RememberCommit =
            serde_json::from_str(&record.commit_json).map_err(|_| corrupt_readback())?;
        if record.generation != query.generation
            || record.intent_json != expected_intent
            || commit.schema_version != PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION
            || commit.namespace != PRODUCTION_COGNITIVE_MUTATION_NAMESPACE
            || commit.operation_digest != query.operation_digest
            || commit.source_content_sha256 != query.source_content_sha256
            || commit.source_observed_at_unix_seconds != query.source_observed_at_unix_seconds
            || commit.memory_id != query.memory_id
            || commit.memory_revision != 1
            || commit.source_id != query.source_id
            || commit.source_revision != 1
        {
            return Err(ProductionWriterError::StaleReceipt.into());
        }
        let row = sqlx::query("SELECT * FROM memory_revisions WHERE memory_id = ? AND revision = 1 AND owner_agent_id = ?")
            .bind(memory_id.as_str()).bind(self.writer.owner_agent_id().as_str())
            .fetch_optional(&mut *transaction).await.map_err(unavailable)?
            .ok_or_else(corrupt_readback)?;
        let scope = decode_scope(&row)?;
        self.writer.store().authorize(access, &scope)?;
        let memory = decode_revision(&mut transaction, row, scope).await?;
        let citation = self
            .writer
            .store()
            .read_citation_tx(&mut transaction, access, &source)
            .await?;
        if memory.citations.first() != Some(&source)
            || citation.scope != memory.scope
            || memory.content.as_bytes() != citation.content.as_slice()
            || citation.content_sha256 != query.source_content_sha256
            || citation.observed_at_unix_seconds != query.source_observed_at_unix_seconds
        {
            return Err(corrupt_readback().into());
        }
        // Immutable per-generation receipts survive later heads and tombstones.
        let rows = sqlx::query(
            "SELECT r.*, s.generation_sha256, s.publication_sha256
            FROM kg_projection_generation_receipts r JOIN kg_projection_generation_semantics s
            ON s.projection_scope = r.projection_scope AND s.generation = r.generation
            WHERE r.projection_scope = ? AND r.trigger_memory_id = ?
              AND r.trigger_memory_revision = 1 AND r.output_sha256 = ? LIMIT 2",
        )
        .bind(memory.scope.projection_key())
        .bind(memory_id.as_str())
        .bind(commit.projection_output_sha256.as_str())
        .fetch_all(&mut *transaction)
        .await
        .map_err(unavailable)?;
        let [row] = rows.as_slice() else {
            return Err(corrupt_readback().into());
        };
        let digest = |name: &str| -> Result<Sha256Digest, CognitiveStoreError> {
            Sha256Digest::parse(row.try_get::<String, _>(name).map_err(unavailable)?)
                .map_err(CognitiveStoreError::Corrupt)
        };
        let count = |name: &str| -> Result<u64, CognitiveStoreError> {
            u64::try_from(row.try_get::<i64, _>(name).map_err(unavailable)?)
                .map_err(|_| corrupt_readback())
        };
        let write = CognitiveWriteReceipt {
            memory,
            source: source.clone(),
            projection: CognitiveProjectionReceipt {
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
            },
        };
        if production_cognitive_write_digest(&write)? != commit.write_digest {
            return Err(corrupt_readback().into());
        }
        let mut receipt = ProductionCognitiveMutationReceiptV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE.to_owned(),
            mutation_kind: "remember".to_owned(),
            operation_digest: query.operation_digest.clone(),
            input_payload_sha256: query.input_payload_sha256.clone(),
            source_content_sha256: query.source_content_sha256.clone(),
            source_observed_at_unix_seconds: query.source_observed_at_unix_seconds,
            expected_predecessor_revision: None,
            owner_agent_id: query.owner_agent_id.clone(),
            authority_grant_digest: query.authority_grant_digest.clone(),
            authority_epoch: query.authority_epoch,
            owner_epoch: query.owner_epoch,
            lease_id: query.lease_id.clone(),
            generation: query.generation,
            provenance_event_id: record.event_id,
            provenance_outbox_id: record.outbox_id,
            provenance_commit_event_id: record.commit_event_id,
            write_digest: commit.write_digest,
            write,
            receipt_sha256: Sha256Digest::for_bytes(b"pending"),
            external_effect: false,
        };
        receipt.receipt_sha256 = receipt.compute_receipt_sha256();
        super::cognitive_marker::verify_in_transaction(&mut transaction, &receipt).await?;
        transaction.commit().await.map_err(unavailable)?;
        Ok(Some(ProductionCognitiveCommitAcknowledgementV1 {
            query: query.clone(),
            memory: receipt.write.memory.id,
            source,
            provenance_event_id: receipt.provenance_event_id,
            provenance_outbox_id: receipt.provenance_outbox_id,
            provenance_commit_event_id: receipt.provenance_commit_event_id,
            write_digest: receipt.write_digest,
            projection_output_sha256: commit.projection_output_sha256,
        }))
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RememberCommit {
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

fn corrupt_readback() -> CognitiveStoreError {
    CognitiveStoreError::Corrupt("semantic mutation historical readback binding differs".into())
}
