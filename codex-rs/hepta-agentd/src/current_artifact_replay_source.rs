//! Read-only composition of the original signed Artifact owner and live Memory
//! Replay entry. No native Dataset provenance, ModelUpdate or effect is granted.

use std::cell::RefCell;

use codex_hepta_intelligence_eval::UnixMillisecondsV1;
use codex_hepta_learning_artifacts::ArtifactOwnerCurrentReaderV1;
use codex_hepta_learning_artifacts::ArtifactOwnerHostError;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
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
    #[error(transparent)]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("original Artifact Replay check failed; actual elapsed cost {cost:?}: {source}")]
    Measured {
        cost: CurrentArtifactReplayCostV1,
        source: Box<CurrentArtifactReplayErrorV1>,
    },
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
    current_for_owner:
        &'a dyn Fn(&LearningArtifactOwnerService) -> Result<ArtifactSourceObservationV1>,
    memory_current: &'a dyn Fn() -> Result<u64>,
    memory_time: &'a dyn Fn(u64) -> Result<()>,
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
    /// Fresh reader CURRENT, the actual sole owner's storage/trust/head check,
    /// and candidate eligibility all consume the same opaque verified view.
    /// The view is never reconstructed from observation digests or retained as
    /// a fallback. Failed owner binding permanently closes this candidate too.
    pub(crate) fn current_observation_for_owner(
        &self,
        owner: &LearningArtifactOwnerService,
    ) -> Result<ArtifactSourceObservationV1> {
        (self.current_for_owner)(owner)
    }
    pub(crate) fn check_current(&self) -> Result<()> {
        self.current_observation().map(|_| ())
    }
    /// Actual Memory current-cut check without borrowing the Artifact writer.
    pub(crate) fn current_memory_unix_ms(&self) -> Result<u64> { (self.memory_current)() }
    pub(crate) fn recheck_memory_time(&self, now: u64) -> Result<()> { (self.memory_time)(now) }
}

/// A postcheck failure retains the original outcome, including any separately
/// journaled computation. It grants no retry and cannot certify no work ran.
pub(crate) struct CurrentArtifactReplayOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) source_postcheck: Result<()>,
    pub(crate) cost: CurrentArtifactReplayCostV1,
}

/// Actual elapsed measurements only, never authority or a budget extension.
#[derive(Clone, Debug, Default, serde::Serialize)]
pub(crate) struct CurrentArtifactReplayCostV1 {
    pub(crate) memory_checks: u64,
    pub(crate) memory_nanos: u128,
    pub(crate) current_reads: u64,
    pub(crate) current_read_nanos: u128,
    pub(crate) reader_time_checks: u64,
    pub(crate) reader_time_check_nanos: u128,
    pub(crate) owner_checks: u64,
    pub(crate) owner_check_nanos: u128,
    pub(crate) candidate_check_nanos: u128,
}
enum OwnerCheck<'a> {
    ReaderOnly,
    SameOwner(&'a LearningArtifactOwnerService),
}
#[cfg(test)]
#[derive(Clone, Copy, Eq, PartialEq)]
pub(crate) enum ArtifactReadDelayTargetV1 {
    ReaderOnly,
    SameOwner,
}

pub(crate) struct CurrentArtifactReplaySourceV1 {
    reader: ArtifactOwnerCurrentReaderV1,
    candidate: RefCell<RevalidatingCandidate>,
    #[cfg(test)]
    after_read_delay: RefCell<Option<(ArtifactReadDelayTargetV1, u32, std::time::Duration)>>,
    #[cfg(test)]
    delayed_reads: std::cell::Cell<u32>,
}

impl CurrentArtifactReplaySourceV1 {
    pub(crate) fn new(reader: ArtifactOwnerCurrentReaderV1, loaded: LoadedPinnedCandidate) -> Self {
        Self {
            reader,
            candidate: RefCell::new(RevalidatingCandidate::new(loaded)),
            #[cfg(test)]
            after_read_delay: RefCell::new(None),
            #[cfg(test)]
            delayed_reads: std::cell::Cell::new(0),
        }
    }

    #[cfg(test)]
    pub(crate) fn delay_current_read_for_test(
        &self,
        target: ArtifactReadDelayTargetV1,
        delay: std::time::Duration,
    ) {
        assert!(delay <= std::time::Duration::from_secs(5));
        *self.after_read_delay.borrow_mut() = Some((target, 0, delay));
    }
    #[cfg(test)]
    pub(crate) fn delay_current_read_after_for_test(
        &self,
        target: ArtifactReadDelayTargetV1,
        matching_reads_before_delay: u32,
        delay: std::time::Duration,
    ) {
        assert!(matching_reads_before_delay <= 64);
        assert!(delay <= std::time::Duration::from_secs(5));
        *self.after_read_delay.borrow_mut() = Some((target, matching_reads_before_delay, delay));
    }
    #[cfg(test)]
    pub(crate) fn delayed_current_reads_for_test(&self) -> u32 {
        self.delayed_reads.get()
    }

    fn refresh<T>(
        &self,
        memory: &HostCurrentReplaySourceEntryV1<'_>,
        owner: OwnerCheck<'_>,
        cost: &RefCell<CurrentArtifactReplayCostV1>,
        read: impl FnOnce(&[u8]) -> T,
    ) -> Result<(T, ArtifactSourceObservationV1)> {
        let result: Result<(T, ArtifactSourceObservationV1)> = (|| {
            let started = std::time::Instant::now();
            let now = memory.current_unix_milliseconds();
            {
                let mut c = cost.borrow_mut();
                c.memory_checks += 1;
                c.memory_nanos += started.elapsed().as_nanos();
            }
            let now = now?;
            // Artifact publication and CURRENT contracts use Unix seconds.
            // The source is the original protected Memory authority clock;
            // neither wire timestamps nor model/step elapsed time is used.
            let started = std::time::Instant::now();
            let view = self.reader.current_registry_view(now.0 / 1_000);
            {
                let mut c = cost.borrow_mut();
                c.current_reads += 1;
                c.current_read_nanos += started.elapsed().as_nanos();
            }
            let view = view?;
            // Only this test build can pause after actual disk I/O. No
            // protected clock, signed expiry, or production budget is changed.
            #[cfg(test)]
            {
                let mut delay = self.after_read_delay.borrow_mut();
                let target = match &owner {
                    OwnerCheck::ReaderOnly => ArtifactReadDelayTargetV1::ReaderOnly,
                    OwnerCheck::SameOwner(_) => ArtifactReadDelayTargetV1::SameOwner,
                };
                if let Some((expected, remaining, duration)) = delay.as_mut()
                    && *expected == target
                {
                    if *remaining > 0 {
                        *remaining -= 1;
                    } else {
                        std::thread::sleep(*duration);
                        self.delayed_reads.set(self.delayed_reads.get() + 1);
                        *delay = None;
                    }
                }
            }
            let started = std::time::Instant::now();
            let fresh = memory.current_unix_milliseconds();
            {
                let mut c = cost.borrow_mut();
                c.memory_checks += 1;
                c.memory_nanos += started.elapsed().as_nanos();
            }
            let fresh = fresh?;
            let started = std::time::Instant::now();
            let checked = self
                .reader
                .revalidate_current_registry_view(&view, fresh.0 / 1_000);
            {
                let mut c = cost.borrow_mut();
                c.reader_time_checks += 1;
                c.reader_time_check_nanos += started.elapsed().as_nanos();
            }
            checked?;
            if let OwnerCheck::SameOwner(owner) = owner {
                let started = std::time::Instant::now();
                let checked = owner.revalidate_current_registry_view(&view, fresh.0 / 1_000);
                {
                    let mut c = cost.borrow_mut();
                    c.owner_checks += 1;
                    c.owner_check_nanos += started.elapsed().as_nanos();
                }
                checked?;
            }
            let observation = ArtifactSourceObservationV1 {
                receipt: view.receipt(),
                trust: view.trust_digest(),
                witness: view.witness_digest(),
                observed_at: fresh,
            };
            // Candidate prefix/manifest/eligibility checking and our private
            // clone/no-op consumers are bounded pure in-memory operations.
            // Keep the original trailing Memory check as well: callback entry
            // and final use retain independent current checks after this copy.
            let started = std::time::Instant::now();
            let value = self
                .candidate
                .borrow_mut()
                .with_current_result(Ok(view), read);
            cost.borrow_mut().candidate_check_nanos += started.elapsed().as_nanos();
            let value = value?;
            let started = std::time::Instant::now();
            let checked = memory.check_current();
            {
                let mut c = cost.borrow_mut();
                c.memory_checks += 1;
                c.memory_nanos += started.elapsed().as_nanos();
            }
            checked?;
            Ok((value, observation))
        })();
        if result.is_err() {
            let _ = self
                .candidate
                .borrow_mut()
                .with_current_result::<()>(Err(PinnedCandidateLoadError::Unavailable), |_| ());
        }
        result.map_err(|source| CurrentArtifactReplayErrorV1::Measured {
            cost: cost.borrow().clone(),
            source: Box::new(source),
        })
    }

    /// Copy the already bounded complete payload once for this scope; fresh
    /// nested owner checks do not copy it again. No owner view is cached as a
    /// fallback. Do not await, reenter a held owner or spawn work from the entry.
    pub(crate) fn with_current_source<T>(
        &mut self,
        memory: &HostCurrentReplaySourceEntryV1<'_>,
        consume: impl FnOnce(&CurrentArtifactReplayEntryV1<'_>) -> T,
    ) -> Result<CurrentArtifactReplayOutcomeV1<T>> {
        let cost = RefCell::new(CurrentArtifactReplayCostV1::default());
        let (payload, _) = self.refresh(memory, OwnerCheck::ReaderOnly, &cost, <[u8]>::to_vec)?;
        let spec = self.candidate.borrow().spec().clone();
        let check = || {
            self.refresh(memory, OwnerCheck::ReaderOnly, &cost, |_| ())
                .map(|(_, observation)| observation)
        };
        let check_owner = |owner: &LearningArtifactOwnerService| {
            self.refresh(memory, OwnerCheck::SameOwner(owner), &cost, |_| ())
                .map(|(_, observation)| observation)
        };
        let memory_current = || memory.current_unix_milliseconds().map(|now| now.0).map_err(Into::into);
        let memory_time = |now| memory.recheck_immutable_time(now).map_err(Into::into);
        let entry = CurrentArtifactReplayEntryV1 {
            payload: &payload,
            spec: &spec,
            memory_sources: memory.sources(),
            current: &check,
            current_for_owner: &check_owner,
            memory_current: &memory_current,
            memory_time: &memory_time,
        };
        // The initial refresh has already checked original Memory, fresh
        // signed CURRENT, candidate eligibility and trailing Memory. Only
        // pure field/closure construction occurs before this callback; a
        // second complete refresh here would repeat the same admission.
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
            cost: cost.into_inner(),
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
