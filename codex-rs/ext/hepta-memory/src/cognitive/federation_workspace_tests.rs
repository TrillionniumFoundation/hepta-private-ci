use std::path::Path;
use std::path::PathBuf;

use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;
use codex_extension_api::TurnInputContext;
use codex_extension_api::TurnInputContributor;
use codex_extension_api::TurnInputEnvironment;
use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationGrantRequest;
use codex_hepta_memory::FederationGrantScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use codex_protocol::user_input::UserInput;
use codex_utils_path_uri::PathUri;

use super::FederatedCognitiveExtension;
use super::now_unix_seconds;
use super::workspace_identity::from_transport;
use crate::extension::HeptaMemoryThreadState;
use crate::framing::workspace_digest;

const THREAD_ID: &str = "00000000-0000-4000-8000-000000000721";
const OWNER_ID: &str = "00000000-0000-4000-8000-000000000722";
const CONSUMER_ID: &str = "00000000-0000-4000-8000-000000000723";

type TestResult<T> = Result<T, String>;

/// Converts fallible test setup and operations into contextual test errors.
/// Implementations preserve successful values and report the supplied context on
/// failure, retaining the underlying debug error for `Result` when available.
trait TestContext<T> {
    fn checked(self, context: &str) -> TestResult<T>;
}

impl<T, E: std::fmt::Debug> TestContext<T> for Result<T, E> {
    fn checked(self, context: &str) -> TestResult<T> {
        self.map_err(|error| format!("{context}: {error:?}"))
    }
}

impl<T> TestContext<T> for Option<T> {
    fn checked(self, context: &str) -> TestResult<T> {
        self.ok_or_else(|| context.to_string())
    }
}

struct Fixture {
    temp: tempfile::TempDir,
    workspace: PathBuf,
    owner: CognitiveStore,
    owner_access: CognitiveAccess,
    consumer_id: AgentId,
    runtime: CognitiveRuntime,
}

impl Fixture {
    async fn new() -> TestResult<Self> {
        let temp = tempfile::tempdir().checked("tempdir")?;
        let root = temp.path().canonicalize().checked("canonical root")?;
        let fleet_root = root.join("fleet");
        std::fs::create_dir_all(&fleet_root).checked("fleet root")?;
        let fleet = HeptaFleetRoot::parse(fleet_root).checked("fleet")?.layout();
        let owner_id = AgentId::parse(OWNER_ID).checked("owner id")?;
        let consumer_id = AgentId::parse(CONSUMER_ID).checked("consumer id")?;
        let owner_layout = fleet.agent(&owner_id);
        let owner = CognitiveStore::open(&owner_layout)
            .await
            .checked("owner store")?;
        let consumer = CognitiveStore::open(&fleet.agent(&consumer_id))
            .await
            .checked("consumer store")?;
        let owner_access = CognitiveAccess::agent_private(owner_id);
        let now = now_unix_seconds().checked("time")?;
        let citation = owner
            .append_source(
                &owner_access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "federation-workspace-identity-source".to_string(),
                    content: b"workspace identity copper observatory".to_vec(),
                    observed_at_unix_seconds: now,
                },
            )
            .await
            .checked("source")?;
        owner
            .remember_memory(
                &owner_access,
                &MemoryDraft {
                    stable_key: "federation-workspace-identity-memory".to_string(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "workspace identity copper observatory verified memory"
                            .to_string(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: now - 1,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await
            .checked("memory")?;
        let workspace = root.join("consumer-workspace");
        std::fs::create_dir_all(&workspace).checked("workspace")?;
        let workspace = workspace.canonicalize().checked("canonical workspace")?;
        let runtime = CognitiveRuntime::from_open_result(Ok(consumer))
            .with_federation_sources(consumer_id.clone(), vec![owner_layout]);
        Ok(Self {
            temp,
            workspace,
            owner,
            owner_access,
            consumer_id,
            runtime,
        })
    }

    async fn grant(&self, workspace: &Path) -> TestResult<()> {
        let now = now_unix_seconds().checked("time")?;
        self.owner
            .grant_federated_recall(
                &self.owner_access,
                &FederationGrantRequest {
                    consumer_agent_id: self.consumer_id.clone(),
                    scope: FederationGrantScope::new(
                        CognitiveScope::AgentPrivate,
                        workspace_digest(workspace),
                    ),
                    effective_at_unix_seconds: now - 1,
                    expires_at_unix_seconds: now + 3_600,
                },
            )
            .await
            .checked("grant")?;
        Ok(())
    }

    async fn prepare(&self) -> TestResult<Prepared> {
        let extension = FederatedCognitiveExtension::from_runtime(self.runtime.clone());
        let session = ExtensionData::new("workspace-identity-session");
        let thread = ExtensionData::new(THREAD_ID);
        thread.insert(HeptaMemoryThreadState::for_cognitive_test(true));
        let turn = ExtensionData::new("workspace-identity-turn");
        let step = ExtensionData::new(turn.level_id());
        let fragments = TurnInputContributor::contribute(
            &extension,
            TurnInputContext {
                turn_id: turn.level_id().to_string(),
                user_input: vec![UserInput::Text {
                    text: "workspace identity copper observatory".to_string(),
                    text_elements: Vec::new(),
                }],
                environments: vec![TurnInputEnvironment {
                    environment_id: "primary".to_string(),
                    cwd: PathUri::from_host_native_path(&self.workspace)
                        .checked("workspace uri")?,
                    is_primary: true,
                }],
            },
            None,
            &session,
            &thread,
            &turn,
            &step,
        )
        .await;
        assert!(fragments.is_empty());
        Ok(Prepared {
            extension,
            session,
            thread,
            turn,
        })
    }
}

struct Prepared {
    extension: FederatedCognitiveExtension,
    session: ExtensionData,
    thread: ExtensionData,
    turn: ExtensionData,
}

impl Prepared {
    fn is_active(&self) -> bool {
        EphemeralModelInputContributor::is_active(&self.extension, &self.thread, &self.turn)
    }

    async fn proposal(&self, cwd: &Path) -> TestResult<Option<EphemeralModelInputProposal>> {
        let base = ModelProviderSha256Digest::parse("3".repeat(64)).checked("base digest")?;
        EphemeralModelInputContributor::contribute(
            &self.extension,
            EphemeralModelInputContext {
                schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
                session_store: &self.session,
                thread_store: &self.thread,
                turn_store: &self.turn,
                attempt_id: "model-provider-attempt:v1:workspace-identity",
                base_logical_request_sha256: &base,
                thread_id: THREAD_ID,
                turn_id: self.turn.level_id(),
                cwd,
                request_kind: ModelProviderRequestKind::Turn,
                provider_id: "workspace-identity-provider",
                model: "workspace-identity-model",
                transport: ModelProviderTransport::Http,
                generate: true,
                model_context_window: Some(128_000),
                max_content_bytes: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES,
                max_content_tokens: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
            },
        )
        .await
        .checked("contributor")
    }
}

fn junction(link: &Path, target: &Path) -> TestResult<()> {
    let link = PathUri::from_host_native_path(link)
        .checked("junction link uri")?
        .to_path_buf();
    let target = PathUri::from_host_native_path(target)
        .checked("junction target uri")?
        .to_path_buf();
    let output = std::process::Command::new("cmd.exe")
        .args(["/C", "mklink", "/J"])
        .arg(link)
        .arg(target)
        .output()
        .checked("create junction command")?;
    assert!(output.status.success(), "{output:?}");
    Ok(())
}

#[test]
fn canonical_workspace_restores_transport_without_equating_v1_digests() -> TestResult<()> {
    let temp = tempfile::tempdir().checked("tempdir")?;
    let canonical = temp.path().canonicalize().checked("canonical workspace")?;
    let logical = PathUri::from_host_native_path(&canonical)
        .checked("workspace uri")?
        .to_path_buf();
    assert_ne!(canonical, logical);
    assert_ne!(workspace_digest(&canonical), workspace_digest(&logical));
    assert_eq!(
        from_transport(&canonical).checked("canonical identity")?,
        canonical
    );
    assert_eq!(
        from_transport(&logical).checked("transport identity")?,
        canonical
    );
    Ok(())
}

#[test]
fn canonical_workspace_rejects_symlink_alias_and_preserves_missing_error() -> TestResult<()> {
    let temp = tempfile::tempdir().checked("tempdir")?;
    let root = temp.path().canonicalize().checked("canonical root")?;
    let target = root.join("target");
    std::fs::create_dir(&target).checked("target")?;
    let alias = root.join("alias");
    junction(&alias, &target)?;
    assert_eq!(
        from_transport(&alias)
            .err()
            .checked("alias rejected: unexpectedly succeeded")?
            .kind(),
        std::io::ErrorKind::InvalidInput
    );
    std::fs::remove_dir(&alias).checked("remove junction")?;
    let missing = root.join("missing");
    let native = missing
        .canonicalize()
        .err()
        .checked("missing path: unexpectedly succeeded")?;
    let actual = from_transport(&missing)
        .err()
        .checked("missing path rejected: unexpectedly succeeded")?;
    assert_eq!(actual.kind(), native.kind());
    assert_eq!(actual.raw_os_error(), native.raw_os_error());
    let file = root.join("file");
    std::fs::write(&file, b"file").checked("file")?;
    assert_eq!(
        from_transport(&file)
            .err()
            .checked("file rejected: unexpectedly succeeded")?
            .kind(),
        std::io::ErrorKind::InvalidInput
    );
    Ok(())
}

#[tokio::test]
async fn normalized_byte_grant_does_not_authorize_canonical_workspace() -> TestResult<()> {
    let fixture = Fixture::new().await?;
    let logical = PathUri::from_host_native_path(&fixture.workspace)
        .checked("workspace uri")?
        .to_path_buf();
    assert_ne!(
        workspace_digest(&logical),
        workspace_digest(&fixture.workspace)
    );
    fixture.grant(&logical).await?;
    let rejected = fixture.prepare().await?;
    assert!(!rejected.is_active());
    assert!(rejected.proposal(&fixture.workspace).await?.is_none());
    fixture.grant(&fixture.workspace).await?;
    let accepted = fixture.prepare().await?;
    assert!(accepted.is_active());
    assert!(accepted.proposal(&fixture.workspace).await?.is_some());
    Ok(())
}

#[tokio::test]
async fn physical_send_rejects_other_moved_and_retargeted_workspace() -> TestResult<()> {
    let fixture = Fixture::new().await?;
    fixture.grant(&fixture.workspace).await?;
    let prepared = fixture.prepare().await?;
    assert!(prepared.is_active());
    assert!(prepared.proposal(&fixture.workspace).await?.is_some());
    let other = fixture.temp.path().join("other-workspace");
    std::fs::create_dir(&other).checked("other workspace")?;
    let other = other.canonicalize().checked("canonical other workspace")?;
    assert!(prepared.proposal(&other).await?.is_none());
    let moved = fixture.temp.path().join("moved-workspace");
    std::fs::rename(&fixture.workspace, &moved).checked("move workspace")?;
    assert!(prepared.proposal(&fixture.workspace).await?.is_none());
    assert!(prepared.proposal(&moved).await?.is_none());
    junction(&fixture.workspace, &other)?;
    assert!(prepared.proposal(&fixture.workspace).await?.is_none());
    std::fs::remove_dir(&fixture.workspace).checked("remove junction")?;
    Ok(())
}
