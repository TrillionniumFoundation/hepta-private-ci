//! Consume actual daemon observations through CurrentCut Memory and the strict
//! original numerical learner. Administration belongs to the explicit host.
//! No Outcome, independent evaluation, production adoption or FinalUse is minted.
//! All partial Memory/lease writes remain under the original attempt identity;
//! an error/cancellation never authorizes retrying canonical tasks or a cold fit.

use std::fs::File;

use crate::CellHeadMemoryReplayTargetV1;
use crate::CellHeadSourceSetModelUpdateLeaseV1;
use crate::HostCurrentCutMemoryV1;
use crate::cell_head_source_set_model_update_binding_v1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_memory::SharedReplayConsumerOutcomeV1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingBudgetV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingOwnerBindingV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1;
use codex_hepta_neuron::CellHeadTrainingCompletionV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellHeadUpdatePlanV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdCellLearningDatasetV1;
pub type CellLearningTrainingResultV1<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "cell_learning_replay.rs"]
mod replay;
pub use replay::CellLearningCandidateRouteV1;

pub struct CellLearningRuntimeOwnersV1<'a> {
    pub memory: &'a HostCurrentCutMemoryV1,
    pub access: &'a CognitiveAccess,
    pub consumer: &'a FederationConsumerAccess,
    /// Actual administrator selected by the operator, never supplied by a model.
    pub model_admin: &'a AuthorityLeaseRegistry,
    /// The binary injects its protected host-anchored clock and external floor.
    pub clock: &'a dyn AuthorityClock,
}

pub struct CellLearningTargetV1<'a> {
    pub parent: &'a CellHeadArtifactV1,
    pub binding: &'a CellActionHeadBindingV1,
    pub plan: &'a CellHeadUpdatePlanV1,
}

pub struct CellLearningTrainingAttemptV1 {
    pub proposal_id: StableId,
    pub training_owner_id: StableId,
    pub model_lease_id: StableId,
    pub fit_budget: CellUpdateBudgetV1,
    pub journal_budget: CellHeadSourceSetTrainingBudgetV1,
    pub replay_budget: SharedReplayConsumerBudgetV1,
    pub lease_lifetime_ms: u64,
    /// The binary must route to fresh exclusive files only on first admission.
    pub journal_file: File,
    pub witness: FileAnchorWitnessStore,
}

/// Preserve the actual result even if source release/time postchecking failed.
/// Retain the original request/journal for readback; never turn an inner error
/// or missing acknowledgement into a new training attempt.
pub struct CellLearningTrainingExecutionV1 {
    pub route: CellLearningCandidateRouteV1,
    pub elapsed_nanos: u128,
    pub result: SharedReplayConsumerOutcomeV1<
        Result<CellHeadTrainingCompletionV1, CellHeadTrainingErrorV1>,
    >,
}

/// The persistence callback receives the genuine private preview after releasing
/// Memory locks and before issuing ModelUpdate. It must fsync the original cold
/// routing record; it is not an approval, source verifier or capability creator.
pub async fn train_agentd_cell_observations_v1(
    dataset: &AgentdCellLearningDatasetV1,
    target: CellLearningTargetV1<'_>,
    owners: CellLearningRuntimeOwnersV1<'_>,
    attempt: CellLearningTrainingAttemptV1,
    persist_original_preview: impl FnOnce(
        &CellHeadSourceSetTrainingPreviewV1,
    ) -> CellLearningTrainingResultV1<()>,
) -> CellLearningTrainingResultV1<CellLearningTrainingExecutionV1> {
    let started = std::time::Instant::now();
    let data = dataset.data();
    if owners.memory.owner_agent_id() != owners.access.agent_id()
        || owners.memory.owner_agent_id() != owners.consumer.agent_id()
        || owners.consumer.agent_id().as_str() != data.scope.agent_id.as_str()
        || !(1_000..=60_000).contains(&attempt.lease_lifetime_ms)
        || owners
            .model_admin
            .read_lease(attempt.model_lease_id.as_str())?
            .is_some()
    {
        return Err("operator owner mismatch, lease lifetime or existing attempt lease".into());
    }
    owners.clock.now_unix_ms()?;
    let mut learner = dataset.learner(target.parent, target.binding, target.plan)?;
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in learner.trainable_parameters() {
        mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(parameter.as_str().as_bytes());
    }
    let request = CellUpdateRequestV1 {
        proposal_id: attempt.proposal_id.clone(),
        scope: data.scope.clone(),
        base_bundle_digest: learner.proposal_base_digest(),
        source_frontier: data.source_frontier,
        dataset_digest: learner.dataset_digest(),
        dataset_bytes: learner.dataset_bytes(),
        credit_profile_digest: data.credit_profile_digest,
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: learner.trainable_parameters().to_vec(),
        from_generation: target.parent.head().generation(),
        candidate_generation: target.parent.head().generation().next()?,
        budget: attempt.fit_budget,
    };
    if request.budget.maximum_dataset_bytes < learner.dataset_bytes()
        || request.budget.maximum_steps < learner.steps_bound()
        || request.budget.maximum_working_bytes < learner.working_bytes_bound()
        || request.budget.maximum_elapsed_micros == 0
    {
        return Err("operator fit budget does not cover the actual bounded learner".into());
    }
    let rows = learner.source_rows_view(target.binding)?;
    let replay_target =
        CellHeadMemoryReplayTargetV1::new(target.parent, target.binding, &data.scope)?;
    let purpose = replay_target.purpose(owners.consumer)?;
    // Memory uses the same operator host's Unix seconds internally. Its evidence
    // time is not a third-party attestation or an independent usefulness claim.
    let observed_at = i64::try_from(owners.clock.now_unix_ms()? / 1000)?;
    let expires_at = observed_at
        .checked_add(300)
        .ok_or("Memory expiry overflow")?;
    // These source bodies can only come from privately constructed daemon
    // observations. This owner records their association, not teacher truth.
    let mut citations = Vec::new();
    for (digest, content) in dataset.evidence() {
        citations.push(
            owners
                .memory
                .append_source(
                    owners.access,
                    &codex_hepta_memory::SourceDraft {
                        scope: CognitiveScope::AgentPrivate,
                        kind: codex_hepta_memory::LedgerSourceKind::AssistantConclusion,
                        event_key: format!("cell-learning:{}:{digest}", attempt.proposal_id),
                        content: content.clone(),
                        observed_at_unix_seconds: observed_at,
                    },
                )
                .await?,
        );
    }
    let mut uses = Vec::new();
    for (index, content) in rows.to_memory_shards(64 * 1024)?.into_iter().enumerate() {
        // Verified means this exact physical association and row encoding were
        // checked, not that the teacher chose correctly or produced useful gain.
        let memory = owners
            .memory
            .create_memory(
                owners.access,
                &MemoryDraft {
                    stable_key: format!(
                        "daemon-cell-learning-rows:{}:{index}",
                        attempt.proposal_id
                    ),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content,
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: observed_at,
                        valid_to_unix_seconds: Some(expires_at),
                        citations: citations.clone(),
                    },
                },
            )
            .await?;
        uses.push(
            owners
                .memory
                .grant_shared_experience(
                    owners.access,
                    &SharedExperienceGrantV1 {
                        memory_id: memory.id.memory_id,
                        memory_revision: memory.id.revision,
                        consumer: owners.consumer.clone(),
                        purpose: purpose.clone(),
                        expires_at_unix_seconds: expires_at,
                    },
                    /*expected_revision*/ 0,
                )
                .await?,
        );
    }
    let update_owner_id = StableId::new(owners.model_admin.owner_id())?;
    let first = owners
        .memory
        .with_replay(
            owners.consumer,
            &replay_target,
            &rows,
            &uses,
            attempt.replay_budget,
            |entry| {
                let mut journal = CellHeadSourceSetTrainingJournalV1::open(
                    attempt.journal_file,
                    attempt.witness,
                    CellHeadSourceSetTrainingOwnerBindingV1 {
                        budget: attempt.journal_budget,
                        training_owner_id: attempt.training_owner_id,
                        attempt_id: attempt.proposal_id,
                        sources: entry.source_grants().to_vec(),
                        update_owner_id,
                        update_authorization_id: attempt.model_lease_id.clone(),
                    },
                )?;
                let preview = journal.preview(&learner, &request, target.binding)?;
                Ok((journal, preview))
            },
        )
        .await?;
    let (mut journal, preview) = match first.outcome {
        Ok(pair) => pair,
        Err(error) => {
            return Err(format!(
                "preview callback refused: {error}; first source_postcheck: {:?}",
                first.source_postcheck,
            )
            .into());
        }
    };
    // This is descriptive persistence only. Preserve an actually produced
    // preview even if the independently returned postcheck refused it; no
    // ModelUpdate grant or fit may follow either failed boundary.
    let persisted = persist_original_preview(&preview);
    if persisted.is_err() || first.source_postcheck.is_err() {
        return Err(format!(
            "preview callback succeeded; preview persistence: {persisted:?}; first source_postcheck: {:?}",
            first.source_postcheck,
        ).into());
    }
    // This is explicit same-operator administration, outside all Memory locks.
    // The learner subsequently receives only the registry's real verifier.
    let issued_at = owners.clock.now_unix_ms()?;
    let lease = AuthorityLease {
        schema_version: 1,
        lease_id: attempt.model_lease_id.to_string(),
        authority_epoch: owners.model_admin.frontier()?.authority_epoch,
        revision: 1,
        binding: cell_head_source_set_model_update_binding_v1(&preview)?,
        issued_at_unix_ms: issued_at,
        expires_at_unix_ms: issued_at
            .checked_add(attempt.lease_lifetime_ms)
            .ok_or("ModelUpdate lease expiry overflow")?,
    };
    owners
        .model_admin
        .put_lease(lease, /*expected_revision*/ 0)?;
    let model = CellHeadSourceSetModelUpdateLeaseV1::new(
        owners.model_admin.verifier(),
        attempt.model_lease_id,
        /*revision*/ 1,
    )?;
    let result = owners
        .memory
        .with_replay(
            owners.consumer,
            &replay_target,
            &rows,
            &uses,
            attempt.replay_budget,
            |entry| {
                let mut authorization = entry.authorization(&model);
                journal
                    .admit(&mut learner, &request, target.binding, &mut authorization)?
                    .run()
            },
        )
        .await?;
    Ok(CellLearningTrainingExecutionV1 {
        route: CellLearningCandidateRouteV1 {
            request,
            journal,
            memory_uses: uses,
            replay_target,
            rows,
        },
        elapsed_nanos: started.elapsed().as_nanos(),
        result,
    })
}
