//! Actual development control socket, registered AuthBus key and original
//! RunStart publication. No canonical policy qualification is supplied here.

use super::artifact_tests_support::fresh_key;
use super::test_realm::TestResult;
use super::test_realm::id;
use crate::*;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_objective::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use ed25519_dalek::Signer;
use std::fs::File;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

const ISSUER: &str = "issuer:observed-risk-development";

pub(super) struct Host {
    pub state: Arc<AgentdState>,
    pub objectives: Arc<AgentdObjectiveInputOwnerV1>,
    pub client: AgentdClient,
    cancellation: CancellationToken,
    server: tokio::task::JoinHandle<Result<(), AgentdError>>,
}

fn private_file(path: &Path, bytes: &[u8]) -> TestResult {
    crate::cell_semantic_process::write_new(path, bytes)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
    Ok(())
}

pub(super) fn initialize(
    root: &Path,
    agent: &AgentId,
    requests: &[SoftwareInferenceRequestV1],
) -> TestResult<Vec<AuthBusObjectiveIngress>> {
    std::fs::create_dir(root)?;
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
    let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    registry.register(AgentManifest::new(
        agent.clone(),
        WorkspaceBinding::new(&workspace, &fleet)?,
        ResourceBudget::local_default(),
    )?)?;
    registry.compare_and_transition(agent, 0, AgentLifecycle::Starting)?;
    registry.compare_and_transition(agent, 1, AgentLifecycle::Running)?;
    let layout = fleet.layout().agent(agent);
    std::fs::set_permissions(layout.home_root(), std::fs::Permissions::from_mode(0o700))?;
    let key = fresh_key()?;
    let public_hex = key
        .verifying_key()
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect::<String>();
    private_file(
        &layout.home_root().join("text-trust.json"),
        &serde_json::to_vec(&serde_json::json!({
        "schema_version":1,"agent_id":agent.as_str(),"issuer_id":ISSUER,"key_epoch":1,"public_key_hex":public_hex,
        "revoked":false,"thread_ids":[]}))?,
    )?;
    let mut profile: serde_json::Value = serde_json::from_slice(
        &crate::authbus_dispatch::tests::objective_input_tests::profile_json(),
    )?;
    profile["allowedTrustedSourceIdentities"] = serde_json::json!([ISSUER]);
    private_file(
        &layout.home_root().join("research-objective-profile.json"),
        &serde_json::to_vec(&profile)?,
    )?;
    let mut signed_requests = Vec::new();
    for (index, prediction) in requests.iter().enumerate() {
        let mut request = crate::authbus_dispatch::tests::objective_input_tests::unsigned_request(
            index as u64 + 1,
            &["read"],
        );
        request.issuer_id = ISSUER.into();
        request.expires_at_ms = crate::authbus_ingress::now_ms()? + 300_000;
        request.body.run_id = prediction.request_id.clone();
        let mut source: serde_json::Value =
            serde_json::from_str(&request.body.source_envelope_json)?;
        source["structuredIntent"]["provenance"]["sourceDigest"] =
            serde_json::json!(Digest32::of_bytes(&prediction.canonical_bytes()?).to_string());
        source["structuredIntent"]["constraints"][0]["boundQ32"] = serde_json::json!(600_000_000);
        source["structuredIntent"]["resources"] = serde_json::json!({"timeMicros":600_000_000_u64,"tokenCount":10000,"computeMicros":600_000_000_u64,
            "memoryBytes":4_000_000_000_u64,"networkBytes":0,"externalEffectCount":0});
        let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source)?)?;
        source["intentDigest"] =
            serde_json::json!(canonical_objective_intent_digest_v1(&parsed)?.to_string());
        request.body.source_envelope_json = serde_json::to_string(&source)?;
        let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
        scope.extend_from_slice(agent.as_str().as_bytes());
        let claims = SignedMessageClaims {
            issuer_id: id(ISSUER),
            key_epoch: Generation::new(1)?,
            message_id: id(&request.message_id),
            subject_id: id(agent.as_str()),
            scope_digest: Digest32::of_bytes(&scope),
            payload_digest: Digest32::of_bytes(&serde_json::to_vec(&request.body)?),
            sequence: request.sequence,
            expires_at_ms: request.expires_at_ms,
        };
        request.signature_hex = key
            .sign(&claims.signing_bytes())
            .to_bytes()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect();
        signed_requests.push(request);
    }
    private_file(
        &root.join("signed-research-requests.json"),
        &serde_json::to_vec(&signed_requests)?,
    )?;
    File::open(root)?.sync_all()?;
    Ok(signed_requests)
}

pub(super) fn identity(root: &Path, agent: &AgentId) -> TestResult<AgentdIdentity> {
    let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
    let layout = fleet.layout().agent(agent);
    Ok(AgentdIdentity {
        agent_id: agent.clone(),
        spawn_generation: 1,
        fleet_root: fleet.as_path().to_path_buf(),
        workspace: root.join("workspace"),
        home_root: layout.home_root().to_path_buf(),
        run_root: layout.run_root().to_path_buf(),
        resources: ResourceBudget::local_default(),
        control_socket: layout.agentd_control_socket().to_path_buf(),
        app_server_socket: layout.app_server_socket().to_path_buf(),
        layout,
    })
}

pub(super) fn task(
    identity: &AgentdIdentity,
    signed: &AuthBusObjectiveIngress,
    prediction: SoftwareInferenceRequestV1,
) -> TestResult<RegisteredSoftwareInvocationTaskV1> {
    if signed.body.run_id != prediction.request_id {
        return Err("registered prediction run changed".into());
    }
    let profile = decode_admission_profile_json_v1(&std::fs::read(
        identity.home_root.join("research-objective-profile.json"),
    )?)?;
    let source = decode_source_envelope_json_v1(signed.body.source_envelope_json.as_bytes())?;
    let context = ObjectiveAdmissionContextV1 {
        revision: Revision::new(signed.body.objective_revision)?,
        now_unix_micros: crate::authbus_ingress::now_ms()? * 1000,
        selected_profile_digest: profile.digest()?,
        source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
            source_identity: id(ISSUER),
            source_digest: source.structured_intent.provenance.source_digest,
        },
    };
    let compiled = admit_and_compile_objective_v1(&source, &profile, &context)?
        .compile_result
        .map_err(|_| "registered research objective conflicted")?;
    Ok(RegisteredSoftwareInvocationTaskV1 {
        run_id: id(&prediction.request_id),
        objective_digest: compiled.objective.semantic_digest,
        public_request: prediction,
    })
}

impl Host {
    pub async fn open(
        root: &Path,
        identity: AgentdIdentity,
        provider: Arc<RegisteredSoftwareInvocationProviderV1>,
    ) -> TestResult<Self> {
        let registry =
            FleetRegistry::open_existing(HeptaFleetRoot::parse(identity.fleet_root.clone())?)?;
        let state = Arc::new(AgentdState::new_with_intuition_profile(
            identity.clone(),
            registry,
            16,
            crate::intuition_policy_serving::ServingProfile::Development,
        )?);
        state.refresh_generation()?;
        let cognitive =
            codex_hepta_cognitive_store::DurableCognitiveStore::open(&identity.layout).await?;
        state.attach_cognitive_store(Arc::new(cognitive))?;
        // This test hosts pure perception on the ordinary control path. It
        // dispatches no App Server turn, and its composer always retains HOLD.
        state.mark_runtime_prerequisites_ready()?;
        state.mark_app_server_ready()?;
        let checkpoint = root.join("authbus-checkpoint.json");
        if !checkpoint.exists() {
            let evidence = codex_hepta_evidence::HeptaEvidenceStore::open(
                &codex_state::SqliteConfig::from_sqlite_home(
                    codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(
                        &identity.home_root,
                    )?,
                ),
            )
            .await?;
            let frontier = evidence.authbus_replay_frontier_digest().await?;
            private_file(
                &checkpoint,
                &serde_json::to_vec(
                    &serde_json::json!({"schema_version":1,"agent_id":identity.agent_id.as_str(),"generation":1,"digest":frontier.to_string()}),
                )?,
            )?;
        }
        let authbus = crate::authbus_ingress::TextIngress::open(
            &identity,
            identity.home_root.join("text-trust.json"),
            checkpoint,
        )
        .await?;
        state
            .authbus
            .set(Arc::new(authbus))
            .map_err(|_| "authbus already installed")?;
        let objective = crate::objective_runtime::ObjectiveRuntimeHost::open(
            &identity,
            &identity.home_root.join("research-objective-profile.json"),
        )?;
        state
            .objective_runtime
            .set(Arc::new(objective))
            .map_err(|_| "objective owner already installed")?;
        let objectives = Arc::new(AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 8,
                maximum_objective_bytes: 1024 * 1024,
            },
        )?);
        state
            .objective_input_owner
            .set(objectives.clone())
            .map_err(|_| "capture already installed")?;
        let public: serde_json::Value =
            serde_json::from_slice(&std::fs::read(identity.home_root.join("text-trust.json"))?)?;
        let key = crate::authbus_trust::hex_bytes(
            public["public_key_hex"]
                .as_str()
                .ok_or("public key missing")?,
        )?;
        let runner = AgentdIntelligenceProductRunnerV1::new(
            root.join("unused-canonical-authority.json"),
            IntelligenceAuthorityVerifierV1 {
                signer_id: ISSUER.into(),
                verifying_key: key,
            },
        )?;
        state
            .intelligence_product
            .set(Arc::new(runner))
            .map_err(|_| "runner already installed")?;
        state
            .intelligence_invocation
            .set(provider)
            .map_err(|_| "provider already installed")?;
        let cancellation = CancellationToken::new();
        let server = AgentdControlServer::bind(
            identity.control_socket.clone(),
            state.clone(),
            cancellation.clone(),
        )
        .await?
        .with_response_timeout(std::time::Duration::from_secs(120))?;
        let server = tokio::spawn(server.run());
        let client = AgentdClient::new(
            identity.control_socket,
            identity.agent_id,
            identity.spawn_generation,
        )?
        .with_response_timeout(std::time::Duration::from_secs(120))?;
        Ok(Self {
            state,
            objectives,
            client,
            cancellation,
            server,
        })
    }

    pub async fn stop(self) -> TestResult {
        self.cancellation.cancel();
        self.server.await??;
        drop(self.client);
        drop(self.objectives);
        drop(self.state);
        Ok(())
    }
}
