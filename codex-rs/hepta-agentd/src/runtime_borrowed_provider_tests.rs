//! The explicit provider capability cannot replace current evidence admission.
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use anyhow::Result;
use base64::Engine;
use codex_app_server::BorrowedProviderAuthStore;
use codex_arg0::Arg0DispatchPaths;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use serde_json::json;

use crate::AgentdConfig;
use crate::AgentdError;

struct Fixture {
    _root: tempfile::TempDir,
    fleet: HeptaFleetRoot,
    agent_id: AgentId,
    source: PathBuf,
    home: PathBuf,
    run: PathBuf,
    workspace: PathBuf,
}

impl Fixture {
    fn new() -> Result<Self> {
        let root = tempfile::tempdir()?;
        let path = root.path().canonicalize()?;
        let source = path.join("provider");
        let workspace = path.join("workspace");
        for directory in [&source, &workspace] {
            std::fs::create_dir(directory)?;
            std::fs::set_permissions(directory, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
        }
        let fleet = HeptaFleetRoot::parse(path.join("fleet"))?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let record = registry.register(AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(&workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let payload = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(
            json!({
                "https://api.openai.com/auth": {
                    "chatgpt_account_id": "fixture-account",
                    "chatgpt_user_id": "fixture-user"
                }
            })
            .to_string(),
        );
        private_file(
            &source.join("auth.json"),
            &json!({
                "auth_mode": "chatgpt", "OPENAI_API_KEY": null,
                "tokens": {"id_token": format!("header.{payload}.signature"),
                    "access_token": "synthetic-access", "refresh_token": "synthetic-refresh",
                    "account_id": "fixture-account"},
                "last_refresh": "2099-01-01T00:00:00Z"
            })
            .to_string(),
        )?;
        for home in [source.as_path(), record.layout.home_root()] {
            private_file(
                &home.join("config.toml"),
                "cli_auth_credentials_store = 'file'\n",
            )?;
        }
        Ok(Self {
            _root: root,
            fleet,
            agent_id,
            source,
            home: record.layout.home_root().to_path_buf(),
            run: record.layout.run_root().to_path_buf(),
            workspace,
        })
    }

    fn config(&self) -> Result<AgentdConfig> {
        Ok(AgentdConfig::load(
            self.fleet.as_path().to_path_buf(),
            self.agent_id.clone(),
            /*spawn_generation*/ 1,
            self.home.clone(),
            self.run.clone(),
            self.home.clone(),
            self.workspace.clone(),
        )?)
    }
}

fn private_file(path: &Path, contents: &str) -> Result<()> {
    std::fs::write(path, contents)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(/*mode*/ 0o600))?;
    Ok(())
}

#[tokio::test]
async fn borrowed_provider_entry_still_requires_the_original_evidence_recovery() -> Result<()> {
    let fixture = Fixture::new()?;
    let provider = BorrowedProviderAuthStore::open_for_operator(
        &fixture.source,
        &fixture.home,
        &fixture.workspace,
    )
    .await?;
    let original = std::fs::read(fixture.source.join("auth.json"))?;
    let result = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        super::run_with_borrowed_provider_auth_store(
            fixture.config()?,
            Arg0DispatchPaths::default(),
            provider,
        ),
    )
    .await?;
    let Err(AgentdError::Invalid(message)) = result else {
        anyhow::bail!("borrowed startup did not preserve missing-recovery rejection");
    };
    assert_eq!(
        message,
        "kernel.evidence recovery_required: PQ recovery frontier and signer trust are required before Agentd startup"
    );
    assert!(!fixture.home.join("auth.json").exists());
    assert_eq!(std::fs::read(fixture.source.join("auth.json"))?, original);
    assert!(
        !fixture
            .fleet
            .layout()
            .agent(&fixture.agent_id)
            .app_server_socket()
            .exists()
    );
    Ok(())
}

#[tokio::test]
async fn borrowed_provider_entry_rejects_a_capability_bound_to_another_home() -> Result<()> {
    let fixture = Fixture::new()?;
    let other_home = fixture.source.with_file_name("other-home");
    std::fs::create_dir(&other_home)?;
    std::fs::set_permissions(&other_home, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
    let provider = BorrowedProviderAuthStore::open_for_operator(
        &fixture.source,
        &other_home,
        &fixture.workspace,
    )
    .await?;
    let original = std::fs::read(fixture.source.join("auth.json"))?;
    let result = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        super::run_with_borrowed_provider_auth_store(
            fixture.config()?,
            Arg0DispatchPaths::default(),
            provider,
        ),
    )
    .await?;
    assert!(matches!(result, Err(AgentdError::Io(error))
        if error.kind() == std::io::ErrorKind::PermissionDenied));
    assert!(!fixture.home.join("auth.json").exists());
    assert_eq!(std::fs::read(fixture.source.join("auth.json"))?, original);
    assert!(
        !fixture
            .fleet
            .layout()
            .agent(&fixture.agent_id)
            .app_server_socket()
            .exists()
    );
    Ok(())
}
