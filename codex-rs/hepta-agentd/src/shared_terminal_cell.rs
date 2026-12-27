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
#[path = "shared_memory_training.rs"]
mod memory_training;
use crate::shared_terminal_publication::LoadedPublishedTerminalV1;
use crate::shared_terminal_publication::PreparedTerminalPublicationV1;
use crate::shared_terminal_publication::PublishedTerminalArtifactV1;
use crate::shared_terminal_publication::SharedTerminalPublicationErrorV1;
use bound_training::SharedTerminalSourceRelationV1;
pub use memory_training::MemoryServingHandleV1;
pub use memory_training::MemoryServingOwnerHandlesV1;
pub use memory_training::MemoryServingQualificationV1;
pub use memory_training::SelectedMemoryServiceV1;
pub use memory_training::SelectedMemoryTensorModelV1;
pub use memory_training::SharedMemoryTensorCandidateV1;
pub use memory_training::SharedMemoryTensorModelV1;
pub use memory_training::SharedMemoryTrainingError;
pub use memory_training::SharedMemoryTrainingV1;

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

    /// Count of owner-derived training samples admitted by the frozen profile.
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
        self.source_relation
            .bind_replay_use(Digest32::of_bytes(&bytes))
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
#[derive(Clone)]
pub struct AgentdSharedReplayHostV1 {
    source: Arc<CognitiveStore>,
    consumer: FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
    original_writer: Option<Arc<codex_hepta_memory::ProductionDurableWriter>>,
}

impl AgentdSharedReplayHostV1 {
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
            original_writer: None,
        })
    }

    /// Only the original product-host factory supplies this recovered Memory
    /// object and its retained writer. Path equality alone grants no access.
    #[cfg(target_os = "linux")]
    pub(crate) fn from_original_production_owner(
        source: Arc<CognitiveStore>,
        consumer: FederationConsumerAccess,
        parameter_scope: String,
        artifact_consumer: AgentId,
        writer: Arc<codex_hepta_memory::ProductionDurableWriter>,
    ) -> Result<Self, SharedTerminalCellError> {
        if writer.owner_agent_id() != source.owner_agent_id()
            || writer.database_path() != source.path()
        {
            return Err(SharedTerminalCellError::Binding("original Memory writer"));
        }
        let mut replay = Self::new(source, consumer, parameter_scope, artifact_consumer)?;
        replay.original_writer = Some(writer);
        Ok(replay)
    }

    async fn require_original_writer(&self) -> Result<(), SharedTerminalCellError> {
        if let Some(writer) = self.original_writer.as_ref() {
            writer.verify_current_authority().await.map_err(|_| {
                SharedTerminalCellError::Binding("original production writer is not current")
            })?;
        }
        Ok(())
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
        let source = self.training_source(policy_id).await?;
        let candidate = Self::fit_from_source(source, ledger, dataset, profile, now)?;
        self.revalidate(&candidate, ledger, now).await?;
        Ok(candidate)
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

    pub(crate) async fn training_source(
        &self,
        policy_id: &Sha256Digest,
    ) -> Result<SharedExperienceUseV1, SharedTerminalCellError> {
        self.require_original_writer().await?;
        let source = self.read_source(policy_id).await?;
        self.require_original_writer().await?;
        Ok(source)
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
        let published = prepared.publish(owner, clock.now()?)?;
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
        let current = owner
            .current_registry_view(now)
            .map_err(SharedTerminalPublicationErrorV1::from)?;
        let loaded = publication
            .published
            .load(snapshot, payload, current, now)?;
        self.revalidate_with_ledger_check(&publication.candidate, clock, &mut check_ledger)
            .await?;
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
        let current = match owner.current_registry_view(now) {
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
        self.revalidate_source(candidate).await?;
        check_ledger(candidate, clock.now()?)
    }
}
