//! Live Replay source reads through the actual CurrentCut owner. This entry
//! proves neither a native Dataset binding nor permission to update a model.

use super::*;
use codex_hepta_memory::SharedReplayConsumerEntryV1;
use codex_hepta_memory::SharedReplaySourceEvidenceV1;
use codex_hepta_memory::with_shared_replay_sources_v1;

/// A synchronous borrow of the original Memory owner and live Replay grants.
/// No constructor, Clone or serialized form can recreate this scope.
pub(crate) struct HostCurrentReplaySourceEntryV1<'a> {
    replay: &'a SharedReplayConsumerEntryV1,
    current: &'a dyn Fn() -> Result<u64>,
    immutable_time: &'a dyn Fn(u64) -> Result<()>,
    fresh_time: &'a dyn Fn() -> Result<u64>,
    authority: &'a RegistryMemoryAuthorityV1,
}

impl HostCurrentReplaySourceEntryV1<'_> {
    /// Only grant-authorized Memory bodies and citation metadata commitments.
    /// This does not expose all citation bodies or make a native Dataset.
    pub(crate) fn sources(&self) -> &[SharedReplaySourceEvidenceV1] {
        self.replay.sources()
    }
    pub(crate) fn check_current(&self) -> Result<()> {
        self.current_unix_milliseconds().map(|_| ())
    }
    pub(crate) fn current_unix_milliseconds(
        &self,
    ) -> Result<codex_hepta_intelligence_eval::UnixMillisecondsV1> {
        let now = (self.current)()?;
        self.replay.check_current()?;
        Ok(codex_hepta_intelligence_eval::UnixMillisecondsV1(now))
    }
    /// No disk reads or owner reentry: only already authenticated windows and
    /// the original synchronous Replay deadline. Current checks stay separate.
    pub(crate) fn recheck_immutable_time(&self, now: u64) -> Result<()> {
        (self.immutable_time)(now)?;
        self.replay.check_current()?;
        let seconds = i64::try_from(now / 1000).map_err(|_| E::Invalid("protected Memory time overflow"))?;
        for source in self.replay.sources() { source.usage().revalidate_time_window(seconds)?; }
        Ok(())
    }
    /// Complete actual cut/Registry/Replay checks before the final sample from
    /// this same owner's protected clock. Only immutable time/deadline checks
    /// follow it; this does not claim irrevocable authority during computation.
    pub(crate) fn final_current_unix_milliseconds(&self) -> Result<codex_hepta_intelligence_eval::UnixMillisecondsV1> {
        let earlier=self.current_unix_milliseconds()?.0;
        let fresh=(self.fresh_time)()?;
        if fresh<earlier {return Err(E::Invalid("protected Memory clock regressed"));}
        self.recheck_immutable_time(fresh)?;
        Ok(codex_hepta_intelligence_eval::UnixMillisecondsV1(fresh))
    }
    /// The original owner/SQLite exclusions stay held. Inside the pair fence,
    /// use only immutable time checks and the separate short FinalUse boundary;
    /// never reenter this Registry, source owner or arbitrary worker code.
    pub(crate) fn dispatch_readout_model_v1<T>(&self,model:&crate::research_learning_namespace::DecisionReadoutModelUseV1,
        actual_clock:&Arc<dyn AuthorityClock>,dispatch:impl FnOnce(&[codex_hepta_contracts::VerifiedUseTokenWitnessV1;2])->T)
        -> crate::SemanticPredictionResultV1<std::result::Result<(T,[codex_hepta_contracts::VerifiedUseTokenWitnessV1;2]),codex_hepta_contracts::authority_lease::AuthorityLeaseError>> {
        self.check_current()?;self.authority.dispatch_readout_model_v1(model,actual_clock,dispatch)
    }
}

/// A completed callback is retained even when a later current check fails.
/// A failed postcheck is not permission to repeat a fit or another effect.
pub(crate) struct HostCurrentReplaySourceOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) source_postcheck: Result<()>,
}

impl HostCurrentCutMemoryV1 {
    /// Hold this exact host cut and the original SQLite writer exclusions for
    /// one bounded synchronous read. Callers must separately bind actual rows,
    /// native Dataset provenance, parameter scope and any ModelUpdate lease.
    /// Do not reenter this owner, await, or retain the entry in spawned work.
    pub(crate) async fn with_current_replay_sources_v1<T>(
        &self,
        consumer: &FederationConsumerAccess,
        purpose: &SharedExperiencePurposeV1,
        expected: &[SharedExperienceUseV1],
        budget: SharedReplayConsumerBudgetV1,
        consume: impl FnOnce(&HostCurrentReplaySourceEntryV1<'_>) -> T,
    ) -> Result<HostCurrentReplaySourceOutcomeV1<T>> {
        self.check_purpose(consumer, purpose)?;
        let mut current = self.current.lock().await;
        self.require_current(&mut current)?;
        let owners = [SharedReplayOwnerV1 {
            store: &self.store,
            expected,
        }];
        let result = with_shared_replay_sources_v1(consumer, purpose, &owners, budget, |replay| {
            let current = std::cell::RefCell::new(&mut *current);
            let check = || {
                // The complete timestamp method already checks the actual
                // registry before and after its protected clock read. Do not
                // perform a third consecutive authority check with no source
                // use between it and that method. The real cut and Replay
                // permission are still revalidated on every invocation.
                self.require_current_frontier(&mut current.borrow_mut())?;
                self.authority.current_unix_milliseconds()
            };
            let immutable_time = |now| self.authority.recheck_immutable_time(now);
            let fresh_time = || self.authority.fresh_immutable_time();
            let entry = HostCurrentReplaySourceEntryV1 {
                replay,
                current: &check,
                immutable_time: &immutable_time,
                fresh_time: &fresh_time,
                authority: &self.authority,
            };
            entry.check_current()?;
            let outcome = consume(&entry);
            let postcheck = entry.check_current();
            Ok::<_, E>((outcome, postcheck))
        })
        .await?;
        let (outcome, mut source_postcheck) = result.outcome?;
        if source_postcheck.is_ok() {
            source_postcheck = result.source_postcheck.map_err(E::Memory);
        }
        if source_postcheck.is_ok() {
            source_postcheck = self.require_current(&mut current);
        }
        Ok(HostCurrentReplaySourceOutcomeV1 {
            outcome,
            source_postcheck,
        })
    }
}
