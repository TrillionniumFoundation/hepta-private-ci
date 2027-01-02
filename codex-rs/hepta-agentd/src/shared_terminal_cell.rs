//! Same-host shared Replay consumer for the narrow terminal-cell baseline.
//!
//! Source support is exact: every training decision must cite the granted Memory
//! owner, identity, revision and content. Source and ledger are revalidated at
//! train, load and use; equal text from a different source is not equivalent support.
//! This adapter owns no database, authority issuer, effect executor or live model
//! selection. Laya and multi-source causal training are separate profiles.

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::TerminalCellError;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_terminal_cell_from_owner_v1;
use codex_hepta_bellman_operator::freeze_terminal_cell_from_owner_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::sync::Arc;

use crate::DecisionReplayBindingErrorV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "shared_terminal_bound_training.rs"]
mod bound_training;
#[path = "shared_terminal_retrieval_dataset.rs"]
mod retrieval_dataset;
#[path = "shared_terminal_retrieval_history.rs"]
pub(crate) mod retrieval_history;
#[path = "shared_terminal_retrieval_publication_history.rs"]
mod retrieval_publication_history;
// Keep the original tensor owner inside this replay owner without widening
// the current private source, consumer or purpose fields.
#[path = "shared_memory_training.rs"]
pub(crate) mod shared_memory_training;
use crate::shared_terminal_publication::LoadedPublishedTerminalV1;
use crate::shared_terminal_publication::PreparedTerminalPublicationV1;
use crate::shared_terminal_publication::PublishedTerminalArtifactV1;
use crate::shared_terminal_publication::SharedTerminalPublicationErrorV1;
use bound_training::SharedTerminalSourceRelationV1;
pub use retrieval_dataset::SharedRetrievalDatasetEvidenceV1;
pub use retrieval_dataset::SharedRetrievalDatasetHistoryV1;
pub use retrieval_dataset::SharedRetrievalDatasetV1;
pub use retrieval_dataset::SharedRetrievalOutcomeRelationV1;
pub use retrieval_publication_history::SharedRetrievalPublicationHistoryV1;

#[derive(Debug, thiserror::Error)]
pub enum SharedTerminalCellError {
    #[error("shared source: {0}")]
    Source(#[from] CognitiveStoreError),
    #[error("learning owner: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("terminal cell: {0}")]
    Cell(#[from] TerminalCellError),
    #[error("terminal source relation: {0}")]
    SourceRelation(#[from] DecisionReplayBindingErrorV1),
    #[error("terminal publication: {0}")]
    Publication(#[from] SharedTerminalPublicationErrorV1),
    #[error("terminal publication acknowledged, but current source revalidation failed: {source}")]
    PublicationAcknowledgedSourceUnavailable {
        receipt: Box<ArtifactPublicationReceiptV1>,
        source: Box<SharedTerminalCellError>,
    },
    #[error("shared terminal binding: {0}")]
    Binding(&'static str),
}

impl SharedTerminalCellError {
    /// Durable publication acknowledgement retained after a later source failure.
    pub fn acknowledged_publication_receipt(&self) -> Option<&ArtifactPublicationReceiptV1> {
        match self {
            Self::PublicationAcknowledgedSourceUnavailable { receipt, .. } => Some(receipt),
            Self::Source(_)
            | Self::Ledger(_)
            | Self::Cell(_)
            | Self::SourceRelation(_)
            | Self::Publication(_)
            | Self::Binding(_) => None,
        }
    }
}

/// Immutable candidate with the exact source use and dataset retained for later
/// revalidation. Exposing the artifact does not authorize adoption or an effect.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedTerminalCandidateV1 {
    artifact: TabularOperatorArtifactV1,
    dataset: DatasetSnapshotReceiptV3,
    source: SharedExperienceUseV1,
    source_relation: SharedTerminalSourceRelationV1,
    retrieval_dataset: Option<Box<SharedRetrievalDatasetV1>>,
    retrieval_training_profile: Option<TerminalCellProfileV1>,
    payload_digest: Digest32,
    payload_bytes: u64,
    training_samples: usize,
}

impl SharedTerminalCandidateV1 {
    pub fn artifact(&self) -> &TabularOperatorArtifactV1 {
        &self.artifact
    }

    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }

    pub fn payload_digest(&self) -> Digest32 {
        self.payload_digest
    }

    pub fn payload_bytes(&self) -> u64 {
        self.payload_bytes
    }

    pub fn training_samples(&self) -> usize {
        self.training_samples
    }

    /// Immutable original freeze receipt, including producer and projection cuts.
    pub(crate) fn dataset_receipt(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }

    pub(crate) fn revalidate_ledger(
        &self,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        if self.requires_retrieval_owner() {
            return Err(SharedTerminalCellError::Binding(
                "retrieval candidate requires original retrieval owner",
            ));
        }
        self.revalidate_original_ledger(ledger, now)
    }

    fn revalidate_original_ledger(
        &self,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        ledger.revalidate_dataset_snapshot(&self.dataset, now)?;
        self.source_relation
            .revalidate(&self.source, ledger, &self.dataset, now)
    }

    /// Exact Replay policy revision and source support required in the durable
    /// publication lineage, including any separately signed Decision relation.
    /// This hash contains no shared Memory content.
    pub fn source_use_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.shared-terminal.source-use.v1\0".to_vec();
        bytes.extend_from_slice(self.source.policy_id().as_str().as_bytes());
        bytes.extend_from_slice(&self.source.policy_revision().to_be_bytes());
        bytes.extend_from_slice(self.source.source_support_digest().as_str().as_bytes());
        let original = self
            .source_relation
            .bind_replay_use(Digest32::of_bytes(&bytes));
        self.bind_retrieval_lineage(original)
    }
}

/// A candidate acknowledged by the real artifact owner. It is not a selection
/// or FinalUse token; all source and current-registry checks still apply.
pub struct PublishedSharedTerminalCandidateV1 {
    candidate: SharedTerminalCandidateV1,
    published: PublishedTerminalArtifactV1,
}

impl PublishedSharedTerminalCandidateV1 {
    pub fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        self.published.receipt()
    }
}

/// Read-only consumer of owner-published bytes with a current Replay dependency.
pub struct PublishedSharedTerminalModelV1 {
    candidate: SharedTerminalCandidateV1,
    loaded: LoadedPublishedTerminalV1,
}

/// Loaded read-only baseline whose use still requires current source permission.
pub struct SharedTerminalModelV1 {
    candidate: SharedTerminalCandidateV1,
    loaded: LoadedTabularOperatorV1,
}

/// Native consumer configuration, supplied by the existing owner composition.
/// Caller identity is not inferred from Memory prose or a supplied model payload.
pub struct AgentdSharedReplayHostV1 {
    source: Arc<CognitiveStore>,
    consumer: FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
}

impl AgentdSharedReplayHostV1 {
    pub(crate) fn ridge_memory_owner(&self) -> &Arc<CognitiveStore> {
        &self.source
    }

    pub(crate) fn ridge_host_with_scope(
        &self,
        parameter_scope: String,
    ) -> Result<Self, SharedTerminalCellError> {
        Self::new(
            Arc::clone(&self.source),
            self.consumer.clone(),
            parameter_scope,
            self.consumer.agent_id().clone(),
        )
    }

    /// Require the exact purpose fixed by owner bootstrap. Scope strings have
    /// no implicit family inheritance and a manifest cannot expand this grant.
    pub(crate) fn require_parameter_scope(
        &self,
        expected: &str,
    ) -> Result<(), SharedTerminalCellError> {
        match &self.purpose {
            SharedExperiencePurposeV1::Replay {
                parameter_scope,
                artifact_consumer,
            } if parameter_scope == expected && artifact_consumer == self.consumer.agent_id() => {
                Ok(())
            }
            _ => Err(SharedTerminalCellError::Binding("Replay parameter scope")),
        }
    }

    pub(crate) fn require_native_consumer(
        &self,
        agent_id: &AgentId,
        workspace: &std::path::Path,
    ) -> Result<(), SharedTerminalCellError> {
        if self.consumer.agent_id() != agent_id
            || self.consumer.workspace_sha256()
                != &codex_hepta_memory::workspace_binding_digest(workspace)
        {
            return Err(SharedTerminalCellError::Binding(
                "native consumer workspace",
            ));
        }
        Ok(())
    }

    pub fn new(
        source: Arc<CognitiveStore>,
        consumer: FederationConsumerAccess,
        parameter_scope: String,
        artifact_consumer: AgentId,
    ) -> Result<Self, SharedTerminalCellError> {
        if consumer.agent_id() != &artifact_consumer
            || parameter_scope.trim().is_empty()
            || parameter_scope.len() > 128
            || parameter_scope.as_bytes().contains(&0)
        {
            return Err(SharedTerminalCellError::Binding("parameter scope"));
        }
        Ok(Self {
            source,
            consumer,
            purpose: SharedExperiencePurposeV1::Replay {
                parameter_scope,
                artifact_consumer,
            },
        })
    }

    pub fn consumer_agent_id(&self) -> &AgentId {
        self.consumer.agent_id()
    }

    pub async fn train(
        &self,
        policy_id: &Sha256Digest,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: TerminalCellProfileV1,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        let source = self.read_source(policy_id).await?;
        let candidate = Self::fit_from_source(source, ledger, dataset, profile, now)?;
        self.revalidate(&candidate, ledger, now).await?;
        Ok(candidate)
    }

    pub(crate) async fn training_source(
        &self,
        policy_id: &Sha256Digest,
    ) -> Result<SharedExperienceUseV1, SharedTerminalCellError> {
        self.read_source(policy_id).await
    }

    pub(crate) async fn read_source(
        &self,
        policy_id: &Sha256Digest,
    ) -> Result<SharedExperienceUseV1, SharedTerminalCellError> {
        Ok(self
            .source
            .read_shared_experience(&self.consumer, policy_id, &self.purpose)
            .await?)
    }

    pub(crate) fn fit_from_source(
        source: SharedExperienceUseV1,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: TerminalCellProfileV1,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        let support: Digest32 = source
            .source_support_digest()
            .as_str()
            .parse()
            .map_err(|_| SharedTerminalCellError::Binding("source digest"))?;
        // Check the terminal profile's bounded dataset before materializing records.
        let frozen = freeze_terminal_cell_from_owner_v1(ledger, dataset, profile, now)?;
        let records = ledger.read_dataset_records(dataset, now)?;
        // This baseline admits one complete support root, not arbitrary mixed data
        // whose training permissions are hidden behind an aggregate digest.
        if records.iter().any(|record| {
            matches!(
                &record.event, LedgerEvent::AuthenticatedDecisionV2(value)
                    if value.support_digest != support
            )
        }) {
            return Err(SharedTerminalCellError::Binding("decision source support"));
        }
        let training_samples = frozen.sample_count();
        let artifact = fit_terminal_cell_from_owner_v1(ledger, frozen, now)?;
        SharedTerminalCandidateV1::from_artifact(
            artifact,
            dataset,
            source,
            SharedTerminalSourceRelationV1::LegacyDirect,
            training_samples,
        )
    }

    /// Publish the trained bytes through the existing durable owner, using an
    /// independently supplied signed head. No authority or signer is created here.
    pub async fn publish(
        &self,
        candidate: SharedTerminalCandidateV1,
        ledger: &LedgerWriter,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<PublishedSharedTerminalCandidateV1, SharedTerminalCellError> {
        let clock = SharedTerminalClockV1::Fixed(request.now);
        self.publish_with_ledger_check(candidate, owner, request, clock, |candidate, now| {
            candidate.revalidate_ledger(ledger, now)
        })
        .await
    }

    pub(crate) async fn publish_with_ledger_check<F>(
        &self,
        candidate: SharedTerminalCandidateV1,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
        clock: SharedTerminalClockV1,
        mut check_ledger: F,
    ) -> Result<PublishedSharedTerminalCandidateV1, SharedTerminalCellError>
    where
        F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), SharedTerminalCellError>,
    {
        let prepared = PreparedTerminalPublicationV1::prepare(
            &candidate.artifact,
            candidate.source_use_digest(),
            request,
        )?;
        if let Err(source) = self
            .revalidate_with_ledger_check(&candidate, clock, &mut check_ledger)
            .await
        {
            return match prepared.acknowledged_receipt(owner)? {
                Some(receipt) => Err(
                    SharedTerminalCellError::PublicationAcknowledgedSourceUnavailable {
                        receipt: Box::new(receipt),
                        source: Box::new(source),
                    },
                ),
                None => Err(source),
            };
        }
        let now = clock.now()?;
        let mut publication_clock = || {
            clock.now().map_err(|_| {
                codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError::ClockUnavailable
            })
        };
        let published = if candidate.requires_retrieval_owner() {
            prepared.publish_retaining_history(owner, now, &mut publication_clock)?
        } else {
            prepared.publish(owner, now, &mut publication_clock)?
        };
        // If source permission changes during publication, keep the durable
        // owner's truthful result but do not return a usable consumer handle.
        self.revalidate_with_ledger_check(&candidate, clock, &mut check_ledger)
            .await
            .map_err(|source| {
                SharedTerminalCellError::PublicationAcknowledgedSourceUnavailable {
                    receipt: Box::new(published.receipt().clone()),
                    source: Box::new(source),
                }
            })?;
        Ok(PublishedSharedTerminalCandidateV1 {
            candidate,
            published,
        })
    }

    pub(crate) async fn publish_with_history_and_ledger_check<F>(
        &self,
        candidate: SharedTerminalCandidateV1,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
        history: &retrieval_history::RetrievalHistoryConfiguration,
        clock: SharedTerminalClockV1,
        mut check_ledger: F,
    ) -> Result<PublishedSharedTerminalCandidateV1, SharedTerminalCellError>
    where
        F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), SharedTerminalCellError>,
    {
        if !history.enabled || !candidate.requires_retrieval_owner() {
            return self
                .publish_with_ledger_check(candidate, owner, request, clock, check_ledger)
                .await;
        }
        let operation_id = request.operation_id.clone();
        let prepared = PreparedTerminalPublicationV1::prepare(
            &candidate.artifact,
            candidate.source_use_digest(),
            request,
        )
        .map_err(
            |source| match Self::stored_acknowledgment(owner, &operation_id) {
                Some(receipt) => {
                    SharedTerminalCellError::PublicationAcknowledgedSourceUnavailable {
                        receipt: Box::new(receipt),
                        source: Box::new(source.into()),
                    }
                }
                None => source.into(),
            },
        )?;
        if let Err(source) = self
            .revalidate_with_ledger_check(&candidate, clock, &mut check_ledger)
            .await
        {
            return Err(Self::publication_error(
                prepared.request(),
                owner,
                history.enabled,
                source,
            ));
        }
        let persisted_at = if history.enabled && candidate.requires_retrieval_owner() {
            let prepared_at = clock.now().map_err(|source| {
                Self::publication_error(prepared.request(), owner, true, source)
            })?;
            let original_time = retrieval_history::retain(
                &candidate,
                owner,
                self.consumer.agent_id(),
                prepared.request(),
                prepared_at,
            )
            .map_err(|source| Self::publication_error(prepared.request(), owner, true, source))?;
            history.after_persist().map_err(|source| {
                Self::publication_error(prepared.request(), owner, true, source)
            })?;
            // Synchronization can cross expiry or withdrawal. Repeat the original
            // live Memory/dual-Ledger/admission checks after the durable write.
            if let Err(source) = self
                .revalidate_with_ledger_check(&candidate, clock, &mut check_ledger)
                .await
            {
                return Err(Self::publication_error(
                    prepared.request(),
                    owner,
                    true,
                    source,
                ));
            }
            Some(original_time)
        } else {
            None
        };
        let original_request = prepared.request().clone();
        let now = clock.now().map_err(|source| {
            Self::publication_error(&original_request, owner, history.enabled, source)
        })?;
        let mut publication_clock = || {
            clock.now().map_err(|_| {
                codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError::ClockUnavailable
            })
        };
        let published = if let Some(prepared_at) = persisted_at {
            prepared.publish_with_persisted_history(owner, now, prepared_at, &mut publication_clock)
        } else if candidate.requires_retrieval_owner() {
            prepared.publish_retaining_history(owner, now, &mut publication_clock)
        } else {
            prepared.publish(owner, now, &mut publication_clock)
        }
        .map_err(|source| {
            Self::publication_error(&original_request, owner, history.enabled, source.into())
        })?;
        self.revalidate_with_ledger_check(&candidate, clock, &mut check_ledger)
            .await
            .map_err(|source| {
                SharedTerminalCellError::PublicationAcknowledgedSourceUnavailable {
                    receipt: Box::new(published.receipt().clone()),
                    source: Box::new(source),
                }
            })?;
        Ok(PublishedSharedTerminalCandidateV1 {
            candidate,
            published,
        })
    }

    fn publication_error(
        request: &LearningArtifactPublishRequestV1,
        owner: &LearningArtifactOwnerService,
        history_enabled: bool,
        source: SharedTerminalCellError,
    ) -> SharedTerminalCellError {
        let receipt = match owner.acknowledged_publication_receipt(request) {
            Ok(Some(receipt)) => receipt,
            current => {
                let original = history_enabled
                    .then(|| Self::stored_acknowledgment(owner, &request.operation_id))
                    .flatten();
                match original {
                    Some(receipt) => receipt,
                    None => {
                        return match current {
                            Ok(_) => source,
                            Err(error) => SharedTerminalPublicationErrorV1::from(error).into(),
                        };
                    }
                }
            }
        };
        SharedTerminalCellError::PublicationAcknowledgedSourceUnavailable {
            receipt: Box::new(receipt),
            source: Box::new(source),
        }
    }

    fn stored_acknowledgment(
        owner: &LearningArtifactOwnerService,
        operation_id: &StableId,
    ) -> Option<ArtifactPublicationReceiptV1> {
        let saved = owner.publication_history(operation_id).ok().flatten()?;
        if &saved.binding().operation_id != operation_id {
            return None;
        }
        let history = SharedRetrievalPublicationHistoryV1::decode(saved.bytes()).ok()?;
        if history.operation_id() != operation_id {
            return None;
        }
        let receipt = history.original_acknowledgment(owner).ok()?;
        (&receipt.operation_id == operation_id).then_some(receipt)
    }

    /// Reopen the actual published snapshot and payload. The V2 manifest, its
    /// dataset provenance and the original Replay use remain distinct pins.
    pub async fn load_published(
        &self,
        publication: PublishedSharedTerminalCandidateV1,
        ledger: &LedgerWriter,
        snapshot: std::fs::File,
        payload: std::fs::File,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<PublishedSharedTerminalModelV1, SharedTerminalCellError> {
        self.load_with_ledger_check(
            publication,
            snapshot,
            payload,
            owner,
            SharedTerminalClockV1::Fixed(now),
            |candidate, now| candidate.revalidate_ledger(ledger, now),
        )
        .await
    }

    pub(crate) async fn load_with_ledger_check<F>(
        &self,
        publication: PublishedSharedTerminalCandidateV1,
        snapshot: std::fs::File,
        payload: std::fs::File,
        owner: &LearningArtifactOwnerService,
        clock: SharedTerminalClockV1,
        mut check_ledger: F,
    ) -> Result<PublishedSharedTerminalModelV1, SharedTerminalCellError>
    where
        F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), SharedTerminalCellError>,
    {
        self.revalidate_with_ledger_check(&publication.candidate, clock, &mut check_ledger)
            .await?;
        let now = clock.now()?;
        let current = if publication.published.requires_anchored_owner() {
            owner.anchored_current_registry_view(now)
        } else {
            owner.current_registry_view(now)
        }
        .map_err(SharedTerminalPublicationErrorV1::from)?;
        let mut loaded = publication
            .published
            .load(snapshot, payload, current, now)?;
        self.revalidate_with_ledger_check(&publication.candidate, clock, &mut check_ledger)
            .await?;
        loaded.revalidate_anchored_owner(owner, clock.now()?)?;
        Ok(PublishedSharedTerminalModelV1 {
            candidate: publication.candidate,
            loaded,
        })
    }

    pub async fn predict_published(
        &self,
        model: &mut PublishedSharedTerminalModelV1,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        sensor: &StableId,
        action: &StableId,
        now: u64,
    ) -> Result<TabularOperatorPredictionV1, SharedTerminalCellError> {
        self.predict_with_ledger_check(
            model,
            owner,
            sensor,
            action,
            SharedTerminalClockV1::Fixed(now),
            |candidate, now| candidate.revalidate_ledger(ledger, now),
        )
        .await
    }

    pub(crate) async fn predict_with_ledger_check<F>(
        &self,
        model: &mut PublishedSharedTerminalModelV1,
        owner: &LearningArtifactOwnerService,
        sensor: &StableId,
        action: &StableId,
        clock: SharedTerminalClockV1,
        mut check_ledger: F,
    ) -> Result<TabularOperatorPredictionV1, SharedTerminalCellError>
    where
        F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), SharedTerminalCellError>,
    {
        if let Err(error) = self
            .revalidate_with_ledger_check(&model.candidate, clock, &mut check_ledger)
            .await
        {
            model.loaded.close();
            return Err(error);
        }
        let now = match clock.now() {
            Ok(now) => now,
            Err(error) => {
                model.loaded.close();
                return Err(error);
            }
        };
        let current_result = if model.loaded.requires_anchored_owner() {
            owner.anchored_current_registry_view(now)
        } else {
            owner.current_registry_view(now)
        };
        let current = match current_result {
            Ok(current) => current,
            Err(error) => {
                model.loaded.close();
                return Err(SharedTerminalPublicationErrorV1::from(error).into());
            }
        };
        Ok(model.loaded.predict(current, sensor, action, now)?)
    }

    /// Load bytes supplied by the existing artifact resolver. Exact expected bytes,
    /// generation and source lineage are checked; this does not select a release.
    pub async fn load(
        &self,
        candidate: SharedTerminalCandidateV1,
        ledger: &LedgerWriter,
        registry: &ArtifactRegistry,
        payload: &[u8],
        now: u64,
    ) -> Result<SharedTerminalModelV1, SharedTerminalCellError> {
        self.revalidate(&candidate, ledger, now).await?;
        Self::validate_registry(&candidate, registry)?;
        let expected = encode_tabular_payload_v1(&candidate.artifact)
            .map_err(|_| SharedTerminalCellError::Binding("artifact encoding"))?;
        if payload != expected {
            return Err(SharedTerminalCellError::Binding("artifact payload"));
        }
        let artifact = &candidate.artifact;
        let pin = TabularPayloadPinV1 {
            payload_digest: Digest32::of_bytes(payload),
            artifact_digest: artifact.artifact_digest,
            objective_digest: artifact.objective_digest,
            dataset_digest: artifact.dataset_digest,
            sensor_core_digest: artifact.sensor_core_digest,
            training_profile_digest: artifact.training_profile_digest,
            generation: artifact.generation,
        };
        let loaded = LoadedTabularOperatorV1::from_pinned_payload(payload, &pin)
            .map_err(|_| SharedTerminalCellError::Binding("artifact pin"))?;
        Ok(SharedTerminalModelV1 { candidate, loaded })
    }

    pub async fn predict(
        &self,
        model: &SharedTerminalModelV1,
        ledger: &LedgerWriter,
        registry: &ArtifactRegistry,
        sensor: &StableId,
        action: &StableId,
        now: u64,
    ) -> Result<TabularOperatorPredictionV1, SharedTerminalCellError> {
        self.revalidate(&model.candidate, ledger, now).await?;
        Self::validate_registry(&model.candidate, registry)?;
        model
            .loaded
            .predict(sensor, action)
            .map_err(|_| SharedTerminalCellError::Binding("prediction cell"))
    }

    fn validate_registry(
        candidate: &SharedTerminalCandidateV1,
        registry: &ArtifactRegistry,
    ) -> Result<(), SharedTerminalCellError> {
        let artifact = &candidate.artifact;
        let manifest = registry
            .manifest(&artifact.artifact_id)
            .ok_or(SharedTerminalCellError::Binding("artifact not registered"))?;
        if !registry.is_eligible(&artifact.artifact_id)
            || manifest.kind != ArtifactKind::Policy
            || manifest.generation != artifact.generation
            || manifest.objective_digest != artifact.objective_digest
            || manifest.support_digest != artifact.dataset_digest
            || manifest.compatibility_digest != artifact.training_profile_digest
            || manifest.producer_id != artifact.producer_id
        {
            return Err(SharedTerminalCellError::Binding(
                "artifact revoked or incompatible",
            ));
        }
        if manifest.content_digest != candidate.payload_digest
            || manifest.encoded_size_bytes != candidate.payload_bytes
        {
            return Err(SharedTerminalCellError::Binding(
                "artifact manifest payload",
            ));
        }
        Ok(())
    }

    pub(crate) async fn revalidate_training_source(
        &self,
        source: &SharedExperienceUseV1,
    ) -> Result<(), SharedTerminalCellError> {
        let current = self.training_source(source.policy_id()).await?;
        if &current != source {
            return Err(SharedTerminalCellError::Binding("source use changed"));
        }
        Ok(())
    }

    pub(crate) async fn revalidate_source(
        &self,
        candidate: &SharedTerminalCandidateV1,
    ) -> Result<(), SharedTerminalCellError> {
        self.revalidate_training_source(&candidate.source).await
    }

    async fn revalidate(
        &self,
        candidate: &SharedTerminalCandidateV1,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        self.revalidate_with_ledger_check(
            candidate,
            SharedTerminalClockV1::Fixed(now),
            &mut |candidate, now| candidate.revalidate_ledger(ledger, now),
        )
        .await
    }

    /// Await Memory before a short synchronous owner callback. The callback
    /// cannot return a guard/future. Native time is sampled after the await.
    pub(crate) async fn revalidate_with_ledger_check<F>(
        &self,
        candidate: &SharedTerminalCandidateV1,
        clock: SharedTerminalClockV1,
        check_ledger: &mut F,
    ) -> Result<(), SharedTerminalCellError>
    where
        F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), SharedTerminalCellError>,
    {
        let current = self.read_source(candidate.source.policy_id()).await?;
        if current != candidate.source {
            return Err(SharedTerminalCellError::Binding("source use changed"));
        }
        check_ledger(candidate, clock.now()?)
    }
}
