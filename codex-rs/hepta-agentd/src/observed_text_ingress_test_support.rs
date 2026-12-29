use std::fs;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use codex_hepta_memory::CognitiveRecoveryRequirement;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_memory::workspace_binding_digest;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use serde_json::Value;
use tempfile::TempDir;

use super::AgentdObservedTextIngressV1;
use super::socket_test_support::binding;
use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdProductionWriterHost;

pub(super) const INPUT: &str = "用户 asks: preserve all observed bytes ✓";
pub(super) const OUTPUT: &str = "An unverified generated answer: α < β.";
pub(super) const LEASE: &str = "observed-source-control";
const OWNER: &str = "00000000-0000-4000-8000-00000000d831";

pub(super) fn now_seconds() -> i64 {
    i64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("Unix time")
            .as_secs(),
    )
    .expect("i64 time")
}

pub(super) fn trace(id: &str, observations: Value) {
    eprintln!(
        "OBSERVED_SOURCE_CONTROL_V1 {}",
        serde_json::json!({
            "schema":"hepta.observed-source-control.v1","case":id,"observations":observations,
            "test_executable":std::env::current_exe().expect("actual control executable"),
            "process_id":std::process::id(),
            "real_user_authorization":false,"provider_calls":0,"model_calls":0
        })
    );
}

pub(super) struct OwnerFixture {
    pub temp: TempDir,
    pub config: AgentdConfig,
    pub access: CognitiveAccess,
    pub authority: ProductionAuthorityLease,
    pub verifier: Arc<dyn ProductionAuthorityVerifier>,
    pub authority_live: Arc<AtomicBool>,
    pub verifier_calls: Arc<AtomicUsize>,
    pub initial_cut: CognitiveRecoveryAnchor,
    pub host: Option<AgentdProductionWriterHost>,
}

// Match the module gate in observed_text_ingress.rs at the fixture's
// implementation site. The writer fixture is only built by Unix tests.
#[cfg(all(test, unix))]
impl OwnerFixture {
    pub async fn new() -> Self {
        let temp = TempDir::new().expect("temporary owner");
        let root = temp
            .path()
            .canonicalize()
            .expect("canonical temporary root");
        let fleet_path = root.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("fleet registry");
        let workspace = root.join("workspace");
        fs::create_dir(&workspace).expect("workspace");
        let owner = AgentId::parse(OWNER).expect("fixture owner");
        let workspace_binding =
            WorkspaceBinding::new(workspace.clone(), &fleet).expect("workspace binding");
        let manifest = AgentManifest::new(
            owner.clone(),
            workspace_binding,
            ResourceBudget::local_default(),
        )
        .expect("agent manifest");
        let record = registry.register(manifest).expect("register fixture owner");
        registry
            .compare_and_transition(
                &owner,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .expect("fixture owner starting");
        let config = AgentdConfig::load(
            fleet_path,
            owner.clone(),
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("actual Agentd identity");
        let access = CognitiveAccess::workspace_private(
            owner.clone(),
            workspace_binding_digest(&config.identity().workspace),
        );
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner,
            Sha256Digest::for_bytes(b"observed-source-test-grant"),
            /*authority_epoch*/ 13,
            /*owner_epoch*/ 17,
            u64::try_from(now_seconds()).expect("positive now") + 600,
            ProductionAuthorityToken::from_verified_bytes(b"observed-source-test-fence".to_vec())
                .expect("test token"),
        )
        .expect("test authority");
        let expected_authority = authority.clone();
        let authority_live = Arc::new(AtomicBool::new(true));
        let live = Arc::clone(&authority_live);
        let verifier_calls = Arc::new(AtomicUsize::new(0));
        let calls = Arc::clone(&verifier_calls);
        // Test-only external verifier. This fixture never enrolls production authority.
        let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
            move |observed: &ProductionAuthorityLease, expected_owner: &AgentId| {
                calls.fetch_add(1, Ordering::SeqCst);
                if !live.load(Ordering::SeqCst) {
                    return Err("test source authority revoked".to_string());
                }
                if observed != &expected_authority || &observed.agent_id != expected_owner {
                    return Err("test authority association differs".to_string());
                }
                Ok(())
            },
        );
        let store = CognitiveStore::open(&config.identity().layout)
            .await
            .expect("initial fixture store");
        let predecessor = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority.clone(),
            Arc::clone(&verifier),
            LEASE,
            /*generation*/ 1,
        )
        .await
        .expect("initial actual writer");
        let initial_cut = predecessor
            .recovery_anchor()
            .await
            .expect("independent initial cut");
        drop(predecessor);
        store.close().await;
        let mut fixture = Self {
            temp,
            config,
            access,
            authority,
            verifier,
            authority_live,
            verifier_calls,
            initial_cut: initial_cut.clone(),
            host: None,
        };
        fixture
            .open_recovered(&initial_cut, /*generation*/ 1)
            .await
            .expect("actual recovered host");
        assert_eq!(fixture.cut().await, initial_cut);
        fixture
    }

    pub fn host(&self) -> &AgentdProductionWriterHost {
        self.host.as_ref().expect("fixture has actual host")
    }

    pub fn ingress(&self) -> AgentdObservedTextIngressV1 {
        AgentdObservedTextIngressV1::bind(self.host(), self.access.clone(), binding())
            .expect("explicit fixture owner/HMI composition")
    }

    pub fn store(&self) -> Arc<CognitiveStore> {
        Arc::clone(
            self.host()
                .cognitive_runtime()
                .available_store()
                .expect("same recovered read side"),
        )
    }

    pub async fn cut(&self) -> CognitiveRecoveryAnchor {
        self.host()
            .writer()
            .recovery_anchor()
            .await
            .expect("actual owner cut")
    }

    pub async fn assert_no_memory(&self, id: &str) {
        let memory_id = StableMemoryId::parse(id).expect("owner-derived memory ID");
        assert!(matches!(
            self.store().latest_memory(&self.access, &memory_id).await,
            Err(CognitiveStoreError::Invalid(message)) if message == "memory does not exist"
        ));
    }

    pub async fn close_host(&mut self) {
        if let Some(host) = self.host.take() {
            let store = Arc::clone(
                host.cognitive_runtime()
                    .available_store()
                    .expect("recovered store"),
            );
            drop(host);
            store.as_ref().clone().close().await;
        }
    }

    pub async fn open_recovered(
        &mut self,
        cut: &CognitiveRecoveryAnchor,
        generation: u64,
    ) -> Result<(), AgentdError> {
        assert!(
            self.host.is_none(),
            "old host must be closed before recovery"
        );
        self.host = Some(
            AgentdProductionWriterHost::open_with_recovery(
                &self.config,
                CognitiveRecoveryRequirement::ExactCurrentCut(cut),
                self.authority.clone(),
                Arc::clone(&self.verifier),
                LEASE,
                generation,
            )
            .await?,
        );
        Ok(())
    }

    pub async fn close(mut self) {
        self.close_host().await;
    }
}
