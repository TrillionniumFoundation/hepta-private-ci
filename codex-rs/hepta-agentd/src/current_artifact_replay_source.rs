//! Read-only composition of the original signed Artifact owner and live Memory
//! Replay entry. No native Dataset provenance, ModelUpdate or effect is granted.

use std::cell::RefCell;

use codex_hepta_intelligence_eval::UnixMillisecondsV1;
use codex_hepta_learning_artifacts::ArtifactOwnerCurrentReaderV1;
use codex_hepta_learning_artifacts::ArtifactOwnerHostError;
use codex_hepta_learning_artifacts::LoadedPinnedCandidate;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_memory::SharedReplaySourceEvidenceV1;
use codex_hepta_types::Digest32;

use crate::HostCurrentCutMemoryErrorV1;
use crate::cognitive_current_cut_host::HostCurrentReplaySourceEntryV1;

type Result<T> = std::result::Result<T, CurrentArtifactReplayErrorV1>;

#[derive(Debug, thiserror::Error)]
pub(crate) enum CurrentArtifactReplayErrorV1 {
    #[error(transparent)]
    Memory(#[from] HostCurrentCutMemoryErrorV1),
    #[error(transparent)]
    Artifact(#[from] ArtifactOwnerHostError),
    #[error(transparent)]
    Candidate(#[from] PinnedCandidateLoadError),
}

/// An owner-read point observation, not a reusable grant. Private construction
/// prevents caller-written digests from replacing the real owner read.
pub(crate) struct ArtifactSourceObservationV1 {
    receipt: RegistrySnapshotReceipt,
    trust: Digest32,
    witness: Digest32,
    observed_at: UnixMillisecondsV1,
}

impl ArtifactSourceObservationV1 {
    pub(crate) fn receipt(&self) -> RegistrySnapshotReceipt {
        self.receipt
    }
    pub(crate) fn trust_digest(&self) -> Digest32 {
        self.trust
    }
    pub(crate) fn witness_digest(&self) -> Digest32 {
        self.witness
    }
    pub(crate) fn observed_at(&self) -> UnixMillisecondsV1 {
        self.observed_at
    }
}

/// Complete validated payload plus live owner checks for a synchronous scope.
/// The manifest is the immutable candidate pin; obtain a new observation for
/// the current registry frontier. A consumer must bind any actual Dataset and
/// its own parameter/effect authorization separately.
pub(crate) struct CurrentArtifactReplayEntryV1<'a> {
    payload: &'a [u8],
    spec: &'a PinnedCandidateSpec,
    memory_sources: &'a [SharedReplaySourceEvidenceV1],
    current: &'a dyn Fn() -> Result<ArtifactSourceObservationV1>,
}

impl CurrentArtifactReplayEntryV1<'_> {
    pub(crate) fn payload(&self) -> &[u8] {
        self.payload
    }
    pub(crate) fn spec(&self) -> &PinnedCandidateSpec {
        self.spec
    }
    pub(crate) fn memory_sources(&self) -> &[SharedReplaySourceEvidenceV1] {
        self.memory_sources
    }
    pub(crate) fn current_observation(&self) -> Result<ArtifactSourceObservationV1> {
        (self.current)()
    }
    pub(crate) fn check_current(&self) -> Result<()> {
        self.current_observation().map(|_| ())
    }
}

/// A postcheck failure retains the original outcome, including any separately
/// journaled computation. It grants no retry and cannot certify no work ran.
pub(crate) struct CurrentArtifactReplayOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) source_postcheck: Result<()>,
}

pub(crate) struct CurrentArtifactReplaySourceV1 {
    reader: ArtifactOwnerCurrentReaderV1,
    candidate: RefCell<RevalidatingCandidate>,
}

impl CurrentArtifactReplaySourceV1 {
    pub(crate) fn new(reader: ArtifactOwnerCurrentReaderV1, loaded: LoadedPinnedCandidate) -> Self {
        Self {
            reader,
            candidate: RefCell::new(RevalidatingCandidate::new(loaded)),
        }
    }

    fn refresh<T>(
        &self,
        memory: &HostCurrentReplaySourceEntryV1<'_>,
        read: impl FnOnce(&[u8]) -> T,
    ) -> Result<(T, ArtifactSourceObservationV1)> {
        let result = (|| {
            let now = memory.current_unix_milliseconds()?;
            // Artifact publication and CURRENT contracts use Unix seconds.
            // The source is the original protected Memory authority clock;
            // neither wire timestamps nor model/step elapsed time is used.
            let view = self.reader.current_registry_view(now.0 / 1_000)?;
            let observation = ArtifactSourceObservationV1 {
                receipt: view.receipt(),
                trust: view.trust_digest(),
                witness: view.witness_digest(),
                observed_at: now,
            };
            let value = self
                .candidate
                .borrow_mut()
                .with_current_result(Ok(view), read)?;
            memory.check_current()?;
            Ok((value, observation))
        })();
        if result.is_err() {
            let _ = self
                .candidate
                .borrow_mut()
                .with_current_result::<()>(Err(PinnedCandidateLoadError::Unavailable), |_| ());
        }
        result
    }

    /// Copy the already bounded complete payload once for this scope; fresh
    /// nested owner checks do not copy it again. No owner view is cached as a
    /// fallback. Do not await, reenter a held owner or spawn work from the entry.
    pub(crate) fn with_current_source<T>(
        &mut self,
        memory: &HostCurrentReplaySourceEntryV1<'_>,
        consume: impl FnOnce(&CurrentArtifactReplayEntryV1<'_>) -> T,
    ) -> Result<CurrentArtifactReplayOutcomeV1<T>> {
        let (payload, _) = self.refresh(memory, <[u8]>::to_vec)?;
        let spec = self.candidate.borrow().spec().clone();
        let check = || {
            self.refresh(memory, |_| ())
                .map(|(_, observation)| observation)
        };
        let entry = CurrentArtifactReplayEntryV1 {
            payload: &payload,
            spec: &spec,
            memory_sources: memory.sources(),
            current: &check,
        };
        entry.check_current()?;
        let mut close = CloseOnUnwind {
            candidate: &self.candidate,
            completed: false,
        };
        let outcome = consume(&entry);
        let source_postcheck = entry.check_current();
        close.completed = true;
        Ok(CurrentArtifactReplayOutcomeV1 {
            outcome,
            source_postcheck,
        })
    }
}

// A panicking callback cannot leave an apparently reusable candidate cache.
// Its separate operation journal, if any, still owns UNKNOWN reconciliation.
struct CloseOnUnwind<'a> {
    candidate: &'a RefCell<RevalidatingCandidate>,
    completed: bool,
}
impl Drop for CloseOnUnwind<'_> {
    fn drop(&mut self) {
        if !self.completed {
            let _ = self
                .candidate
                .borrow_mut()
                .with_current_result::<()>(Err(PinnedCandidateLoadError::Unavailable), |_| ());
        }
    }
}
