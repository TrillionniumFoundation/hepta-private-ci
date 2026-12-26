//! Fresh, explicitly same-user authority provisioning for this narrow profile.

use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd::CalibratedCellActivationProfileV1;
use codex_hepta_agentd::CellHeadMemoryReplayTargetV1;
use codex_hepta_agentd::HostCurrentCutMemoryV1;
use codex_hepta_agentd::HostMemoryRecoveryScopeV1;
use codex_hepta_agentd::MemoryCurrentCutFrontierV1;
use codex_hepta_agentd::RegistryMemoryAuthorityV1;
use codex_hepta_agentd::host_memory_recovery_binding_v1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellActionHeadSpecV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadRidgePlanV1;
use codex_hepta_neuron::CellHeadUpdatePlanV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::operator_action_sample::NativeActionMemoryIngressV1;
use super::operator_action_sample::OperatorResult;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_runtime_config::OperatorConfigV1;

#[path = "operator_owner_reopen.rs"]
mod reopen;
pub(crate) use reopen::reopen_operator_clock;

const Q: i64 = 1 << 24;

pub(crate) fn new_operator_parent(
    config: &OperatorConfigV1,
) -> OperatorResult<(
    CellHeadArtifactV1,
    CellActionHeadBindingV1,
    CellHeadUpdatePlanV1,
)> {
    let profile = CalibratedCellActivationProfileV1::new(config.profile()?)?;
    let generation = Generation::new(/*value*/ 1)?;
    let cell = StableId::new(&config.cell_id)?;
    let encoder = profile.encoder_owner(generation)?;
    let weights = vec![0; 56];
    // Explicit new model: uniform two-action logits, value zero, uncertainty one.
    let bias = vec![Q / 2, Q / 2, 0, Q];
    let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell.clone(),
        generation,
        encoder.encoder_digest(),
        canonical_cell_head_digest_v1(
            &cell,
            generation,
            encoder.encoder_digest(),
            /*input_width*/ 14,
            /*action_width*/ 2,
            &weights,
            &bias,
            Q,
        ),
        /*input_width*/ 14,
        /*action_width*/ 2,
        weights,
        bias,
        Q,
    )?);
    let bytes = parent.to_bytes()?;
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: profile.source_profile_digest(),
            source_input_width: 14,
            candidate_ids: config.profile()?.candidate_ids.to_vec(),
        },
    )?
    .binding()
    .clone();
    Ok((parent, binding, operator_update_plan()))
}

pub(crate) fn operator_update_plan() -> CellHeadUpdatePlanV1 {
    CellHeadUpdatePlanV1 {
        ridge: CellHeadRidgePlanV1 {
            ridge: 0.01,
            maximum_parameter_delta_q24: 8 * Q,
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 1_000_000,
        },
        maximum_retention_error_increase_q48: 0,
        maximum_retention_output_delta_q24: Q as u64,
    }
}

pub(crate) fn operator_clock(
    config: &OperatorConfigV1,
    custody: &PrivateOperatorDirectoryV1,
) -> OperatorResult<Arc<dyn AuthorityClock>> {
    let owner = format!(
        "operator-clock:{}",
        Digest32::of_bytes(config.run_id.as_bytes())
    );
    let floor = Arc::new(FileAuthorityFrontierStoreV1::create(
        custody.child("clock-floor")?.descriptor()?,
        owner.clone(),
        /*initial*/ 0_u64,
    )?);
    Ok(Arc::new(HostAnchoredAuthorityClockV1::from_host(
        owner,
        HostAuthorityClockPolicyV1 {
            maximum_anchor_age: Duration::from_secs(3600),
            maximum_wall_clock_skew: Duration::from_secs(2),
        },
        floor,
    )?))
}

pub(crate) struct OperatorLearningOwnersV1 {
    pub memory: HostCurrentCutMemoryV1,
    pub access: CognitiveAccess,
    pub consumer: FederationConsumerAccess,
    pub registry: AuthorityLeaseRegistry,
    layout: HeptaAgentLayout,
    memory_authority: Arc<RegistryMemoryAuthorityV1>,
    memory_cut: Arc<FileAuthorityFrontierStoreV1<MemoryCurrentCutFrontierV1>>,
}

impl OperatorLearningOwnersV1 {
    pub(crate) async fn initialize(
        config: &OperatorConfigV1,
        data: &PrivateOperatorDirectoryV1,
        custody: &PrivateOperatorDirectoryV1,
        clock: Arc<dyn AuthorityClock>,
        parent: &CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        scope: &CellScopeV1,
    ) -> OperatorResult<Self> {
        let agent = codex_hepta_contracts::AgentId::parse(&config.agent_id)?;
        let fleet = data.child("memory")?;
        fleet.child("agents")?.child(agent.as_str())?;
        let layout = HeptaFleetRoot::parse(fleet.path().to_path_buf())?
            .layout()
            .agent(&agent);
        let workspace = config.workspace.canonicalize()?;
        if workspace != config.workspace {
            return Err("operator workspace must be canonical".into());
        }
        let consumer = FederationConsumerAccess::new(
            agent.clone(),
            Sha256Digest::for_bytes(workspace.as_os_str().as_encoded_bytes()),
        );
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = CellHeadMemoryReplayTargetV1::new(parent, binding, scope)?.purpose(&consumer)?
        else {
            return Err("operator target is not an exact Replay purpose".into());
        };
        if artifact_consumer != agent {
            return Err("operator Replay consumer changed".into());
        }
        let suffix =
            Digest32::of_bytes(&serde_json::to_vec(&(&config.control_id, &config.run_id))?);
        let registry_owner = format!("operator-registry:{suffix}");
        let registry_floor = Arc::new(FileAuthorityFrontierStoreV1::create(
            custody.child("registry-floor")?.descriptor()?,
            registry_owner.clone(),
            AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
        )?);
        let registry = AuthorityLeaseRegistry::open_state_dir_with_trust(
            data.child("registry-state")?.path(),
            registry_owner.clone(),
            clock.clone(),
            registry_floor,
        )?;
        let recovery = HostMemoryRecoveryScopeV1 {
            principal_id: config.control_id.clone(),
            registry_owner_id: registry_owner,
            owner_epoch: 1,
            cut_owner_id: format!("operator-memory:{suffix}"),
            // Explicit same-operator custody assertion, not third-party evidence.
            independent_custody_digest: Sha256Digest::for_bytes(
                custody.path().as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: parameter_scope,
        };
        let now = clock.now_unix_ms()?;
        let lease_id = format!("memory-owner:{suffix}");
        registry.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: lease_id.clone(),
                authority_epoch: 1,
                revision: 1,
                binding: host_memory_recovery_binding_v1(&layout, &recovery)?,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now
                    .checked_add(3_600_000)
                    .ok_or("Memory owner expiry overflow")?,
            },
            /*expected_revision*/ 0,
        )?;
        let memory_authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &layout,
            recovery.clone(),
            registry.verifier(),
            clock,
            &lease_id,
            /*revision*/ 1,
        )?);
        let memory_cut = Arc::new(FileAuthorityFrontierStoreV1::create(
            custody.child("memory-cut")?.descriptor()?,
            recovery.cut_owner_id.clone(),
            MemoryCurrentCutFrontierV1::uninitialized(&layout, &recovery)?,
        )?);
        let memory = HostCurrentCutMemoryV1::initialize_absent(
            &layout,
            memory_authority.clone(),
            memory_cut.clone(),
        )
        .await?;
        Ok(Self {
            memory,
            access: CognitiveAccess::agent_private(agent),
            consumer,
            registry,
            layout,
            memory_authority,
            memory_cut,
        })
    }

    /// Close SQLite and reopen against the retained independent current cut.
    /// No source/grant/fit/provider is replayed and no new authority is issued.
    pub(crate) async fn close_and_verify_current(
        self,
        ingress: &NativeActionMemoryIngressV1,
    ) -> OperatorResult<Vec<u8>> {
        let before = self.memory.current_anchor().await?;
        self.memory.close().await;
        let reopened = HostCurrentCutMemoryV1::open_current(
            &self.layout,
            self.memory_authority,
            self.memory_cut,
        )
        .await?;
        let received = ingress.readback(&reopened, &self.access).await?;
        let after = reopened.current_anchor().await?;
        if before != after {
            return Err("cold Memory current anchor changed".into());
        }
        let bytes = serde_json::to_vec(&(
            "actual-current-cut-close-reopen-and-citations-v2",
            before,
            after,
            received,
        ))?;
        reopened.close().await;
        Ok(bytes)
    }
}
