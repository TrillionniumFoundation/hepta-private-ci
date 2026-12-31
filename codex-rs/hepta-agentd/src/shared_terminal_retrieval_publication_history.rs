//! Historical retrieval publication claims, never a live owner capability.
//! Recovery rebuilds the original pure training result and reads the original
//! ACK. It cannot publish, select, activate, or restore a cached model handle.

use std::collections::BTreeSet;

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;

use super::AgentdSharedReplayHostV1;
use super::PublishedSharedTerminalCandidateV1;
use super::SharedRetrievalDatasetHistoryV1;
use super::SharedRetrievalDatasetV1;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError;
use super::SharedTerminalSourceRelationV1;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_terminal_publication::PreparedTerminalPublicationV1;
use crate::shared_terminal_publication::PublishedTerminalArtifactV1;
use crate::shared_terminal_publication::SharedTerminalPublicationErrorV1;

#[path = "shared_terminal_retrieval_publication_wire.rs"]
mod wire;

const MAGIC: &[u8; 8] = b"HRTART01";
const HEADER_BYTES: usize = 32;
const CHECKSUM_BYTES: usize = 32;
const MAX_HISTORY_BYTES: usize = 16 * 1024 * 1024;
const MAX_METADATA_BYTES: usize = 512 * 1024;
const MAX_PAYLOAD_BYTES: usize = 1024 * 1024;
const MAX_BINDINGS: usize = 128;

/// Bounded, untrusted historical input. Decoding produces neither an admitted
/// dataset nor a current registry view, readiness lease, or model reference.
#[derive(Clone, Debug)]
pub struct SharedRetrievalPublicationHistoryV1 {
    dataset: SharedRetrievalDatasetHistoryV1,
    profile: TerminalCellProfileV1,
    source_bindings: Vec<SignedDecisionReplayBindingV1>,
    request: LearningArtifactPublishRequestV1,
    source_use_digest: Digest32,
    encoded_bytes: usize,
}

impl SharedRetrievalPublicationHistoryV1 {
    pub(crate) fn operation_id(&self) -> &codex_hepta_types::StableId {
        &self.request.operation_id
    }

    pub(crate) fn prepared_at(&self) -> u64 {
        self.request.now
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, SharedTerminalCellError> {
        if !(HEADER_BYTES + CHECKSUM_BYTES..=MAX_HISTORY_BYTES).contains(&bytes.len())
            || &bytes[..8] != MAGIC
        {
            return Err(SharedTerminalCellError::Binding(
                "publication history framing",
            ));
        }
        let length = |offset: usize| -> Result<usize, SharedTerminalCellError> {
            let value = u64::from_be_bytes(
                bytes[offset..offset + 8]
                    .try_into()
                    .map_err(|_| SharedTerminalCellError::Binding("publication history length"))?,
            );
            usize::try_from(value)
                .map_err(|_| SharedTerminalCellError::Binding("publication history length"))
        };
        let metadata_length = length(8)?;
        let dataset_length = length(16)?;
        let payload_length = length(24)?;
        let metadata_end =
            HEADER_BYTES
                .checked_add(metadata_length)
                .ok_or(SharedTerminalCellError::Binding(
                    "publication history length",
                ))?;
        let dataset_end =
            metadata_end
                .checked_add(dataset_length)
                .ok_or(SharedTerminalCellError::Binding(
                    "publication history length",
                ))?;
        let payload_end =
            dataset_end
                .checked_add(payload_length)
                .ok_or(SharedTerminalCellError::Binding(
                    "publication history length",
                ))?;
        if !(1..=MAX_METADATA_BYTES).contains(&metadata_length)
            || dataset_length == 0
            || !(1..=MAX_PAYLOAD_BYTES).contains(&payload_length)
            || payload_end.checked_add(CHECKSUM_BYTES) != Some(bytes.len())
            || Digest32::of_bytes(&bytes[..payload_end]).as_array() != &bytes[payload_end..]
        {
            return Err(SharedTerminalCellError::Binding(
                "publication history bounds or checksum",
            ));
        }
        let decoded = wire::decode(
            &bytes[HEADER_BYTES..metadata_end],
            bytes[dataset_end..payload_end].to_vec(),
        )?;
        let history = Self {
            dataset: SharedRetrievalDatasetHistoryV1::decode(&bytes[metadata_end..dataset_end])?,
            profile: decoded.profile,
            source_bindings: decoded.source_bindings,
            request: decoded.request,
            source_use_digest: decoded.source_use_digest,
            encoded_bytes: bytes.len(),
        };
        history.validate_bounds()?;
        Ok(history)
    }

    /// Apply these bounds before the existing runtime queue admits the value.
    pub(crate) fn validate_bounds(&self) -> Result<(), SharedTerminalCellError> {
        self.dataset.validate_bounds()?;
        let actions = &self.profile.action_ids;
        if !(HEADER_BYTES + CHECKSUM_BYTES..=MAX_HISTORY_BYTES).contains(&self.encoded_bytes)
            || !(1..=MAX_BINDINGS).contains(&self.source_bindings.len())
            || !(1..=128).contains(&actions.len())
            || actions.iter().collect::<BTreeSet<_>>().len() != actions.len()
            || !(1..=4096).contains(&self.profile.minimum_samples_per_action)
            || !(1..=MAX_PAYLOAD_BYTES).contains(&self.request.payload.len())
            || self.source_use_digest.is_zero()
        {
            return Err(SharedTerminalCellError::Binding(
                "publication history input bounds",
            ));
        }
        Ok(())
    }

    pub(crate) fn original_acknowledgment(
        &self,
        owner: &LearningArtifactOwnerService,
    ) -> Result<ArtifactPublicationReceiptV1, SharedTerminalCellError> {
        owner
            .acknowledged_publication_receipt(&self.request)
            .map_err(SharedTerminalPublicationErrorV1::from)?
            .ok_or(SharedTerminalCellError::Binding(
                "original publication not acknowledged",
            ))
    }
}

impl PublishedSharedTerminalCandidateV1 {
    /// Export exact original signed material. No CURRENT floor, authority,
    /// runtime generation, readiness lease, or live model cache is serialized.
    pub fn export_retrieval_history(&self) -> Result<Vec<u8>, SharedTerminalCellError> {
        let request =
            self.published
                .historical_request()
                .ok_or(SharedTerminalCellError::Binding(
                    "original publication request absent",
                ))?;
        self.candidate.encode_retrieval_history(request)
    }

    pub(crate) fn from_recovered_retrieval(
        candidate: SharedTerminalCandidateV1,
        published: PublishedTerminalArtifactV1,
    ) -> Result<Self, SharedTerminalCellError> {
        if !candidate.requires_retrieval_owner() || !published.requires_anchored_owner() {
            return Err(SharedTerminalCellError::Binding(
                "recovered retrieval publication",
            ));
        }
        let request = published
            .historical_request()
            .ok_or(SharedTerminalCellError::Binding(
                "original publication request absent",
            ))?;
        PreparedTerminalPublicationV1::prepare(
            candidate.artifact(),
            candidate.source_use_digest(),
            request.clone(),
        )?;
        Ok(Self {
            candidate,
            published,
        })
    }

    pub(crate) fn revalidate_recovered_artifacts(
        &self,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        Ok(self.published.revalidate_anchored_owner(owner, now)?)
    }
}

impl SharedTerminalCandidateV1 {
    pub(crate) fn encode_retrieval_history(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<Vec<u8>, SharedTerminalCellError> {
        let dataset = self
            .retrieval_dataset
            .as_ref()
            .ok_or(SharedTerminalCellError::Binding(
                "retrieval candidate provenance absent",
            ))?;
        let profile =
            self.retrieval_training_profile
                .as_ref()
                .ok_or(SharedTerminalCellError::Binding(
                    "original retrieval training profile absent",
                ))?;
        let SharedTerminalSourceRelationV1::GeneratorAttested { bindings, .. } =
            &self.source_relation
        else {
            return Err(SharedTerminalCellError::Binding(
                "original Generator relations absent",
            ));
        };
        if !(1..=MAX_BINDINGS).contains(&bindings.len())
            || !(1..=MAX_PAYLOAD_BYTES).contains(&request.payload.len())
        {
            return Err(SharedTerminalCellError::Binding(
                "publication history input bounds",
            ));
        }
        let metadata = wire::encode(profile, bindings, request, self.source_use_digest())?;
        let dataset = dataset.export_history()?;
        let total = HEADER_BYTES
            .checked_add(metadata.len())
            .and_then(|n| n.checked_add(dataset.len()))
            .and_then(|n| n.checked_add(request.payload.len()))
            .and_then(|n| n.checked_add(CHECKSUM_BYTES))
            .ok_or(SharedTerminalCellError::Binding(
                "publication history length",
            ))?;
        if metadata.len() > MAX_METADATA_BYTES || total > MAX_HISTORY_BYTES {
            return Err(SharedTerminalCellError::Binding(
                "publication history byte bound",
            ));
        }
        let mut bytes = Vec::with_capacity(total);
        bytes.extend_from_slice(MAGIC);
        for length in [metadata.len(), dataset.len(), request.payload.len()] {
            bytes.extend_from_slice(&(length as u64).to_be_bytes());
        }
        bytes.extend_from_slice(&metadata);
        bytes.extend_from_slice(&dataset);
        bytes.extend_from_slice(&request.payload);
        let checksum = Digest32::of_bytes(&bytes);
        bytes.extend_from_slice(checksum.as_array());
        // Check the same bounded public framing used on cold input.
        SharedRetrievalPublicationHistoryV1::decode(&bytes)?;
        Ok(bytes)
    }
}

impl AgentdSharedReplayHostV1 {
    pub(crate) fn reconstruct_retrieval_publication(
        source: SharedExperienceUseV1,
        learning: &LedgerWriter,
        retrieval: &LedgerWriter,
        history: SharedRetrievalPublicationHistoryV1,
        now: u64,
    ) -> Result<(SharedTerminalCandidateV1, PreparedTerminalPublicationV1), SharedTerminalCellError>
    {
        history.validate_bounds()?;
        let dataset =
            SharedRetrievalDatasetV1::restore(learning, retrieval, history.dataset, &source, now)?;
        dataset.require_owner(source.consumer().agent_id())?;
        let candidate = Self::fit_retrieval_bound_from_source(
            source,
            learning,
            retrieval,
            dataset,
            history.profile,
            history.source_bindings,
            now,
        )?;
        if candidate.source_use_digest() != history.source_use_digest {
            return Err(SharedTerminalCellError::Binding(
                "historical publication source use changed",
            ));
        }
        let prepared = PreparedTerminalPublicationV1::prepare(
            candidate.artifact(),
            candidate.source_use_digest(),
            history.request,
        )?;
        Ok((candidate, prepared))
    }
}
