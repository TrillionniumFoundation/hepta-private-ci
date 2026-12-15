//! Explicit same-host borrowing of an existing provider credential store.
//!
//! This capability keeps the runtime home separate from the credential store
//! and does not grant learning authority. Initialization pins the source/runtime
//! authentication policies and selected account. The request guard rejects its
//! enumerated account/config operations and checks the explicit provider,
//! workspace and environment overrides on ThreadStart/TurnStart. Other RPCs
//! retain their existing authorization and execution rules; borrowing credentials
//! does not require every operation to use a fresh thread or establish a general
//! filesystem/process boundary. The account owner retains login and logout,
//! and the ordinary AuthManager retains normal account-bound refresh behavior.

use codex_app_server_protocol::ClientRequest;
use codex_core::config::Config;
use codex_core::config::ConfigBuilder;
use codex_login::AuthCredentialsStoreMode;
use codex_login::AuthManager;
use codex_login::CodexAuth;
use codex_protocol::config_types::ForcedLoginMethod;
use std::io;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

#[derive(Clone)]
pub struct BorrowedProviderAuthStore(Arc<Store>);

struct Store {
    source: Config,
    runtime_home: PathBuf,
    workspace: PathBuf,
    source_identity: DirectoryIdentity,
    runtime_identity: DirectoryIdentity,
    account_id: String,
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct DirectoryIdentity(u64, u64, u32);

fn chatgpt_account(auth: &CodexAuth) -> io::Result<String> {
    match auth {
        CodexAuth::Chatgpt(_) => auth
            .get_account_id()
            .ok_or_else(|| denied("borrowed ChatGPT authentication has no account binding")),
        _ => Err(denied(
            "borrowed provider auth requires ordinary ChatGPT authentication",
        )),
    }
}

impl std::fmt::Debug for BorrowedProviderAuthStore {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("BorrowedProviderAuthStore")
            .finish_non_exhaustive()
    }
}

impl PartialEq for BorrowedProviderAuthStore {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }
}

impl Eq for BorrowedProviderAuthStore {}

impl BorrowedProviderAuthStore {
    /// Open an existing credential store by explicit operator action. Paths must
    /// be canonical, distinct, same-user Unix directories. No environment,
    /// config field, protocol DTO, or deserialization can manufacture this value.
    /// The source config is loaded strictly, including local managed policy.
    pub async fn open_for_operator(
        source_home: &Path,
        runtime_home: &Path,
        workspace: &Path,
    ) -> io::Result<Self> {
        if codex_login::is_workload_identity_selected()
            || codex_login::read_codex_access_token_from_env().is_some()
        {
            return Err(denied(
                "borrowed provider auth cannot replace process-selected authentication",
            ));
        }
        if source_home.starts_with(runtime_home) || runtime_home.starts_with(source_home) {
            return Err(denied("provider auth and runtime homes must be disjoint"));
        }
        require_canonical(workspace)?;
        let source_identity = validate_home(source_home, HomeKind::Provider)?;
        let runtime_identity = validate_home(runtime_home, HomeKind::Runtime)?;
        if source_identity.2 != runtime_identity.2 {
            return Err(denied(
                "provider auth and runtime homes have different owners",
            ));
        }
        require_current_owner(runtime_home, runtime_identity.2)?;
        validate_source_files(source_home, source_identity.2)?;
        let source = load_source(source_home, workspace).await?;
        if source.cli_auth_credentials_store_mode != AuthCredentialsStoreMode::File {
            return Err(denied(
                "borrowed provider auth requires an existing file credential store",
            ));
        }
        let source_auth = source.auth_config();
        source_auth.validate()?;
        let account_id = chatgpt_account(
            &source_auth
                .load_auth(/*enable_codex_api_key_env*/ false)
                .await
                .map_err(|_| denied("failed to load borrowed provider authentication"))?
                .ok_or_else(|| denied("borrowed provider store has no permitted authentication"))?,
        )?;
        let store = Self(Arc::new(Store {
            source,
            runtime_home: runtime_home.to_path_buf(),
            workspace: workspace.to_path_buf(),
            source_identity,
            runtime_identity,
            account_id,
        }));
        store.validate_paths()?;
        Ok(store)
    }

    pub fn require_runtime_home(&self, runtime_home: &Path) -> io::Result<()> {
        if runtime_home != self.0.runtime_home {
            return Err(denied(
                "borrowed provider auth belongs to a different runtime home",
            ));
        }
        self.validate_paths()
    }

    fn validate_paths(&self) -> io::Result<()> {
        if validate_home(&self.0.source.codex_home, HomeKind::Provider)? != self.0.source_identity
            || validate_home(&self.0.runtime_home, HomeKind::Runtime)? != self.0.runtime_identity
        {
            return Err(denied("borrowed provider auth directory identity changed"));
        }
        validate_source_files(&self.0.source.codex_home, self.0.source_identity.2)
    }

    pub(crate) async fn auth_manager(&self, runtime: &Config) -> io::Result<Arc<AuthManager>> {
        self.require_runtime_home(&runtime.codex_home)?;
        if codex_login::is_workload_identity_selected()
            || codex_login::read_codex_access_token_from_env().is_some()
        {
            return Err(denied(
                "borrowed provider auth cannot replace configured workload identity",
            ));
        }
        let source = load_source(&self.0.source.codex_home, &self.0.workspace).await?;
        let source_auth = source.auth_config();
        let mut runtime_auth = runtime.auth_config();
        runtime_auth.codex_home = source_auth.codex_home.clone();
        // Exact equality is intentionally conservative: neither side's login,
        // managed workspace, storage, endpoint, or auth routing policy wins by
        // overriding the other. Incompatible operator configurations fail closed.
        if source_auth != self.0.source.auth_config()
            || source_auth != runtime_auth
            || source.model_provider_id != runtime.model_provider_id
            || source.model_provider_id != self.0.source.model_provider_id
            || source.model_provider != runtime.model_provider
            || source.model_provider != self.0.source.model_provider
            || runtime.cwd.as_path() != self.0.workspace
        {
            return Err(denied(
                "provider source and runtime authentication policies are incompatible",
            ));
        }
        source_auth.validate()?;
        let auth = source_auth
            .load_auth(/*enable_codex_api_key_env*/ false)
            .await
            .map_err(|_| denied("failed to load borrowed provider authentication"))?
            .ok_or_else(|| denied("borrowed provider store has no permitted authentication"))?;
        if chatgpt_account(&auth)? != self.0.account_id {
            return Err(denied(
                "borrowed provider account changed after operator binding",
            ));
        }
        let mut pinned_auth = source_auth.clone();
        // Keep normal refresh in the source store, but reject a different
        // account or an API-key replacement on the manager's later reloads.
        pinned_auth.forced_login_method = Some(ForcedLoginMethod::Chatgpt);
        pinned_auth.forced_chatgpt_workspace_id = Some(vec![self.0.account_id.clone()]);
        let manager = AuthManager::shared_from_auth_config(
            pinned_auth,
            /*enable_codex_api_key_env*/ false,
        )
        .await
        .map_err(|_| denied("failed to initialize borrowed provider authentication"))?;
        if !manager.auth_cached().is_some_and(|loaded| {
            chatgpt_account(&loaded).is_ok_and(|account| account == self.0.account_id)
                && source_auth.allows_auth(&loaded)
                && runtime_auth.allows_auth(&loaded)
                && loaded.get_account_id() == auth.get_account_id()
        }) {
            return Err(denied(
                "borrowed provider authentication changed during initialization",
            ));
        }
        self.validate_paths()?;
        Ok(manager)
    }

    pub(crate) fn authorize_request(&self, request: &ClientRequest) -> io::Result<()> {
        self.validate_paths()?;
        // An explicit empty selection disables additional environments. The
        // native driver uses Some([]); it must retain the fixed fallback cwd.
        let denied_request = match request {
            ClientRequest::LoginAccount { .. }
            | ClientRequest::LogoutAccount { .. }
            | ClientRequest::CancelLoginAccount { .. }
            | ClientRequest::BedrockSetup { .. }
            | ClientRequest::BedrockDiscover { .. }
            | ClientRequest::ConfigValueWrite { .. }
            | ClientRequest::ConfigBatchWrite { .. }
            | ClientRequest::ExperimentalFeatureEnablementSet { .. }
            | ClientRequest::ExternalAgentConfigImport { .. }
            | ClientRequest::ThreadResume { .. }
            | ClientRequest::ThreadFork { .. }
            | ClientRequest::ThreadSettingsUpdate { .. }
            | ClientRequest::RemoteControlEnable { .. }
            | ClientRequest::RemoteControlPairingStart { .. } => true,
            ClientRequest::GetAuthStatus { params, .. } => params.include_token.unwrap_or(false),
            ClientRequest::ThreadStart { params, .. } => {
                params.config.is_some()
                    || params
                        .environments
                        .as_ref()
                        .is_some_and(|environments| !environments.is_empty())
                    || params.runtime_workspace_roots.is_some()
                    || params
                        .model_provider
                        .as_deref()
                        .is_some_and(|provider| provider != self.0.source.model_provider_id)
                    || params
                        .cwd
                        .as_deref()
                        .is_some_and(|cwd| Path::new(cwd) != self.0.workspace)
            }
            ClientRequest::TurnStart { params, .. } => {
                params
                    .environments
                    .as_ref()
                    .is_some_and(|environments| !environments.is_empty())
                    || params.runtime_workspace_roots.is_some()
                    || params
                        .cwd
                        .as_deref()
                        .is_some_and(|cwd| cwd != self.0.workspace)
            }
            _ => false,
        };
        if denied_request {
            return Err(denied(
                "borrowed provider authentication is owned by the host; this RPC is unavailable",
            ));
        }
        Ok(())
    }
}

pub(crate) async fn runtime_auth_manager(
    config: &Config,
    borrowed: Option<&BorrowedProviderAuthStore>,
) -> io::Result<Arc<AuthManager>> {
    match borrowed {
        Some(store) => store.auth_manager(config).await,
        None => AuthManager::shared_from_config(config, /*enable_codex_api_key_env*/ false)
            .await
            .map_err(io::Error::other),
    }
}

async fn load_source(home: &Path, workspace: &Path) -> io::Result<Config> {
    ConfigBuilder::default()
        .codex_home(home.to_path_buf())
        .fallback_cwd(Some(workspace.to_path_buf()))
        .strict_config(true)
        .build()
        .await
        .map_err(|_| denied("failed to load provider source configuration strictly"))
}

fn denied(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::PermissionDenied, message)
}

fn require_canonical(path: &Path) -> io::Result<()> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(denied(
            "provider auth paths must be canonical absolute paths",
        ));
    }
    Ok(())
}

#[derive(Clone, Copy)]
enum HomeKind {
    Provider,
    Runtime,
}

#[cfg(unix)]
fn validate_home(path: &Path, kind: HomeKind) -> io::Result<DirectoryIdentity> {
    use std::os::unix::fs::MetadataExt;
    require_canonical(path)?;
    let metadata = std::fs::symlink_metadata(path)?;
    let forbidden = match kind {
        HomeKind::Provider => 0o022,
        HomeKind::Runtime => 0o077,
    };
    if !metadata.is_dir() || metadata.mode() & forbidden != 0 {
        return Err(denied(
            "provider auth directory ownership or permissions are unsafe",
        ));
    }
    Ok(DirectoryIdentity(
        metadata.dev(),
        metadata.ino(),
        metadata.uid(),
    ))
}

#[cfg(unix)]
fn require_current_owner(runtime_home: &Path, owner: u32) -> io::Result<()> {
    use std::os::unix::fs::MetadataExt;
    // An unnamed temporary file determines the actual filesystem owner without
    // trusting an environment UID or introducing a platform credential broker.
    if tempfile::tempfile_in(runtime_home)?.metadata()?.uid() != owner {
        return Err(denied(
            "borrowed provider auth must belong to the current user",
        ));
    }
    Ok(())
}

#[cfg(unix)]
fn validate_source_files(home: &Path, owner: u32) -> io::Result<()> {
    use std::os::unix::fs::MetadataExt;
    for (name, forbidden) in [("auth.json", 0o077), ("config.toml", 0o022)] {
        let metadata = match std::fs::symlink_metadata(home.join(name)) {
            Err(error) if name == "config.toml" && error.kind() == io::ErrorKind::NotFound => {
                continue;
            }
            result => result?,
        };
        if !metadata.is_file()
            || metadata.nlink() != 1
            || metadata.uid() != owner
            || metadata.mode() & forbidden != 0
        {
            return Err(denied(
                "borrowed provider files must be private same-user regular files",
            ));
        }
    }
    Ok(())
}

#[cfg(not(unix))]
fn validate_home(_path: &Path, _kind: HomeKind) -> io::Result<DirectoryIdentity> {
    Err(denied(
        "borrowed provider authentication requires Unix ownership validation",
    ))
}

#[cfg(not(unix))]
fn require_current_owner(_path: &Path, _owner: u32) -> io::Result<()> {
    Err(denied(
        "borrowed provider authentication requires Unix ownership validation",
    ))
}

#[cfg(not(unix))]
fn validate_source_files(_path: &Path, _owner: u32) -> io::Result<()> {
    Err(denied(
        "borrowed provider authentication requires Unix ownership validation",
    ))
}

#[cfg(all(test, unix))]
#[path = "provider_auth_store_tests.rs"]
mod tests;
