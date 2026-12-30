//! Configuration advertisement only; these fixtures do not grant run authority.
use std::fs;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use anyhow::Result;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_paths::HeptaFleetRoot;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::Fixture;
use super::WitnessMode;
use crate::AgentdCapability;
use crate::AgentdCapabilitySet;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV1;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::IntelligenceAuthorityVerifierV1;
use crate::intuition_policy_serving::ServingProfile;
use crate::state::AgentdState;

struct AdvertisementOnlyProvider {
    builds: Arc<AtomicUsize>,
}

impl AgentdIntelligenceInvocationProviderV1 for AdvertisementOnlyProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.builds.fetch_add(1, Ordering::SeqCst);
        Err(AgentdError::Protocol(
            "capability query must not build a canonical invocation".to_string(),
        ))
    }

    fn build_product_qualified(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<crate::AgentdProductQualifiedInvocationV1, AgentdError> {
        self.builds.fetch_add(1, Ordering::SeqCst);
        Err(AgentdError::Protocol(
            "capability query must not build a canonical invocation".to_string(),
        ))
    }
}

struct StateFixture {
    // Release the actual state owners before removing their directory.
    state: AgentdState,
    root: tempfile::TempDir,
}

impl StateFixture {
    fn new(profile: ServingProfile) -> Result<Self> {
        let root = tempfile::tempdir()?;
        let path = root.path().canonicalize()?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o700))?;
        }
        let fleet_path = path.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet_root.clone())?;
        let workspace = path.join("workspace");
        fs::create_dir(&workspace)?;
        let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let record = registry.register(AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(&workspace, &fleet_root)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let identity = AgentdIdentity {
            agent_id,
            layout: record.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet_path,
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: record.layout.app_server_socket().to_path_buf(),
        };
        let state = AgentdState::new_with_intuition_profile(
            identity,
            registry.clone(),
            /*event_capacity*/ 16,
            profile,
        )?;
        registry.compare_and_transition(
            &state.identity().agent_id,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )?;
        state.refresh_generation()?;
        state.mark_app_server_ready()?;
        Ok(Self { state, root })
    }

    fn attach_runner(&self) -> Result<()> {
        let key = SigningKey::from_bytes(&[41; 32]);
        let runner = crate::intelligence_authority_test_support::fixture_runner(
            self.root.path().join("intelligence-authority.json"),
            IntelligenceAuthorityVerifierV1 {
                signer_id: "authority.owner".to_string(),
                verifying_key: key.verifying_key().to_bytes(),
                signer_key_epoch: 1,
            },
        )?;
        self.state
            .intelligence_product
            .set(Arc::new(runner))
            .map_err(|_| anyhow::anyhow!("runner already attached"))
    }

    fn attach_provider(&self) -> Result<Arc<AtomicUsize>> {
        let builds = Arc::new(AtomicUsize::new(/*v*/ 0));
        self.state
            .intelligence_invocation
            .set(Arc::new(AdvertisementOnlyProvider {
                builds: Arc::clone(&builds),
            }))
            .map_err(|_| anyhow::anyhow!("provider already attached"))?;
        Ok(builds)
    }

    fn attach_host(&self, host: AgentdIntuitionPolicyHostV1) -> Result<()> {
        host.require_identity(
            &self.state.identity().agent_id,
            self.state.identity().spawn_generation,
        )?;
        self.state
            .intuition_policy
            .set(Arc::new(host))
            .map_err(|_| anyhow::anyhow!("host already attached"))
    }

    fn product_host(&self, product: &Fixture) -> Result<AgentdIntuitionPolicyHostV1> {
        // Use the real product constructor and the existing signed, durable
        // fixture's sole writer. Presence proves configuration, not permission.
        Ok(AgentdIntuitionPolicyHostV1::new_product(
            self.state.identity().agent_id.clone(),
            self.state.identity().spawn_generation,
            Arc::clone(&product.verifier),
            product.pins.clone(),
            Arc::clone(&product.learning),
        )?)
    }

    async fn capabilities(&self) -> Result<AgentdCapabilitySet> {
        let response = self
            .state
            .response(
                /*request_id*/ 1,
                self.state.identity().spawn_generation,
                AgentdMethod::Capabilities,
            )
            .await?;
        let AgentdPayload::Capabilities(capabilities) = response.payload else {
            anyhow::bail!("expected the actual Capabilities response");
        };
        Ok(capabilities)
    }
}

fn with_canonical(mut original: AgentdCapabilitySet) -> Result<AgentdCapabilitySet> {
    original.capabilities.push(
        AgentdCapability::new(
            crate::AGENTD_CAPABILITY_CANONICAL_INTELLIGENCE_V1,
            /*major*/ 1,
            /*minor*/ 0,
        )
        .map_err(anyhow::Error::msg)?,
    );
    AgentdCapabilitySet::new(original.capabilities).map_err(anyhow::Error::msg)
}

#[tokio::test]
async fn production_missing_host_does_not_advertise_canonical() -> Result<()> {
    let fixture = StateFixture::new(ServingProfile::Production)?;
    let before = fixture.capabilities().await?;
    fixture.attach_runner()?;
    let builds = fixture.attach_provider()?;

    assert_eq!(fixture.capabilities().await?, before);
    assert!(matches!(
        fixture.state.require_intuition_host_configuration(),
        Err(AgentdError::Invalid(code))
            if code == "agentd.intuition.service.production_product_host_required"
    ));
    assert_eq!(builds.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn production_legacy_host_does_not_advertise_canonical() -> Result<()> {
    let product = Fixture::new(WitnessMode::Writable)?;
    let fixture = StateFixture::new(ServingProfile::Production)?;
    let before = fixture.capabilities().await?;
    fixture.attach_runner()?;
    let builds = fixture.attach_provider()?;
    fixture.attach_host(AgentdIntuitionPolicyHostV1::new(
        fixture.state.identity().agent_id.clone(),
        fixture.state.identity().spawn_generation,
        Arc::clone(&product.verifier),
        AgentdIntuitionPolicyPinsV1 {
            model_artifact_digest: product.pins.model_artifact_digest,
            scorer_contract_digest: product.pins.scorer_contract_digest,
            rng_owner_digest: product.pins.rng_owner_digest,
        },
    )?)?;

    assert_eq!(fixture.capabilities().await?, before);
    assert!(matches!(
        fixture.state.require_intuition_host_configuration(),
        Err(AgentdError::Invalid(code))
            if code == "agentd.intuition.service.production_product_host_required"
    ));
    assert_eq!(builds.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn production_product_host_advertises_configuration_without_invoking_owners() -> Result<()> {
    let product = Fixture::new(WitnessMode::Writable)?;
    let fixture = StateFixture::new(ServingProfile::Production)?;
    let before = fixture.capabilities().await?;
    fixture.attach_runner()?;
    let builds = fixture.attach_provider()?;
    fixture.attach_host(fixture.product_host(&product)?)?;

    assert_eq!(fixture.capabilities().await?, with_canonical(before)?);
    fixture.state.require_intuition_host_configuration()?;
    assert_eq!(builds.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn explicit_development_and_test_profiles_preserve_hostless_compatibility() -> Result<()> {
    for profile in [ServingProfile::Development, ServingProfile::Test] {
        let fixture = StateFixture::new(profile)?;
        let before = fixture.capabilities().await?;
        fixture.attach_runner()?;
        let builds = fixture.attach_provider()?;

        assert_eq!(fixture.capabilities().await?, with_canonical(before)?);
        fixture.state.require_intuition_host_configuration()?;
        assert_eq!(builds.load(Ordering::SeqCst), 0);
    }
    Ok(())
}

#[tokio::test]
async fn product_host_does_not_advertise_partial_canonical_pairs() -> Result<()> {
    enum Installed {
        Runner,
        Provider,
    }
    let product = Fixture::new(WitnessMode::Writable)?;
    for installed in [Installed::Runner, Installed::Provider] {
        let fixture = StateFixture::new(ServingProfile::Production)?;
        fixture.attach_host(fixture.product_host(&product)?)?;
        let before = fixture.capabilities().await?;
        match installed {
            Installed::Runner => fixture.attach_runner()?,
            Installed::Provider => {
                let builds = fixture.attach_provider()?;
                assert_eq!(fixture.capabilities().await?, before);
                assert_eq!(builds.load(Ordering::SeqCst), 0);
                continue;
            }
        }
        assert_eq!(fixture.capabilities().await?, before);
    }
    Ok(())
}
