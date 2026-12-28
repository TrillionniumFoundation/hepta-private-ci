//! Ephemeral composition over the artifact owner's typed history-material port.
//! The original HRTART01 codec stays here; this module owns no directory or lock.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactPublicationHistoryBindingV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_types::StableId;

use super::SharedRetrievalPublicationHistoryV1;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError as Error;
use crate::shared_terminal_publication::SharedTerminalPublicationErrorV1;

#[derive(Default)]
pub(crate) struct RetrievalHistoryConfiguration {
    pub(crate) enabled: bool,
    #[cfg(test)]
    pub(crate) pause_after_persist: Option<(
        std::time::Duration,
        std::sync::Arc<std::sync::atomic::AtomicU64>,
    )>,
}

impl RetrievalHistoryConfiguration {
    pub(super) fn after_persist(&self) -> Result<(), Error> {
        #[cfg(test)]
        if let Some((delay, observed)) = &self.pause_after_persist {
            observed.store(
                crate::authbus_ingress::now_ms().map_err(|_| Error::Binding("test clock"))?,
                std::sync::atomic::Ordering::SeqCst,
            );
            std::thread::sleep(*delay);
        }
        Ok(())
    }
}

pub(super) fn retain(
    candidate: &SharedTerminalCandidateV1,
    owner: &mut LearningArtifactOwnerService,
    agent_id: &AgentId,
    request: &LearningArtifactPublishRequestV1,
    prepared_at: u64,
) -> Result<u64, Error> {
    let binding = ArtifactPublicationHistoryBindingV1 {
        agent_id: agent_id.clone(),
        policy_id: candidate.source.policy_id().clone(),
        operation_id: request.operation_id.clone(),
    };
    let mut historical = request.clone();
    historical.now = prepared_at;
    let saved = owner
        .publication_history(&request.operation_id)
        .map_err(SharedTerminalPublicationErrorV1::from)?;
    if let Some(saved) = &saved {
        if saved.binding() != &binding {
            return Err(Error::Binding("original history namespace"));
        }
        let original = SharedRetrievalPublicationHistoryV1::decode(saved.bytes())?;
        if original.operation_id() != &request.operation_id {
            return Err(Error::Binding("original history operation"));
        }
        historical.now = original.prepared_at();
    }
    let bytes = candidate.encode_retrieval_history(&historical)?;
    if saved
        .as_ref()
        .is_some_and(|saved| saved.bytes() != bytes.as_slice())
    {
        return Err(Error::Binding(
            "operation already has different historical material",
        ));
    }
    owner
        .retain_publication_history(request, &binding, &bytes, prepared_at)
        .map_err(SharedTerminalPublicationErrorV1::from)?;
    Ok(historical.now)
}

pub(crate) fn read(
    owner: &LearningArtifactOwnerService,
    agent_id: &AgentId,
    policy_id: &Sha256Digest,
    operation_id: &StableId,
) -> Result<SharedRetrievalPublicationHistoryV1, Error> {
    let saved = owner
        .publication_history(operation_id)
        .map_err(SharedTerminalPublicationErrorV1::from)?
        .ok_or(Error::Binding("original publication history unavailable"))?;
    let history = SharedRetrievalPublicationHistoryV1::decode(saved.bytes())?;
    if saved.binding().agent_id != *agent_id
        || saved.binding().policy_id != *policy_id
        || saved.binding().operation_id != *operation_id
        || history.operation_id() != operation_id
    {
        let source = Error::Binding("original publication history binding");
        return Err(match history.original_acknowledgment(owner) {
            Ok(receipt)
                if history.operation_id() == operation_id
                    && &receipt.operation_id == operation_id =>
            {
                Error::PublicationAcknowledgedSourceUnavailable {
                    receipt: Box::new(receipt),
                    source: Box::new(source),
                }
            }
            _ => source,
        });
    }
    Ok(history)
}
