//! Re-read actual existing policies before restoring an original Replay route.
use super::*;
use std::collections::BTreeSet;
use std::time::Duration;

impl HostCurrentCutMemoryV1 {
    /// Read at most 16 existing grants from this actual current owner. This does
    /// not issue, renew, decode or construct a grant from caller-supplied JSON.
    /// The returned observations are historical immediately after this method;
    /// reenter with_replay and require_training_use against the original journal
    /// before any parent use. Changed policy revision, expiry, source or purpose
    /// must not be treated as the original frozen training authorization.
    pub async fn read_current_replay_uses(
        &self,
        consumer: &FederationConsumerAccess,
        target: &CellHeadMemoryReplayTargetV1,
        policy_ids: &[Sha256Digest],
    ) -> Result<Vec<SharedExperienceUseV1>> {
        if policy_ids.is_empty()
            || policy_ids.len() > 16
            || policy_ids
                .iter()
                .map(Sha256Digest::as_str)
                .collect::<BTreeSet<_>>()
                .len()
                != policy_ids.len()
        {
            return Err(E::Invalid("bounded distinct original Replay policies"));
        }
        let purpose = target.purpose(consumer)?;
        self.check_purpose(consumer, &purpose)?;
        // Only read-only admission is timed here. No callback, fit or new lease
        // can be entered; cancellation drops read transactions and the permit.
        tokio::time::timeout(Duration::from_secs(30), async {
            let _permit = self.begin_operation().await?;
            self.with_current(|current| self.require_current(current))?;
            let mut uses = Vec::with_capacity(policy_ids.len());
            for policy in policy_ids {
                let usage = self
                    .store
                    .read_shared_experience(consumer, policy, &purpose)
                    .await?;
                self.with_current(|current| self.require_current(current))?;
                uses.push(usage);
            }
            Ok(uses)
        })
        .await
        .map_err(|_| E::Fenced("original Replay read deadline"))?
    }
}
