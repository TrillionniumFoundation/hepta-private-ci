//! Open original operator owners from retained custody; never bootstrap/renew.
use super::*;

pub(crate) fn reopen_operator_clock(
    config: &OperatorConfigV1,
    custody: &PrivateOperatorDirectoryV1,
) -> OperatorResult<Arc<dyn AuthorityClock>> {
    let owner = format!(
        "operator-clock:{}",
        Digest32::of_bytes(config.run_id.as_bytes())
    );
    let directory = PrivateOperatorDirectoryV1::open_existing(&custody.path().join("clock-floor"))?;
    let floor = Arc::new(FileAuthorityFrontierStoreV1::open_clock(
        directory.descriptor()?,
        owner.clone(),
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

impl OperatorLearningOwnersV1 {
    pub(crate) async fn open_existing(
        config: &OperatorConfigV1,
        data: &PrivateOperatorDirectoryV1,
        custody: &PrivateOperatorDirectoryV1,
        clock: Arc<dyn AuthorityClock>,
        parent: &CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        scope: &CellScopeV1,
    ) -> OperatorResult<Self> {
        data.check()?;
        custody.check()?;
        if data.path() != config.run_root || custody.path() != config.custody_root {
            return Err("original owner paths differ from frozen configuration".into());
        }
        let agent = codex_hepta_contracts::AgentId::parse(&config.agent_id)?;
        let fleet = PrivateOperatorDirectoryV1::open_existing(&data.path().join("memory"))?;
        let layout = HeptaFleetRoot::parse(fleet.path().to_path_buf())?
            .layout()
            .agent(&agent);
        PrivateOperatorDirectoryV1::open_existing(layout.agent_root())?;
        PrivateOperatorDirectoryV1::open_existing(layout.cognitive_root())?;
        let workspace = config.workspace.canonicalize()?;
        if workspace != config.workspace {
            return Err("original workspace is not canonical".into());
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
            return Err("original target is not Replay".into());
        };
        if artifact_consumer != agent {
            return Err("original consumer differs".into());
        }
        let suffix =
            Digest32::of_bytes(&serde_json::to_vec(&(&config.control_id, &config.run_id))?);
        let registry_owner = format!("operator-registry:{suffix}");
        let registry_directory =
            PrivateOperatorDirectoryV1::open_existing(&data.path().join("registry-state"))?;
        // The registry's general open supports genuine initial empty stores.
        // This recovery entry explicitly requires both original files first.
        registry_directory.open_file("authority-leases.json")?;
        registry_directory.open_file("authority-leases.lock")?;
        let registry_floor =
            PrivateOperatorDirectoryV1::open_existing(&custody.path().join("registry-floor"))?;
        let registry_floor = Arc::new(FileAuthorityFrontierStoreV1::open(
            registry_floor.descriptor()?,
            registry_owner.clone(),
        )?);
        let registry = AuthorityLeaseRegistry::open_state_dir_with_trust(
            registry_directory.path(),
            registry_owner.clone(),
            clock.clone(),
            registry_floor,
        )?;
        let recovery = HostMemoryRecoveryScopeV1 {
            principal_id: config.control_id.clone(),
            registry_owner_id: registry_owner,
            owner_epoch: 1,
            cut_owner_id: format!("operator-memory:{suffix}"),
            independent_custody_digest: Sha256Digest::for_bytes(
                custody.path().as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: parameter_scope,
        };
        let lease_id = format!("memory-owner:{suffix}");
        let actual = registry
            .read_lease(&lease_id)?
            .ok_or("original Memory owner lease is absent")?;
        let memory_authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &layout,
            recovery.clone(),
            registry.verifier(),
            clock,
            &lease_id,
            actual.lease.revision,
        )?);
        let cut_directory =
            PrivateOperatorDirectoryV1::open_existing(&custody.path().join("memory-cut"))?;
        let memory_cut = Arc::new(FileAuthorityFrontierStoreV1::open(
            cut_directory.descriptor()?,
            recovery.cut_owner_id,
        )?);
        let memory = HostCurrentCutMemoryV1::open_current(
            &layout,
            memory_authority.clone(),
            memory_cut.clone(),
        )
        .await?;
        data.check()?;
        custody.check()?;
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

    pub(crate) async fn close(self) {
        self.memory.close().await;
    }
}
