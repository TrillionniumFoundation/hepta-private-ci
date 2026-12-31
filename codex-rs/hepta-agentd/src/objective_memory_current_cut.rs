//! Recheck the same attached SQLite owner after the final external callbacks.
//! This is one more bounded read, not a transaction across independent owners
//! or the provider send. A later concurrent commit remains a custody boundary.

use std::sync::Arc;

use codex_hepta_cognitive_read::ReadFieldV1;
use codex_hepta_cognitive_read::ReadIdsRequestV1;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;

use super::AgentdOwnedMemoryCandidatesV1;
use super::unavailable;

impl AgentdOwnedMemoryCandidatesV1 {
    /// No ranker, admission verifier, tokenizer or provider callback follows
    /// this read in the physical caller. It grants no lease or effect authority.
    pub(super) async fn revalidate_current_cognitive_cut(&self) -> Result<(), AgentdError> {
        let state = self
            .source
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("the original Agentd owner retired"))?;
        self.source.require_current(&state)?;
        state.require_objective_candidate_readiness()?;
        let store = state
            .cognitive
            .lock()
            .map_err(|_| unavailable("the attached CognitiveStore slot is poisoned"))?
            .as_ref()
            .map(|attached| Arc::clone(&attached.read_store))
            .ok_or_else(|| unavailable("the original CognitiveStore is unavailable"))?;
        if store.owner_agent_id() != self.source.expected.owner() {
            return Err(unavailable("the attached CognitiveStore owner changed"));
        }
        let now = state.require_current_run_start(self.source.expected.record())?;
        let now_seconds = i64::try_from(now / 1_000)
            .map_err(|_| unavailable("the original owner clock overflowed"))?;
        if now_seconds < self.response.observed_at_unix_seconds {
            return Err(unavailable("the original CognitiveStore clock regressed"));
        }
        let access = CognitiveAccess::agent_private(self.source.expected.owner().clone());
        let cut = store
            .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now_seconds)
            .await?;
        let frontier = cut.frontiers();
        let expected = &self.response.frontiers;
        if cut.cut_digest().to_string() != self.response.memory_cut_digest
            || cut.snapshot().snapshot_digest.to_string() != self.response.memory_snapshot_digest
            || frontier.memory != expected.memory
            || frontier.source != expected.source
            || frontier.tombstone != expected.tombstone
            || frontier.knowledge_facts != expected.knowledge_facts
            || frontier.knowledge_graph.get() != expected.knowledge_graph_generation
        {
            return Err(unavailable("the final CognitiveStore owner cut changed"));
        }
        let read = cut
            .read_ids(ReadIdsRequestV1 {
                snapshot_digest: cut.snapshot().snapshot_digest,
                record_ids: self
                    .response
                    .candidates
                    .iter()
                    .map(|item| StableId::new(&item.memory_id))
                    .collect::<Result<Vec<_>, _>>()
                    .map_err(|_| unavailable("an original Memory identity is invalid"))?,
                fields: vec![ReadFieldV1::ContentDigest],
                maximum_encoded_bytes: crate::MAX_COGNITIVE_CONTEXT_BYTES,
            })
            .map_err(|_| unavailable("the final CognitiveStore exact-ID read failed"))?;
        if read.snapshot_digest().to_string() != self.response.memory_snapshot_digest
            || read.receipt_digest().to_string() != self.response.memory_read_receipt_digest
            || !read.missing_ids().is_empty()
            || read.records().len() != self.response.candidates.len()
            || self.response.candidates.iter().any(|item| {
                let digest = Digest32::of_bytes(item.content.as_bytes());
                digest.to_string() != item.content_sha256
                    || !read.records().iter().any(|record| {
                        record.is_live()
                            && record.record_id.as_str() == item.memory_id.as_str()
                            && record.revision.get() == item.revision
                            && record.content_digest == Some(digest)
                    })
            })
        {
            return Err(unavailable(
                "the final CognitiveStore selected identities or read receipt changed",
            ));
        }
        // These are the private original daemon/publication/readiness owners.
        // Do not re-enter external callbacks after the last actual SQLite read.
        self.source.require_current(&state)?;
        state.require_objective_candidate_readiness()?;
        let attached = state
            .cognitive
            .lock()
            .map_err(|_| unavailable("the attached CognitiveStore slot is poisoned"))?;
        if !attached
            .as_ref()
            .is_some_and(|current| Arc::ptr_eq(&current.read_store, &store))
        {
            return Err(unavailable(
                "the original CognitiveStore attachment retired",
            ));
        }
        Ok(())
    }
}
