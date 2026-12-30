use super::*;
use base64::Engine;
use codex_app_server_protocol::JSONRPCRequest;
use codex_app_server_protocol::RequestId;
use codex_config::ConfigLayerStack;
use codex_config::ConfigRequirements;
use codex_config::ConfigRequirementsToml;
use codex_config::RequirementSource;
use codex_config::Sourced;
use codex_protocol::config_types::ForcedLoginMethod;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::os::unix::fs::PermissionsExt;

struct Fixture {
    _root: tempfile::TempDir,
    source: PathBuf,
    runtime: PathBuf,
    workspace: PathBuf,
}

impl Fixture {
    fn new() -> io::Result<Self> {
        let root = tempfile::tempdir()?;
        let root_path = root.path().canonicalize()?;
        let [source, runtime, workspace] =
            ["provider", "runtime", "workspace"].map(|name| root_path.join(name));
        for path in [&source, &runtime, &workspace] {
            std::fs::create_dir(path)?;
            std::fs::set_permissions(path, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
        }
        let fixture = Self {
            _root: root,
            source,
            runtime,
            workspace,
        };
        fixture.chatgpt("fixture-account", "synthetic-access")?;
        Ok(fixture)
    }

    async fn open(&self) -> io::Result<BorrowedProviderAuthStore> {
        BorrowedProviderAuthStore::open_for_operator(&self.source, &self.runtime, &self.workspace)
            .await
    }

    async fn config(&self) -> io::Result<Config> {
        load_source(&self.runtime, &self.workspace).await
    }

    fn chatgpt(&self, account: &str, token: &str) -> io::Result<()> {
        let payload = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(json!({
            "https://api.openai.com/auth": {"chatgpt_account_id": account, "chatgpt_user_id": "fixture-user"}
        }).to_string());
        private_file(&self.source.join("auth.json"), &json!({
            "auth_mode": "chatgpt", "OPENAI_API_KEY": null,
            "tokens": {"id_token": format!("header.{payload}.signature"),
                "access_token": token, "refresh_token": "synthetic-refresh", "account_id": account},
            "last_refresh": "2099-01-01T00:00:00Z"
        }).to_string())
    }
}

fn private_file(path: &Path, contents: &str) -> io::Result<()> {
    std::fs::write(path, contents)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
}

#[tokio::test]
async fn borrowed_provider_auth_keeps_runtime_home_and_default_auth_independent() -> io::Result<()>
{
    let fixture = Fixture::new()?;
    let config = fixture.config().await?;
    let original = std::fs::read(fixture.source.join("auth.json"))?;
    assert!(
        runtime_auth_manager(&config, /*borrowed*/ None)
            .await?
            .auth_cached()
            .is_none()
    );
    let store = fixture.open().await?;
    let manager = runtime_auth_manager(&config, Some(&store)).await?;
    assert!(matches!(manager.auth_cached(), Some(CodexAuth::Chatgpt(_))));
    assert_eq!(config.codex_home.as_path(), fixture.runtime.as_path());
    assert_eq!(config.sqlite_config().home(), fixture.runtime.as_path());
    assert!(!fixture.runtime.join("auth.json").exists());
    assert_eq!(std::fs::read(fixture.source.join("auth.json"))?, original);
    Ok(())
}

#[tokio::test]
async fn borrowed_provider_auth_rejects_either_sides_policy_and_provider_mismatch() -> io::Result<()>
{
    let fixture = Fixture::new()?;
    let store = fixture.open().await?;
    let original = fixture.config().await?;
    let mut variants = Vec::new();
    let mut config = original.clone();
    config.forced_login_method = Some(ForcedLoginMethod::Chatgpt);
    variants.push(config);
    let mut config = original.clone();
    config.forced_chatgpt_workspace_id = Some(vec!["different-workspace".into()]);
    variants.push(config);
    let mut config = original.clone();
    config.cli_auth_credentials_store_mode = AuthCredentialsStoreMode::Auto;
    variants.push(config);
    let mut config = original.clone();
    config.chatgpt_base_url = "https://different.invalid".into();
    variants.push(config);
    let mut config = original.clone();
    config.model_provider.base_url = Some("https://different.invalid/v1".into());
    variants.push(config);
    let mut config = original.clone();
    config.config_layer_stack = ConfigLayerStack::new(
        Vec::new(),
        ConfigRequirements {
            allowed_login_methods: Some(Sourced::new(
                vec![ForcedLoginMethod::Api],
                RequirementSource::Unknown,
            )),
            allowed_chatgpt_workspaces: Some(Sourced::new(
                vec!["managed-workspace".into()],
                RequirementSource::Unknown,
            )),
            ..Default::default()
        },
        ConfigRequirementsToml::default(),
    )?;
    variants.push(config);
    for config in variants {
        assert_eq!(
            store.auth_manager(&config).await.unwrap_err().kind(),
            io::ErrorKind::PermissionDenied
        );
    }
    private_file(
        &fixture.source.join("config.toml"),
        "forced_chatgpt_workspace_id = 'fixture-account'\n",
    )?;
    let source_restricted = fixture.open().await?;
    assert!(source_restricted.auth_manager(&original).await.is_err());
    assert!(
        store.auth_manager(&original).await.is_err(),
        "changed source policy must not be silently adopted"
    );
    Ok(())
}

#[tokio::test]
async fn borrowed_provider_auth_rejects_aliases_links_and_exposed_files() -> io::Result<()> {
    let fixture = Fixture::new()?;
    assert!(
        BorrowedProviderAuthStore::open_for_operator(
            &fixture.source,
            &fixture.source,
            &fixture.workspace
        )
        .await
        .is_err()
    );
    let alias = fixture._root.path().join("alias");
    std::os::unix::fs::symlink(&fixture.source, &alias)?;
    assert!(
        BorrowedProviderAuthStore::open_for_operator(&alias, &fixture.runtime, &fixture.workspace)
            .await
            .is_err()
    );
    let auth = fixture.source.join("auth.json");
    std::fs::set_permissions(&auth, std::fs::Permissions::from_mode(/*mode*/ 0o644))?;
    assert!(fixture.open().await.is_err());
    std::fs::set_permissions(&auth, std::fs::Permissions::from_mode(/*mode*/ 0o600))?;
    std::fs::hard_link(&auth, fixture._root.path().join("linked-auth"))?;
    assert!(fixture.open().await.is_err());
    Ok(())
}

#[tokio::test]
async fn borrowed_provider_auth_rejects_replaced_directory_and_later_account_change()
-> io::Result<()> {
    let fixture = Fixture::new()?;
    let store = fixture.open().await?;
    private_file(
        &fixture.source.join("auth.json"),
        &json!({"OPENAI_API_KEY": "different-synthetic-key"}).to_string(),
    )?;
    assert!(store.auth_manager(&fixture.config().await?).await.is_err());
    std::fs::rename(&fixture.source, fixture._root.path().join("old-provider"))?;
    std::fs::create_dir(&fixture.source)?;
    std::fs::set_permissions(
        &fixture.source,
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )?;
    assert!(store.require_runtime_home(&fixture.runtime).is_err());
    Ok(())
}

#[tokio::test]
async fn borrowed_provider_auth_chatgpt_reload_keeps_account_binding_and_source_storage()
-> io::Result<()> {
    let fixture = Fixture::new()?;
    fixture.chatgpt("original-account", "synthetic-access-one")?;
    let store = fixture.open().await?;
    let manager = store.auth_manager(&fixture.config().await?).await?;
    fixture.chatgpt("original-account", "synthetic-access-two")?;
    manager.reload().await;
    assert_eq!(
        manager
            .auth_cached()
            .and_then(|auth| auth.get_account_id())
            .as_deref(),
        Some("original-account")
    );
    fixture.chatgpt("other-account", "synthetic-access-three")?;
    let changed = std::fs::read(fixture.source.join("auth.json"))?;
    manager.reload().await;
    assert!(manager.auth_cached().is_none());
    assert_eq!(std::fs::read(fixture.source.join("auth.json"))?, changed);
    private_file(
        &fixture.source.join("auth.json"),
        &json!({"OPENAI_API_KEY":"synthetic-api-replacement"}).to_string(),
    )?;
    manager.reload().await;
    assert!(
        manager.auth_cached().is_none(),
        "existing manager must refuse API-key replacement too"
    );
    assert!(
        fixture.open().await.is_err(),
        "operator opening does not support API-key borrowing"
    );
    assert!(!fixture.runtime.join("auth.json").exists());
    Ok(())
}

#[tokio::test]
async fn borrowed_provider_auth_blocks_mutation_and_token_export_but_allows_refresh_metadata()
-> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let store = fixture.open().await?;
    for (method, params) in [
        (
            "account/login/start",
            json!({"type":"apiKey", "apiKey":"synthetic-new-key"}),
        ),
        ("account/login/start", json!({"type":"chatgpt"})),
        (
            "account/login/start",
            json!({"type":"chatgptAuthTokens", "accessToken":"synthetic", "chatgptAccountId":"fixture"}),
        ),
        ("account/logout", json!(null)),
        ("account/login/cancel", json!({"loginId":"fixture-login"})),
        (
            "account/bedrock/setup",
            json!({"type":"environment", "region":"us-east-1"}),
        ),
        (
            "getAuthStatus",
            json!({"includeToken":true, "refreshToken":false}),
        ),
        (
            "config/value/write",
            json!({"keyPath":"model_provider", "value":"other", "mergeStrategy":"replace"}),
        ),
        ("thread/start", json!({"modelProvider":"other"})),
        (
            "thread/start",
            json!({"config":{"forced_login_method":"api"}}),
        ),
        (
            "thread/start",
            json!({"environments":[{"environmentId":"other", "cwd":"/other"}]}),
        ),
        (
            "thread/start",
            json!({"runtimeWorkspaceRoots":[fixture.workspace]}),
        ),
        (
            "turn/start",
            json!({"threadId":"fresh-thread", "input":[], "environments":[{"environmentId":"other", "cwd":"/other"}]}),
        ),
        (
            "turn/start",
            json!({"threadId":"fresh-thread", "input":[], "runtimeWorkspaceRoots":[fixture.workspace]}),
        ),
        ("thread/resume", json!({"threadId":"old-thread"})),
        ("thread/fork", json!({"threadId":"old-thread"})),
    ] {
        let request = ClientRequest::try_from(JSONRPCRequest {
            trace: None,
            id: RequestId::Integer(1),
            method: method.into(),
            params: Some(params),
        })?;
        assert!(
            store.authorize_request(&request).is_err(),
            "{method} must be rejected"
        );
    }
    for (method, params) in [
        ("account/read", json!({"refreshToken":true})),
        (
            "getAuthStatus",
            json!({"includeToken":false, "refreshToken":true}),
        ),
        (
            "thread/start",
            json!({"cwd":fixture.workspace, "model":"fixture-model"}),
        ),
        ("turn/start", json!({"threadId":"fresh-thread", "input":[]})),
        (
            "thread/start",
            json!({"cwd":fixture.workspace, "environments":[]}),
        ),
        (
            "turn/start",
            json!({"threadId":"fresh-thread", "input":[], "environments":[]}),
        ),
    ] {
        let request = ClientRequest::try_from(JSONRPCRequest {
            trace: None,
            id: RequestId::Integer(2),
            method: method.into(),
            params: Some(params),
        })?;
        store.authorize_request(&request)?;
    }
    Ok(())
}
