//! Join one immutable pre-target batch with a current permitted, actually
//! observed finite teacher action. This is source material, not TrainBound.

use codex_hepta_memory::CognitiveStore;
use codex_hepta_neuron::CellHeadFitSampleV1;

use super::*;

/// A numeric sample plus its physical/context identities and observed Replay
/// cut. No signature, value target, training/model grant or adoption is minted.
/// An exported copy cannot be erased by later revocation. Call read_action_sample
/// again at a later use boundary; this value is not continuing permission.
#[derive(Clone, Debug)]
pub struct NativeCellActionSampleV1 {
    numerical: CellHeadFitSampleV1,
    profile_digest: Digest32,
    pre_target_digest: Digest32,
    observation_digest: Digest32,
    replay_binding_digest: Digest32,
}

impl NativeCellActionSampleV1 {
    pub fn numerical(&self) -> &CellHeadFitSampleV1 {
        &self.numerical
    }
    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }
    pub fn pre_target_digest(&self) -> Digest32 {
        self.pre_target_digest
    }
    pub fn observation_digest(&self) -> Digest32 {
        self.observation_digest
    }
    pub fn replay_binding_digest(&self) -> Digest32 {
        self.replay_binding_digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl NativePreTargetCellInputV1 {
    /// The requested consumer context must be exactly the profile frozen before
    /// send. This owner-backed read checks current Memory/policy revision, expiry
    /// and withdrawal. It cannot authorize an update of the selected parent.
    pub async fn read_action_sample(
        &self,
        store: &CognitiveStore,
        replay: &NativePlainTurnReplayV1,
        expected_profile: &NativeFiniteCellProfileV1,
    ) -> Result<NativeCellActionSampleV1> {
        if !self.profile.matches(expected_profile) {
            return Err("finite Cell sample parent/action/consumer context changed".into());
        }
        self.validate()?;
        let observed = replay
            .read_cell_sample_observation(
                store,
                self.profile.consumer(),
                &self.profile.replay_purpose(),
            )
            .await?;
        let answer = observed
            .teacher_answer()
            .ok_or("finite Cell sample has no actual teacher action")?;
        if !self.lexical.matches_observation(&observed)?
            || observed.teacher_profile_digest() != Some(self.profile.teacher.digest())
            || answer.profile_digest() != self.profile.teacher.digest()
            || answer.request_digest() != self.lexical.request_digest()
            || observed
                .binding()
                .app_server_binding
                .as_ref()
                .map(|binding| &binding.client_user_message_id)
                != Some(&self.request_id)
        {
            return Err(
                "finite Cell sample input and observed teacher are not the same request".into(),
            );
        }
        let action = self
            .profile
            .ordered_action_ids()
            .iter()
            .position(|id| id == answer.action_id())
            .ok_or("finite Cell sample action is outside the frozen ordered profile")?;
        let mut targets_q24 = vec![0; self.profile.ordered_action_ids().len()];
        targets_q24[action] = 1 << 24;
        // Stable physical observation identity: policy changes, another current
        // read and elapsed capture costs cannot turn this into fresh work.
        let row_id = Digest32::of_parts(&[
            b"hepta.native.finite-cell.physical-row.v1\0",
            observed.owner().as_str().as_bytes(),
            &observed.generation().to_be_bytes(),
            self.lexical.request_digest().as_array(),
            answer.terminal_correlation_digest().as_array(),
            answer.item_id().as_str().as_bytes(),
            answer.profile_digest().as_array(),
            answer.action_id().as_str().as_bytes(),
        ]);
        let source_digest = Digest32::of_parts(&[
            b"hepta.native.finite-cell.sample-source.v1\0",
            self.digest.as_array(),
            self.profile.digest.as_array(),
            observed.digest().as_array(),
            answer.digest().as_array(),
            b"action-only;ordered-onehot-Q24;no-value-or-uncertainty-target",
        ]);
        Ok(NativeCellActionSampleV1 {
            numerical: CellHeadFitSampleV1 {
                row_id,
                source_digest,
                features: self.batch.clone(),
                targets_q24,
            },
            profile_digest: self.profile.digest,
            pre_target_digest: self.digest,
            observation_digest: observed.digest(),
            replay_binding_digest: replay.binding_digest(),
        })
    }
}
