use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::IntelligenceAuthorityRollbackGuardV1;
use crate::IntelligenceAuthorityVerifierV1;
use crate::intelligence_authority_test_support::AuthorityDirectory;
use crate::intelligence_authority_test_support::authority_test_directory;
use crate::intelligence_authority_test_support::private_directory;

struct Fixture {
    _directory: AuthorityDirectory,
    root: PathBuf,
    fleet: PathBuf,
    agent: AgentId,
    home: PathBuf,
    run: PathBuf,
    workspace: PathBuf,
}

impl Fixture {
    fn new() -> Self {
        let directory = authority_test_directory().expect("private fixture root");
        let root = directory.path().to_path_buf();
        let fleet = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet.clone()).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet_root.clone()).expect("registry");
        let workspace = root.join("workspace");
        private_directory(&workspace).expect("workspace");
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").expect("agent identity");
        let binding =
            WorkspaceBinding::new(workspace.clone(), &fleet_root).expect("workspace binding");
        let manifest = AgentManifest::new(agent.clone(), binding, ResourceBudget::local_default())
            .expect("manifest");
        let record = registry.register(manifest).expect("register");
        registry
            .compare_and_transition(
                &agent,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .expect("start generation");
        Self {
            _directory: directory,
            root,
            fleet,
            agent,
            home: record.layout.home_root().to_path_buf(),
            run: record.layout.run_root().to_path_buf(),
            workspace,
        }
    }

    fn load(&self) -> AgentdConfig {
        AgentdConfig::load(
            self.fleet.clone(),
            self.agent.clone(),
            /*spawn_generation*/ 1,
            self.home.clone(),
            self.run.clone(),
            self.home.clone(),
            self.workspace.clone(),
        )
        .expect("load registered config")
    }

    fn runner(
        &self,
        guard: Arc<IntelligenceAuthorityRollbackGuardV1>,
    ) -> Arc<AgentdIntelligenceProductRunnerV1> {
        let verifier = IntelligenceAuthorityVerifierV1 {
            signer_id: "authority.signer".to_string(),
            signer_key_epoch: 1,
            verifying_key: SigningKey::from_bytes(&[7; 32]).verifying_key().to_bytes(),
        };
        Arc::new(
            AgentdIntelligenceProductRunnerV1::new(
                self.root.join("authority.json"),
                verifier,
                guard,
            )
            .expect("mandatory guarded runner"),
        )
    }
}

fn provision(path: &Path) -> Arc<IntelligenceAuthorityRollbackGuardV1> {
    Arc::new(
        IntelligenceAuthorityRollbackGuardV1::provision(
            path,
            /*initial_authority_epoch*/ 1,
            Digest32::of_bytes(b"host-provisioned authority checkpoint"),
        )
        .expect("explicit witness provision"),
    )
}

struct RuntimeOnlyProvider;

impl AgentdIntelligenceInvocationProviderV1 for RuntimeOnlyProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "provider is invoked only at runtime".to_string(),
        ))
    }
}

#[test]
fn canonical_intelligence_requires_external_durable_rollback_witness() {
    let fixture = Fixture::new();
    for root in [&fixture.home, &fixture.run] {
        let directory = root.join("authority-witness");
        private_directory(&directory).expect("private witness directory");
        let path = directory.join("floor.json");
        let guard = provision(&path);
        let before = std::fs::read(&path).expect("original witness");
        let current = guard.current().expect("original checkpoint");
        let error = fixture
            .load()
            .with_intelligence_product_runner(fixture.runner(Arc::clone(&guard)))
            .err()
            .expect("Agent-restored witness must be rejected");
        assert!(matches!(
            error,
            AgentdError::Invalid(message) if message.contains("outside Agent home/run")
        ));
        assert_eq!(guard.current().expect("unchanged checkpoint"), current);
        assert_eq!(std::fs::read(&path).expect("unchanged witness"), before);
    }

    let external = fixture.root.join("host-witness");
    private_directory(&external).expect("independent host directory");
    let path = external.join("floor.json");
    let guard = provision(&path);
    let before = std::fs::read(&path).expect("original external witness");
    let configured = fixture
        .load()
        .with_intelligence_invocation_provider(Arc::new(RuntimeOnlyProvider))
        .expect("explicit runtime provider")
        .with_intelligence_product_runner(fixture.runner(guard))
        .expect("external witness admits the runner");
    assert!(configured.intelligence_product_runner().is_some());
    assert!(configured.intelligence_invocation_provider().is_some());
    assert_eq!(
        std::fs::read(&path).expect("unchanged external witness"),
        before
    );
}

#[cfg(unix)]
#[test]
fn a_retained_witness_moved_into_agent_home_is_rejected_without_advancing() {
    let fixture = Fixture::new();
    let external = fixture.root.join("host-witness");
    private_directory(&external).expect("external witness directory");
    let path = external.join("floor.json");
    let guard = provision(&path);
    let before = std::fs::read(&path).expect("original witness");
    let moved = fixture.home.join("moved-witness");
    std::fs::rename(&external, &moved).expect("move the retained directory");
    let error = fixture
        .load()
        .with_intelligence_product_runner(fixture.runner(guard))
        .err()
        .expect("retained directory now belongs to Agent home");
    assert!(matches!(
        error,
        AgentdError::Invalid(message) if message.contains("outside Agent home/run")
    ));
    assert_eq!(
        std::fs::read(moved.join("floor.json")).expect("original floor retained"),
        before
    );
}

#[cfg(unix)]
#[test]
fn an_external_witness_rename_preserves_its_retained_directory_identity() {
    let fixture = Fixture::new();
    let external = fixture.root.join("host-witness");
    private_directory(&external).expect("external witness directory");
    let path = external.join("floor.json");
    let guard = provision(&path);
    let before = std::fs::read(&path).expect("original witness");
    let moved = fixture.root.join("moved-host-witness");
    std::fs::rename(&external, &moved).expect("rename the retained external directory");
    let configured = fixture
        .load()
        .with_intelligence_product_runner(fixture.runner(guard))
        .expect("the real retained directory is still independent");
    assert!(configured.intelligence_product_runner().is_some());
    assert_eq!(
        std::fs::read(moved.join("floor.json")).expect("unchanged external floor"),
        before
    );
}

#[cfg(windows)]
#[test]
fn an_agent_home_case_alias_does_not_make_the_witness_external() {
    use std::ffi::OsString;
    use std::os::windows::ffi::OsStrExt;
    use std::os::windows::ffi::OsStringExt;

    let fixture = Fixture::new();
    let directory = fixture.home.join("authority-witness");
    private_directory(&directory).expect("private witness directory");
    let spelling = directory
        .as_os_str()
        .encode_wide()
        .map(|unit| {
            if (u16::from(b'a')..=u16::from(b'z')).contains(&unit) {
                unit - u16::from(b'a') + u16::from(b'A')
            } else {
                unit
            }
        })
        .collect::<Vec<_>>();
    let alias = PathBuf::from(OsString::from_wide(&spelling));
    let path = alias.join("floor.json");
    let guard = provision(&path);
    let before = std::fs::read(&path).expect("original aliased witness");
    let error = fixture
        .load()
        .with_intelligence_product_runner(fixture.runner(guard))
        .err()
        .expect("case aliases refer to the same Agent home");
    assert!(matches!(
        error,
        AgentdError::Invalid(message) if message.contains("outside Agent home/run")
    ));
    assert_eq!(
        std::fs::read(&path).expect("unchanged aliased witness"),
        before
    );
}
