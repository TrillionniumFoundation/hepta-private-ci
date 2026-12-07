//! Load only the exact original journal and original current owners.
//! Historical fields are descriptions; every use must enter original Replay.
use super::operator_action_sample::OperatorResult;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_runtime_config::OperatorConfigV1;
use super::operator_runtime_owners::OperatorLearningOwnersV1;
use super::operator_runtime_owners::reopen_operator_clock;
use codex_hepta_agentd::CalibratedCellActivationProfileV1;
use codex_hepta_agentd::CellHeadMemoryReplayTargetV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellActionHeadSpecV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadSourceRowsViewV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingColdRouteV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingInputsV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use std::sync::Arc;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CustodyScopeV1 {
    schema: String,
    control_id: String,
    run_id: String,
    original_config_sha256: String,
    separate_custody_is_operator_assertion: bool,
    whole_host_rollback_protection: bool,
}

pub(crate) struct OriginalOperatorTrainingV1 {
    pub route: CellHeadSourceSetTrainingColdRouteV1,
    pub journal: CellHeadSourceSetTrainingJournalV1<FileAnchorWitnessStore>,
    pub inputs: CellHeadSourceSetTrainingInputsV1,
    pub rows: CellHeadSourceRowsViewV1,
    pub candidate: CellHeadArtifactV1,
    pub policy_ids: Vec<Sha256Digest>,
    pub use_digest: Digest32,
    pub target: CellHeadMemoryReplayTargetV1,
    pub owners: OperatorLearningOwnersV1,
    pub clock: Arc<dyn AuthorityClock>,
}
impl OriginalOperatorTrainingV1 {
    pub(crate) async fn open(
        config: &OperatorConfigV1,
        original: &[u8],
        data: &PrivateOperatorDirectoryV1,
        custody: &PrivateOperatorDirectoryV1,
        expected_candidate: Digest32,
    ) -> OperatorResult<Self> {
        let retained: CustodyScopeV1 =
            serde_json::from_slice(&custody.read_file("scope.json", 16_384)?)?;
        let original_digest = Digest32::of_bytes(original);
        if retained.schema != "hepta.operator.host-custody.v1"
            || retained.control_id != config.control_id
            || retained.run_id != config.run_id
            || retained.original_config_sha256 != original_digest.to_string()
            || !retained.separate_custody_is_operator_assertion
            || retained.whole_host_rollback_protection
        {
            return Err("original custody identity or explicit trust profile differs".into());
        }
        if expected_candidate.is_zero() {
            return Err("candidate content pin is empty".into());
        }
        let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(
            &data.read_file("original-route.json", 4 * 1_048_576)?,
        )?;
        let witness = FileAnchorWitnessStore::open(
            custody.open_file("training.witness")?,
            JournalScope {
                scope_digest: original_digest,
                objective_digest: config.profile.objective_class_digest.parse()?,
            },
            Generation::new(1)?,
            2,
        )?;
        let mut journal = CellHeadSourceSetTrainingJournalV1::open(
            data.open_file("training.journal")?,
            witness,
            route.owners.clone(),
        )?;
        let (inputs, rows, candidate, policy_ids, use_digest) =
            journal.with_completed_readback(&route.request, |usage, completion| {
                let policies = usage
                    .owners()
                    .sources
                    .iter()
                    .map(|source| {
                        if source.owner_id.as_str() != config.agent_id {
                            return Err("original Replay source owner differs".into());
                        }
                        Sha256Digest::parse(source.authorization_id.as_str()).map_err(Into::into)
                    })
                    .collect::<OperatorResult<Vec<_>>>()?;
                Ok::<_, Box<dyn std::error::Error + Send + Sync>>((
                    usage.inputs().clone(),
                    usage.source_rows_view()?,
                    completion
                        .artifact
                        .clone()
                        .ok_or("original completion has no candidate")?,
                    policies,
                    usage.digest(),
                ))
            })??;
        let scope = CellScopeV1 {
            agent_id: StableId::new(&config.agent_id)?,
            cell_id: StableId::new(&config.cell_id)?,
            run_id: StableId::new(&config.run_id)?,
            principal_digest: Digest32::of_bytes(config.control_id.as_bytes()),
        };
        if inputs.request.scope != scope || inputs.request.proposal_id.as_str() != config.run_id {
            return Err("original journal scope differs from frozen configuration".into());
        }
        let parent_bytes =
            data.read_file("parent-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?;
        let candidate_bytes =
            data.read_file("candidate-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?;
        if parent_bytes != inputs.parent.to_bytes()?
            || candidate_bytes != candidate.to_bytes()?
            || Digest32::of_bytes(&candidate_bytes) != expected_candidate
        {
            return Err("original journal parent or candidate content pin differs".into());
        }
        // Derive the exact profile around the authenticated journal parent. Do not
        // reset a continued lineage to a newly constructed generation-one model.
        let profile = CalibratedCellActivationProfileV1::new(config.profile()?)?;
        let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
            &parent_bytes,
            CellActionHeadSpecV1 {
                artifact_digest: Digest32::of_bytes(&parent_bytes),
                source_profile_digest: profile.source_profile_digest(),
                source_input_width: 14,
                candidate_ids: config.profile()?.candidate_ids.to_vec(),
            },
        )?
        .binding()
        .clone();
        if binding != inputs.binding
            || inputs.parent.head().encoder_digest()
                != profile
                    .encoder_owner(inputs.parent.head().generation())?
                    .encoder_digest()
        {
            return Err("original source profile or ordered action identity differs".into());
        }
        let target = CellHeadMemoryReplayTargetV1::new(&inputs.parent, &inputs.binding, &scope)?;
        let clock = reopen_operator_clock(config, custody)?;
        let owners = OperatorLearningOwnersV1::open_existing(
            config,
            data,
            custody,
            clock.clone(),
            &inputs.parent,
            &inputs.binding,
            &scope,
        )
        .await?;
        Ok(Self {
            route,
            journal,
            inputs,
            rows,
            candidate,
            policy_ids,
            use_digest,
            target,
            owners,
            clock,
        })
    }
}
