//! Startup composition checks through real Fleet/AgentdConfig construction.
use std::collections::BTreeMap;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_arg0::Arg0DispatchPaths;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;

use super::AgentdConfig;
use super::AgentdIdentity;
use crate::AgentdError;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV1;
use crate::IntelligenceAuthorityVerifierV1;

const AGENT: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
const NEXT_CONFIGURATION_ERROR: &str =
    "objective profile requires explicit AuthBus trust configuration";

fn fixture() -> (tempfile::TempDir, AgentdConfig) {
    let temp = tempfile::tempdir().expect("temporary root");
    let root = temp.path().canonicalize().expect("canonical root");
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let agent = AgentId::parse(AGENT).expect("agent identity");
    let binding = WorkspaceBinding::new(workspace.clone(), &fleet_root).expect("workspace binding");
    let manifest = AgentManifest::new(agent.clone(), binding, ResourceBudget::local_default())
        .expect("agent manifest");
    let record = registry.register(manifest).expect("registered agent");
    registry
        .compare_and_transition(&agent, 0, AgentLifecycle::Starting)
        .expect("starting generation");
    let config = AgentdConfig::load(
        fleet_path,
        agent,
        1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )
    .expect("original registered config");
    (temp, config)
}

fn runner(config: &AgentdConfig) -> Arc<AgentdIntelligenceProductRunnerV1> {
    // No authority file is created or read by a startup composition check.
    let key = SigningKey::from_bytes(&[7; 32]);
    Arc::new(
        AgentdIntelligenceProductRunnerV1::new(
            config.identity().home_root.join("unopened-authority.json"),
            IntelligenceAuthorityVerifierV1 {
                signer_id: "qualification.startup".to_string(),
                verifying_key: key.verifying_key().to_bytes(),
            },
        )
        .expect("syntactically valid runner"),
    )
}

struct UnusedProvider(Arc<AtomicUsize>);

impl AgentdIntelligenceInvocationProviderV1 for UnusedProvider {
    fn build(
        &self,
        _: &AgentdIdentity,
        _: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Err(AgentdError::Invalid(
            "startup must not invoke provider".to_string(),
        ))
    }
}

fn bytes_and_paths(
    root: &Path,
    held_writer: Option<(&Path, &[u8])>,
) -> BTreeMap<PathBuf, Option<Vec<u8>>> {
    fn walk(
        root: &Path,
        path: &Path,
        held_writer: Option<(&Path, &[u8])>,
        result: &mut BTreeMap<PathBuf, Option<Vec<u8>>>,
    ) {
        for entry in std::fs::read_dir(path).expect("directory read") {
            let entry = entry.expect("directory entry");
            let child = entry.path();
            let kind = entry.file_type().expect("entry type");
            let relative = child
                .strip_prefix(root)
                .expect("relative path")
                .to_path_buf();
            if kind.is_dir() {
                result.insert(relative, None);
                walk(root, &child, held_writer, result);
            } else {
                assert!(kind.is_file(), "no socket, symlink or other runtime object");
                // The original owner supplied only its currently locked file.
                // Every other file is still read from the directory traversal.
                let bytes = match held_writer {
                    Some((path, bytes)) if child == path => bytes.to_vec(),
                    _ => std::fs::read(child).expect("retained file"),
                };
                result.insert(relative, Some(bytes));
            }
        }
    }
    let mut result = BTreeMap::new();
    walk(root, root, held_writer, &mut result);
    if let Some((path, expected)) = held_writer {
        let relative = path.strip_prefix(root).expect("original writer under root");
        let bytes = result
            .get(relative)
            .and_then(Option::as_deref)
            .expect("original writer path was visited");
        assert_eq!(bytes, expected);
    }
    result
}

async fn stopped_before_runtime(
    temp: &tempfile::TempDir,
    mut config: AgentdConfig,
    expected: &str,
) {
    let identity = config.identity().clone();
    let root = temp.path().canonicalize().expect("canonical root");
    let file = &mut config._writer_lock;
    let position = file.stream_position().expect("original writer position");
    file.rewind().expect("rewind original writer");
    let mut writer_bytes = Vec::new();
    let read = file.read_to_end(&mut writer_bytes);
    let restore = file.seek(SeekFrom::Start(position));
    read.expect("original writer bytes");
    restore.expect("restore original writer position");
    let before = bytes_and_paths(&root, Some((identity.layout.writer_lock(), &writer_bytes)));
    let error = tokio::time::timeout(
        Duration::from_secs(2),
        crate::run(config, Arg0DispatchPaths::default()),
    )
    .await
    .expect("startup returns without serving or background work")
    .expect_err("incomplete configuration");
    assert!(
        matches!(error, AgentdError::Invalid(ref message) if message == expected),
        "unexpected startup error: {error}"
    );
    assert_eq!(
        before,
        bytes_and_paths(&root, /*held_writer*/ None),
        "no new runtime owner files or sockets"
    );
    assert!(!identity.control_socket.exists());
    assert!(!identity.app_server_socket.exists());
    let reopened = AgentdConfig::load(
        identity.fleet_root,
        identity.agent_id,
        identity.spawn_generation,
        identity.home_root.clone(),
        identity.run_root,
        identity.home_root,
        identity.workspace,
    )
    .expect("failed run released its original writer lock");
    drop(reopened);
}

#[tokio::test]
async fn canonical_runner_without_provider_rejects_before_runtime_owners() {
    let (temp, config) = fixture();
    let selected = runner(&config);
    let config = config
        .with_intelligence_product_runner(selected)
        .expect("install runner");
    stopped_before_runtime(
        &temp,
        config,
        "agentd.intelligence.startup.invocation_provider_required",
    )
    .await;
}

#[tokio::test]
async fn canonical_provider_without_runner_rejects_without_calling_provider() {
    let (temp, config) = fixture();
    let calls = Arc::new(AtomicUsize::new(0));
    let config = config
        .with_intelligence_invocation_provider(Arc::new(UnusedProvider(Arc::clone(&calls))))
        .expect("install provider");
    stopped_before_runtime(
        &temp,
        config,
        "agentd.intelligence.startup.product_runner_required",
    )
    .await;
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn complete_canonical_pair_reaches_the_next_existing_configuration_gate() {
    let (temp, config) = fixture();
    let selected = runner(&config);
    let calls = Arc::new(AtomicUsize::new(0));
    let profile = config
        .identity()
        .home_root
        .join("unopened-objective-profile.json");
    let config = config
        .with_intelligence_product_runner(selected)
        .expect("install runner")
        .with_intelligence_invocation_provider(Arc::new(UnusedProvider(Arc::clone(&calls))))
        .expect("install provider")
        .with_objective_profile_file(profile);
    stopped_before_runtime(&temp, config, NEXT_CONFIGURATION_ERROR).await;
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn daemon_without_canonical_components_reaches_the_existing_configuration_gate() {
    let (temp, config) = fixture();
    let profile = config
        .identity()
        .home_root
        .join("unopened-objective-profile.json");
    stopped_before_runtime(
        &temp,
        config.with_objective_profile_file(profile),
        NEXT_CONFIGURATION_ERROR,
    )
    .await;
}

#[tokio::test]
async fn independently_configured_policy_host_does_not_require_canonical_components() {
    let (temp, config) = fixture();
    let key = SigningKey::from_bytes(&[9; 32]);
    let digest = |value: &str| Digest32::of_bytes(value.as_bytes());
    let id = |value: &str| StableId::new(value).expect("stable id");
    let scope = digest("startup-host-scope");
    let verifier = Arc::new(
        LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: scope,
            objective_digest: digest("startup-host-objective"),
            authority_epoch: 1,
            signers: vec![TrustedLearningSignerV1 {
                principal: AuthenticatedPrincipalV1 {
                    principal_id: id("startup-generator"),
                    credential_chain_digest: digest("startup-credentials"),
                    signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                    scope_digest: scope,
                    authority_epoch: 1,
                    authenticated_at: 1,
                    expires_at: 100,
                },
                controller_id: id("startup-controller"),
                verifying_key: key.verifying_key().to_bytes(),
                roles: vec![LearningEvidenceRoleV1::Generator],
                revoked_at: None,
            }],
        })
        .expect("host trust"),
    );
    let host = Arc::new(
        AgentdIntuitionPolicyHostV1::new(
            config.identity().agent_id.clone(),
            config.identity().spawn_generation,
            verifier,
            AgentdIntuitionPolicyPinsV1 {
                model_artifact_digest: digest("startup-model"),
                scorer_contract_digest: digest("startup-scorer"),
                rng_owner_digest: None,
            },
        )
        .expect("independent host"),
    );
    let profile = config
        .identity()
        .home_root
        .join("unopened-objective-profile.json");
    let config = config
        .with_intuition_policy_host(host)
        .expect("install independent host")
        .with_objective_profile_file(profile);
    stopped_before_runtime(&temp, config, NEXT_CONFIGURATION_ERROR).await;
}

#[tokio::test]
async fn committed_pair_does_not_open_a_run_on_startup() {
    let (temp, config) = fixture();
    let selected = runner(&config);
    let profile = config.identity().home_root.join("unopened-profile.json");
    let config = config
        .with_committed_intelligence_v1(selected, |_, _| panic!("no authenticated run"))
        .expect("install pair")
        .with_objective_profile_file(profile);
    stopped_before_runtime(&temp, config, NEXT_CONFIGURATION_ERROR).await;
}

#[test]
fn committed_pair_cannot_replace_or_mix_with_an_existing_source() {
    let (_temp, config) = fixture();
    let selected = runner(&config);
    let calls = Arc::new(AtomicUsize::new(0));
    let provider = Arc::new(UnusedProvider(Arc::clone(&calls)));
    let configured = config
        .with_intelligence_invocation_provider(provider.clone())
        .expect("first provider");
    assert!(matches!(
        configured.with_committed_intelligence_v1(selected, |_, _| panic!("no run")),
        Err(AgentdError::Invalid(message))
            if message == "intelligence invocation provider already configured"
    ));
    let (_other, config) = fixture();
    let selected = runner(&config);
    let paired = config
        .with_committed_intelligence_v1(selected, |_, _| panic!("no run"))
        .expect("installed pair");
    assert!(matches!(
        paired.with_intelligence_invocation_provider(provider),
        Err(AgentdError::Invalid(message))
            if message == "intelligence invocation provider already configured"
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[test]
fn configured_factory_error_never_uses_a_supplied_policy() {
    let (_temp, config) = fixture();
    let selected = runner(&config);
    let identity = config.identity().clone();
    let record = crate::objective_runtime::test_run_start_record(
        "run.unavailable",
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    let expected = record.clone();
    let expected_identity = identity.clone();
    let config = config
        .with_committed_intelligence_v1(selected, move |owner, run| {
            assert_eq!(owner, &expected_identity);
            assert_eq!(run, &expected);
            Err(AgentdError::Invalid("owner not ready".to_string()))
        })
        .expect("installed pair");
    let source = config.intelligence_invocation_provider().expect("source");
    assert!(matches!(
        source.build(&identity, &record),
        Err(AgentdError::Invalid(message)) if message == "owner not ready"
    ));
}

#[test]
fn published_committed_owner_cannot_run_without_material_or_mix_sources() {
    let (_temp, config) = fixture();
    let selected = runner(&config);
    let identity = config.identity().clone();
    let record = crate::objective_runtime::test_run_start_record(
        "run.unpublished",
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    let paired = config
        .with_published_committed_intelligence_v1(selected, |_, _, _| {
            panic!("no authenticated publication")
        })
        .expect("install publication owner once");
    let source = paired.intelligence_invocation_provider().expect("source");
    assert!(matches!(
        source.build(&identity, &record),
        Err(AgentdError::Invalid(message))
            if message == "agentd.intelligence.published_material_required"
    ));
    let provider = Arc::new(UnusedProvider(Arc::new(AtomicUsize::new(0))));
    assert!(matches!(
        paired.with_intelligence_invocation_provider(provider),
        Err(AgentdError::Invalid(message))
            if message == "intelligence invocation provider already configured"
    ));
}
