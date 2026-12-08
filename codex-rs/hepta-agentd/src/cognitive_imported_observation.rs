//! Today's authenticated receipt/import of external observations. No historical
//! execution is re-signed and no native Decision, propensity or Outcome is made.
use super::*;
use crate::IntuitionPolicyLearningSink;
use crate::SemanticPredictionResultV1 as ImportResult;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::path::Path;

#[path = "imported_observation_source.rs"]
mod source;
pub(crate) use source::ImportedExternalSourceV1;
#[path = "imported_observation_dataset.rs"]
mod dataset;
#[path = "imported_observation_wire.rs"]
mod wire;
pub(crate) use dataset::ImportedObservationDatasetEntryV1;
pub(crate) use dataset::ImportedObservationDatasetV1;
#[path = "imported_count_request.rs"]
mod request;
pub(crate) use request::ImportedCountModeV1;
pub(crate) use request::ImportedCountRequestV1;
pub(crate) use request::imported_count_parameter_scope_v1;
#[path = "imported_count_update.rs"]
pub(super) mod update;
#[path = "imported_count_artifact.rs"]
pub(super) mod artifact;
#[cfg(test)]
#[path = "imported_observation_owner_tests.rs"]
mod tests;

/// Real owner handles survive every source-use boundary. Nothing deserialized
/// from a source document can choose this trust or replace the Memory owner.
pub(crate) struct ImportedObservationOwnerV1 {
    memory: Arc<HostCurrentCutMemoryV1>,
    access: CognitiveAccess,
    learning: Arc<IntuitionPolicyLearningSink>,
}
pub(crate) struct PreparedExternalReceptionV1 {
    memory: Arc<HostCurrentCutMemoryV1>,
    learning: Arc<IntuitionPolicyLearningSink>,
    source: ImportedExternalSourceV1,
    payload: String,
}
impl PreparedExternalReceptionV1 {
    pub(crate) fn signing_payload(&self) -> &[u8] {
        self.payload.as_bytes()
    }
}
pub(crate) struct ReceivedExternalObservationV1 {
    pub(crate) body_digest: Digest32,
    pub(crate) source: SourceRevisionId,
    pub(crate) memory: MemoryRevisionRecord,
    pub(crate) journal_postcheck: ImportResult<()>,
    pub(crate) source_postcheck: ImportResult<()>,
}

#[derive(Debug, thiserror::Error)]
#[error(
    "external import stopped during {stage}; original journal and owner require read-only reconciliation: {cause}"
)]
pub(crate) struct PartialExternalImportV1 {
    pub(crate) stage: &'static str,
    pub(crate) known_source: Option<SourceRevisionId>,
    pub(crate) cause: String,
}

impl ImportedObservationOwnerV1 {
    pub(crate) fn new(
        memory: Arc<HostCurrentCutMemoryV1>,
        access: CognitiveAccess,
        learning: Arc<IntuitionPolicyLearningSink>,
    ) -> ImportResult<Self> {
        memory.check_access(&access)?;
        Ok(Self {
            memory,
            access,
            learning,
        })
    }

    pub(crate) async fn prepare(
        &self,
        import_id: StableId,
        source: ImportedExternalSourceV1,
    ) -> ImportResult<PreparedExternalReceptionV1> {
        let mut cut = self.memory.current.lock().await;
        self.memory.require_current(&mut cut)?;
        let now = self.memory.authority.current_unix_milliseconds()?;
        let (distribution, generation) =
            self.learning
                .try_with_writer(|writer| -> ImportResult<_> {
                    writer.verifier().require_current(now)?;
                    Ok((
                        writer.trust_distribution_digest(),
                        writer.trust_generation(),
                    ))
                })??;
        let payload = serde_json::to_string(&wire::Reception {
            schema: wire::RECEPTION.into(),
            fact: "received-and-checked-external-originals".into(),
            import_id: import_id.to_string(),
            memory_owner: self.memory.owner_agent_id().to_string(),
            memory_binding_sha256: self.memory.authority.binding_digest()?.as_str().to_owned(),
            memory_cut_before_sha256: hash(&cut.value)?.as_str().to_owned(),
            source_body_sha256: Digest32::of_bytes(source.body.as_bytes()).to_string(),
            source_kind: source.kind().into(),
            external_operation_sha256: source.operation.to_string(),
            received_at_unix_ms: now,
            trust_distribution_sha256: distribution.to_string(),
            trust_generation: generation,
            native_execution_custody: false,
        })?;
        self.memory.require_current(&mut cut)?;
        Ok(PreparedExternalReceptionV1 {
            memory: self.memory.clone(),
            learning: self.learning.clone(),
            source,
            payload,
        })
    }

    fn authenticate(
        &self,
        envelope: &wire::Envelope,
        receipt: &wire::Reception,
        now: u64,
    ) -> ImportResult<codex_hepta_learning_ledger::VerifiedLearningEvidenceV1> {
        if receipt.memory_owner != self.memory.owner_agent_id().as_str()
            || receipt.memory_binding_sha256 != self.memory.authority.binding_digest()?.as_str()
            || receipt.received_at_unix_ms > now
        {
            return Err("reception belongs to another original owner or future time".into());
        }
        let signed = envelope.observer_evidence.claimed()?;
        if signed.issued_at < receipt.received_at_unix_ms {
            return Err("Observer evidence predates today's actual reception".into());
        }
        self.learning.try_with_writer(|writer| -> ImportResult<_> {
            if writer.trust_distribution_digest().to_string() != receipt.trust_distribution_sha256
                || writer.trust_generation() != receipt.trust_generation
            {
                return Err("reception trust changed; no stale verifier fallback".into());
            }
            Ok(writer.verifier().verify(
                LearningEvidenceRoleV1::Observer,
                &signed,
                envelope.reception_payload.as_bytes(),
                now,
            )?)
        })?
    }

    /// Create-only original reception precedes every mutation. Partial owner
    /// progress stays in this directory; an error never authorizes re-signing,
    /// automatic retry, or claiming that no source/Memory mutation occurred.
    pub(crate) async fn import(
        &self,
        prepared: PreparedExternalReceptionV1,
        evidence: SignedLearningEvidenceV1,
        directory: &Path,
    ) -> ImportResult<ReceivedExternalObservationV1> {
        if !Arc::ptr_eq(&self.memory, &prepared.memory)
            || !Arc::ptr_eq(&self.learning, &prepared.learning)
            || !directory.is_absolute()
        {
            return Err(
                "exact original import owners and explicit new journal directory required".into(),
            );
        }
        let envelope = wire::Envelope {
            schema: wire::OUTER.into(),
            source_body: prepared.source.body,
            reception_payload: prepared.payload,
            observer_evidence: wire::Evidence::original(&evidence)?,
        };
        let bytes = serde_json::to_vec(&envelope)?;
        let (envelope, receipt, _) = wire::decode(&bytes)?;
        {
            let mut cut = self.memory.current.lock().await;
            self.memory.require_current(&mut cut)?;
            if hash(&cut.value)?.as_str() != receipt.memory_cut_before_sha256 {
                return Err("Memory cut changed before original reception admission".into());
            }
            self.authenticate(
                &envelope,
                &receipt,
                self.memory.authority.current_unix_milliseconds()?,
            )?;
        }
        std::fs::create_dir(directory)?;
        std::fs::set_permissions(directory, std::fs::Permissions::from_mode(0o700))?;
        crate::cell_semantic_process::write_new(&directory.join("RECEIVED.json"), &bytes)?;
        File::open(directory)?.sync_all()?;
        let observed = i64::try_from(receipt.received_at_unix_ms / 1000)?;
        let key = format!("external-reception:{}", receipt.import_id);
        let source = self
            .memory
            .append_source(
                &self.access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::FileObservation,
                    event_key: key.clone(),
                    content: bytes.clone(),
                    observed_at_unix_seconds: observed,
                },
            )
            .await
            .map_err(|error| PartialExternalImportV1 {
                stage: "source append (possibly committed)",
                known_source: None,
                cause: error.to_string(),
            })?;
        (|| -> ImportResult<()> {
            crate::cell_semantic_process::write_new(
                &directory.join("SOURCE-APPENDED.json"),
                &serde_json::to_vec(&source)?,
            )?;
            File::open(directory)?.sync_all()?;
            Ok(())
        })()
        .map_err(|error| PartialExternalImportV1 {
            stage: "known source acknowledgement",
            known_source: Some(source.clone()),
            cause: error.to_string(),
        })?;
        let memory = self
            .memory
            .create_memory(
                &self.access,
                &MemoryDraft {
                    stable_key: key,
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: String::from_utf8(bytes.clone())?,
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: observed,
                        valid_to_unix_seconds: None,
                        citations: vec![source.clone()],
                    },
                },
            )
            .await
            .map_err(|error| PartialExternalImportV1 {
                stage: "Memory create (possibly committed)",
                known_source: Some(source.clone()),
                cause: error.to_string(),
            })?;
        let journal_postcheck = (|| -> ImportResult<()> {
            crate::cell_semantic_process::write_new(
                &directory.join("MEMORY-CREATED.json"),
                &serde_json::to_vec(&memory)?,
            )?;
            File::open(directory)?.sync_all()?;
            Ok(())
        })();
        let source_postcheck = async {
            let mut cut = self.memory.current.lock().await;
            self.memory.require_current(&mut cut)?;
            self.authenticate(
                &envelope,
                &receipt,
                self.memory.authority.current_unix_milliseconds()?,
            )
            .map(|_| ())
        }
        .await;
        Ok(ReceivedExternalObservationV1 {
            body_digest: Digest32::of_bytes(&bytes),
            source,
            memory,
            journal_postcheck,
            source_postcheck,
        })
    }
}
