//! Original current-cut mutations and replay under the same live owner gate.

use super::*;

impl HostCurrentCutMemoryV1 {
    pub(super) async fn begin_mutation(
        &self,
        operation: Sha256Digest,
    ) -> Result<SemaphorePermit<'_>> {
        let permit = self.begin_operation().await?;
        self.with_current(|guard| {
            self.require_current(guard)?;
            let pending = guard.value.next(CutPhase::Pending {
                previous: guard.value.anchor()?.clone(),
                operation,
            })?;
            // Any uncertain publication must fence this in-memory instance too.
            guard.failed = true;
            self.authority.admit_pending(|| {
                self.frontier.compare_and_set(
                    &self.authority.scope().cut_owner_id,
                    &guard.value,
                    &pending,
                )?;
                Ok(())
            })?;
            guard.value = pending;
            guard.failed = false;
            Ok(())
        })?;
        Ok(permit)
    }

    async fn finish_mutation<T>(
        &self,
        _permit: SemaphorePermit<'_>,
        outcome: std::result::Result<T, CognitiveStoreError>,
    ) -> Result<T> {
        // Error/cancellation does not imply rollback. Leave durable Pending.
        let outcome = outcome?;
        let anchor = self.store.recovery_anchor().await?;
        self.with_current(|guard| {
            let current = guard.value.next(CutPhase::Current { anchor })?;
            guard.failed = true;
            self.frontier.compare_and_set(
                &self.authority.scope().cut_owner_id,
                &guard.value,
                &current,
            )?;
            guard.value = current;
            guard.failed = false;
            Ok(())
        })?;
        // Recording completion of the already admitted intent is not a fresh
        // grant. Any subsequent use checks the live registry again.
        Ok(outcome)
    }

    pub(super) fn check_access(&self, access: &CognitiveAccess) -> Result<()> {
        if access.agent_id() != self.owner_agent_id() {
            return Err(E::Invalid("wrong Memory source owner"));
        }
        Ok(())
    }

    pub(super) fn check_purpose(
        &self,
        consumer: &FederationConsumerAccess,
        purpose: &SharedExperiencePurposeV1,
    ) -> Result<()> {
        let expected = SharedExperiencePurposeV1::Replay {
            parameter_scope: self.authority.scope().replay_parameter_scope.clone(),
            artifact_consumer: self.owner_agent_id().clone(),
        };
        if consumer.agent_id() != self.owner_agent_id()
            || consumer.workspace_sha256() != &self.authority.scope().consumer_workspace_sha256
            || purpose != &expected
        {
            return Err(E::Invalid(
                "Memory Replay consumer or exact parameter scope",
            ));
        }
        Ok(())
    }

    pub async fn append_source(
        &self,
        access: &CognitiveAccess,
        draft: &SourceDraft,
    ) -> Result<SourceRevisionId> {
        self.check_access(access)?;
        if draft.scope != CognitiveScope::AgentPrivate
            || draft.content.len() > 1024 * 1024
            || draft.event_key.len() > 512
        {
            return Err(E::Invalid("bounded private source"));
        }
        let operation = hash(&(
            "append-private-source",
            access.agent_id(),
            access.workspace_sha256(),
            &draft.scope,
            &draft.kind,
            &draft.event_key,
            Sha256Digest::for_bytes(&draft.content),
            draft.content.len(),
            draft.observed_at_unix_seconds,
        ))?;
        let permit = self.begin_mutation(operation).await?;
        let result = self.store.append_source(access, draft).await;
        self.finish_mutation(permit, result).await
    }

    pub async fn create_memory(
        &self,
        access: &CognitiveAccess,
        draft: &MemoryDraft,
    ) -> Result<MemoryRevisionRecord> {
        self.check_access(access)?;
        if draft.revision.scope != CognitiveScope::AgentPrivate
            || draft.revision.content.len() > 64 * 1024
            || draft.revision.citations.len() > 32
            || draft.stable_key.len() > 512
        {
            return Err(E::Invalid("bounded private Memory"));
        }
        let operation = hash(&(
            "create-private-memory",
            access.agent_id(),
            access.workspace_sha256(),
            draft,
        ))?;
        let permit = self.begin_mutation(operation).await?;
        let result = self.store.create_memory(access, draft).await;
        self.finish_mutation(permit, result).await
    }

    pub async fn grant_shared_experience(
        &self,
        access: &CognitiveAccess,
        request: &SharedExperienceGrantV1,
        expected_revision: u64,
    ) -> Result<SharedExperienceUseV1> {
        self.check_access(access)?;
        self.check_purpose(&request.consumer, &request.purpose)?;
        let operation = hash(&(
            "grant-exact-self-replay",
            access.agent_id(),
            access.workspace_sha256(),
            request.memory_id.as_str(),
            request.memory_revision,
            request.consumer.agent_id(),
            request.consumer.workspace_sha256(),
            &self.authority.scope().replay_parameter_scope,
            request.expires_at_unix_seconds,
            expected_revision,
        ))?;
        let permit = self.begin_mutation(operation).await?;
        let result = self
            .store
            .grant_shared_experience(access, request, expected_revision)
            .await;
        self.finish_mutation(permit, result).await
    }

    pub async fn revoke_shared_experience(
        &self,
        access: &CognitiveAccess,
        usage: &SharedExperienceUseV1,
    ) -> Result<()> {
        self.check_access(access)?;
        self.check_purpose(usage.consumer(), usage.purpose())?;
        if usage.owner_id() != self.owner_agent_id() {
            return Err(E::Invalid("foreign grant"));
        }
        let operation = hash(&(
            "revoke-exact-self-replay",
            access.agent_id(),
            access.workspace_sha256(),
            usage.policy_id(),
            usage.policy_revision(),
            usage.owner_id(),
            usage.consumer().agent_id(),
            usage.consumer().workspace_sha256(),
            &self.authority.scope().replay_parameter_scope,
            usage.expires_at_unix_seconds(),
            usage.memory(),
        ))?;
        let permit = self.begin_mutation(operation).await?;
        let result = self.store.revoke_shared_experience(access, usage).await;
        self.finish_mutation(permit, result).await
    }

    /// Exactly one actual Memory owner, all original shard grants conjunctive.
    /// The original inner callback result AND source_postcheck pass through.
    /// This cannot issue ModelUpdate; the original typed entry still needs its
    /// separately issued exact model lease around journal.admit(...).run().
    pub async fn with_replay<T>(
        &self,
        consumer: &FederationConsumerAccess,
        target: &CellHeadMemoryReplayTargetV1,
        rows: &CellHeadSourceRowsViewV1,
        expected: &[SharedExperienceUseV1],
        budget: SharedReplayConsumerBudgetV1,
        consume: impl FnOnce(
            &CellHeadMemoryReplayEntryV1<'_>,
        ) -> std::result::Result<T, CellHeadTrainingErrorV1>,
    ) -> Result<SharedReplayConsumerOutcomeV1<std::result::Result<T, CellHeadTrainingErrorV1>>>
    {
        self.check_purpose(consumer, &target.purpose(consumer)?)?;
        let permit = self.begin_operation().await?;
        self.with_current(|current| self.require_current(current))?;
        let groups = [CellHeadMemoryPayloadGroupV1 {
            owner_id: self.owner_agent_id().clone(),
            policy_ids: expected
                .iter()
                .map(|usage| usage.policy_id().clone())
                .collect(),
        }];
        let owners = [SharedReplayOwnerV1 {
            store: &self.store,
            expected,
        }];
        let result = with_cell_head_memory_replay_v1(
            consumer,
            target,
            rows,
            &groups,
            &owners,
            budget,
            |entry| {
                // The same operation permit remains held throughout the
                // async replay and synchronous consumer. Each nested use takes
                // only a short data lock for the real cut and authority check.
                let check = || {
                    self.with_current(|current| self.require_current(current))
                        .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)
                };
                entry.with_additional_current(&check, consume)
            },
        )
        .await;
        drop(permit);
        Ok(result?)
    }
}
