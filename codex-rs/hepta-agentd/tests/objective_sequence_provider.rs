//! Real public AgentdConfig/run/socket composition with a typed Q24 source.
//! Each child selects the existing development profile before daemon startup.
//! Qualification metrics are explicit fixtures; no Outcome or Cell commit is made.
// The existing qualified SequenceReader CPU runtime pins a Linux process image.
#![cfg(target_os = "linux")]

pub use codex_hepta_agentd::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_infer_worker_host::AgentdSequenceReadoutProviderV1;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::admit_and_compile_objective_v1;
use codex_hepta_objective::canonical_objective_intent_digest_v1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[path = "support/sequence_provider/evaluation.rs"]
mod evaluation;
#[path = "support/sequence_provider/ingress.rs"]
mod ingress;
#[path = "support/sequence_provider/inputs.rs"]
mod inputs;
#[path = "support/sequence_provider/owners.rs"]
mod owners;
#[path = "support/sequence_provider/prompt.rs"]
mod prompt;
#[path = "support/sequence_provider/source.rs"]
mod source_fixture;
use ingress::profile_json;
use ingress::sign_request;
use inputs::Mutation;
use inputs::ObservedInputs;
use inputs::rescope_utility;
use prompt::RegisteredPromptFixture;
use source_fixture::SourceFixture;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn now_ms() -> source_fixture::Result<u64> {
    Ok(SystemTime::now()
        .duration_since(UNIX_EPOCH)?
        .as_millis()
        .try_into()?)
}

struct CheckedProvider {
    inner: Arc<AgentdSequenceReadoutProviderV1>,
    returned_ok: AtomicUsize,
}

impl AgentdIntelligenceInvocationProviderV1 for CheckedProvider {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.inner.build(identity, record)
    }
    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        material: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let result = self.inner.build_published(identity, record, material)?;
        self.returned_ok.fetch_add(1, Ordering::SeqCst);
        Ok(result)
    }
}

struct Case {
    _root: tempfile::TempDir,
    source_path: std::path::PathBuf,
    identity: AgentdIdentity,
    key: SigningKey,
    provider: Arc<CheckedProvider>,
    control: Arc<Mutex<codex_hepta_infer_core::durable_control::DurableInferenceControl>>,
    request: codex_hepta_infer_core::NeuronFeatureRequestV1,
    issuer_calls: Arc<AtomicUsize>,
    issuer: tokio::task::JoinHandle<source_fixture::Result<()>>,
    ingress: AuthBusObjectiveIngress,
    client: AgentdClient,
    runtime: tokio::task::JoinHandle<Result<(), AgentdError>>,
}

fn private_json(path: &Path, value: &impl serde::Serialize) {
    std::fs::write(path, serde_json::to_vec(value).unwrap()).unwrap();
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600)).unwrap();
}

fn expected_objective(ingress: &AuthBusObjectiveIngress) -> Digest32 {
    let envelope =
        decode_source_envelope_json_v1(ingress.body.source_envelope_json.as_bytes()).unwrap();
    let profile = decode_admission_profile_json_v1(&profile_json()).unwrap();
    let context = ObjectiveAdmissionContextV1 {
        revision: Revision::new(ingress.body.objective_revision).unwrap(),
        now_unix_micros: now_ms().unwrap() * 1_000,
        selected_profile_digest: profile.digest().unwrap(),
        source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
            source_identity: id(&ingress.issuer_id),
            source_digest: envelope.structured_intent.provenance.source_digest,
        },
    };
    admit_and_compile_objective_v1(&envelope, &profile, &context)
        .unwrap()
        .compile_result
        .unwrap()
        .objective
        .semantic_digest
}

fn trust_for_objective(objective: Digest32, now: u64) -> ActivatedLearningTrustV1 {
    let binding = AgentdEvaluationBindingV1 {
        run_id: id("unused-trust-bootstrap"),
        objective_digest: objective,
        snapshot_digest: digest("unused-snapshot"),
        context_receipt_digest: digest("unused-context"),
        candidate_set_digest: digest("unused-candidates"),
        selected_candidate_id: id("action.read"),
    };
    // Discard the bootstrap attestation. The delegate signs the actual context
    // only after original control-journal numerical readback.
    evaluation::evidence_fixture(&binding, now).0
}

async fn case(mutation: Mutation) -> Case {
    assert_eq!(
        std::env::var("HEPTA_INTUITION_PROFILE").unwrap(),
        "development"
    );
    let _runtime = source_fixture::runtime();
    let root = tempfile::Builder::new().prefix("hqs-").tempdir().unwrap();
    let root_path = root.path().canonicalize().unwrap();
    std::fs::set_permissions(&root_path, std::fs::Permissions::from_mode(0o700)).unwrap();
    let fleet = HeptaFleetRoot::parse(root_path.join("fleet")).unwrap();
    let registry = FleetRegistry::initialize(fleet.clone()).unwrap();
    let workspace = root_path.join("workspace");
    std::fs::create_dir(&workspace).unwrap();
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap();
    let manifest = AgentManifest::new(
        agent.clone(),
        WorkspaceBinding::new(&workspace, &fleet).unwrap(),
        ResourceBudget::local_default(),
    )
    .unwrap();
    let registered = registry.register(manifest).unwrap();
    registry
        .compare_and_transition(&agent, 0, AgentLifecycle::Starting)
        .unwrap();
    let config = AgentdConfig::load(
        fleet.as_path().to_path_buf(),
        agent.clone(),
        1,
        registered.layout.home_root().into(),
        registered.layout.run_root().into(),
        registered.layout.home_root().into(),
        workspace,
    )
    .unwrap();
    let identity = config.identity().clone();
    // Same explicit embedding contract used by the existing cross-crate host.
    // This process is dedicated to one fixture and never changes environment HOME.
    codex_utils_home_dir::set_process_codex_home_override(
        codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(&identity.home_root)
            .unwrap(),
    )
    .unwrap();
    std::fs::set_permissions(&identity.home_root, std::fs::Permissions::from_mode(0o700)).unwrap();
    // The registry bootstrap is the actual original durable owner and is
    // dropped before normal Agentd opens its sole live owner.
    let mut prompt_owner =
        DurablePromptRegistry::open_state_dir(&identity.home_root.join("prompt-registry"), 16_384)
            .unwrap();
    let registered =
        RegisteredPromptFixture::install(&mut prompt_owner, &root_path.join("prompt-authority"));
    let prompt_digest = prompt_owner.registry().unwrap().snapshot_digest();
    drop(prompt_owner);
    let key = SigningKey::from_bytes(&[55; 32]);
    let source = source_fixture::source_bytes(now_ms().unwrap() + 30_000);
    let mut ingress = ingress::request(&identity, &key, 1, &["read"]);
    let mut envelope: serde_json::Value =
        serde_json::from_str(&ingress.body.source_envelope_json).unwrap();
    envelope["structuredIntent"]["provenance"]["sourceDigest"] =
        json!(Digest32::of_bytes(&source).to_string());
    let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&envelope).unwrap()).unwrap();
    envelope["intentDigest"] = json!(
        canonical_objective_intent_digest_v1(&parsed)
            .unwrap()
            .to_string()
    );
    ingress.body.source_envelope_json = serde_json::to_string(&envelope).unwrap();
    ingress.body.authority_epoch = 11;
    ingress.body.prompt_registry_digest = prompt_digest.to_string();
    ingress.body.model_tuple_digest = registered.tuple.digest().to_string();
    sign_request(&identity, &key, &mut ingress);
    let objective = expected_objective(&ingress);
    let (mut prototype, _) = owners::signed_fixture();
    let ndu = rescope_utility(&mut prototype.inputs, objective);
    let source_path = root_path.join("numeric");
    std::fs::create_dir(&source_path).unwrap();
    let source = SourceFixture::new(&source_path, &identity, ingress.body.clone(), source, ndu)
        .await
        .unwrap();
    let SourceFixture {
        reader,
        host,
        control,
        attempt,
        binding,
        request,
        issuer_calls,
        server: issuer,
    } = source;
    let qualification_time = now_ms().unwrap();
    let delegate = Arc::new(ObservedInputs {
        control: Arc::clone(&control),
        request: request.clone(),
        scope: binding.context.scope_digest,
        prompt: registered.request(objective),
        qualification_time,
        started: Instant::now(),
        mutation,
    });
    let provider = Arc::new(CheckedProvider {
        inner: Arc::new(
            AgentdSequenceReadoutProviderV1::new(
                reader,
                host,
                Arc::clone(&control),
                attempt,
                tokio::runtime::Handle::current(),
                delegate,
                binding,
            )
            .unwrap(),
        ),
        returned_ok: AtomicUsize::new(0),
    });
    let authority = root_path.join("intelligence-authority.json");
    owners::write_authority_file(
        &authority,
        &prototype.owners,
        prototype.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, owners::authority_verifier())
        .unwrap()
        .with_evaluation_trust(trust_for_objective(objective, qualification_time))
        .unwrap();
    let trust_file = identity.home_root.join("authbus-trust.json");
    let public_key_hex: String = key
        .verifying_key()
        .as_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    private_json(
        &trust_file,
        &json!({"schema_version":1,"agent_id":agent.as_str(),"issuer_id":"issuer:test","key_epoch":1,
        "public_key_hex":public_key_hex,"revoked":false,"thread_ids":["thread:test"]}),
    );
    let evidence = codex_hepta_evidence::HeptaEvidenceStore::open(
        &codex_state::SqliteConfig::from_sqlite_home(
            codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(&identity.home_root)
                .unwrap(),
        ),
    )
    .await
    .unwrap();
    let frontier = evidence.authbus_replay_frontier_digest().await.unwrap();
    drop(evidence);
    let checkpoint = root_path.join("authbus-checkpoint.json");
    private_json(
        &checkpoint,
        &json!({"schema_version":1,"agent_id":agent.as_str(),"generation":1,"digest":frontier.to_string()}),
    );
    let profile = identity.home_root.join("objective-profile.json");
    std::fs::write(&profile, profile_json()).unwrap();
    std::fs::set_permissions(&profile, std::fs::Permissions::from_mode(0o600)).unwrap();
    // No response transport is used by this typed numerical source test.
    std::fs::write(identity.home_root.join("config.toml"),"model = \"q24-ingress-fixture\"\nmodel_provider = \"q24_ingress_fixture\"\napproval_policy = \"never\"\nsandbox_mode = \"read-only\"\n[model_providers.q24_ingress_fixture]\nname = \"Unused test response endpoint\"\nbase_url = \"http://127.0.0.1:9/v1\"\nwire_api = \"responses\"\nrequires_openai_auth = false\n").unwrap();
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let config = config
        .with_authbus_trust_file(trust_file)
        .with_authbus_checkpoint_file(checkpoint)
        .with_objective_profile_file(profile)
        .with_objective_input_owner(owner)
        .unwrap()
        .with_intelligence_product_runner(Arc::new(runner))
        .unwrap()
        .with_intelligence_invocation_provider(provider.clone())
        .unwrap();
    registry
        .compare_and_transition(&agent, 1, AgentLifecycle::Running)
        .unwrap();
    let runtime = tokio::spawn(codex_hepta_agentd::run(
        config,
        codex_arg0::Arg0DispatchPaths {
            codex_self_exe: Some(std::env::current_exe().unwrap()),
            ..Default::default()
        },
    ));
    let client = AgentdClient::new(identity.control_socket.clone(), agent, 1).unwrap();
    let deadline = Instant::now() + Duration::from_secs(15);
    loop {
        if runtime.is_finished() {
            panic!("actual Agentd startup failed: {:?}", runtime.await);
        }
        if client.health().await.is_ok_and(|health| health.ready) {
            break;
        }
        assert!(
            Instant::now() < deadline,
            "actual Agentd readiness timed out"
        );
        tokio::time::sleep(Duration::from_millis(20)).await;
    }
    Case {
        _root: root,
        source_path,
        identity,
        key,
        provider,
        control,
        request,
        issuer_calls,
        issuer,
        ingress,
        client,
        runtime,
    }
}

async fn verify(mode: &str) {
    let mutation = match mode {
        "drive" => Mutation::Drive,
        "state" => Mutation::State,
        "objective" => Mutation::Objective,
        _ => Mutation::None,
    };
    let case = case(mutation).await;
    if mode == "foreign" {
        let before = std::fs::read(case.source_path.join("control")).unwrap();
        let mut foreign = case.ingress.clone();
        foreign.body.run_id = "run.other-source".into();
        sign_request(&case.identity, &case.key, &mut foreign);
        let error = case.client.objective_start(foreign).await.unwrap_err();
        assert!(error.to_string().contains("published_binding"), "{error}");
        assert_eq!(case.provider.returned_ok.load(Ordering::SeqCst), 0);
        assert_eq!(case.issuer_calls.load(Ordering::SeqCst), 0);
        assert_eq!(
            std::fs::read(case.source_path.join("control")).unwrap(),
            before
        );
        assert!(
            std::fs::read(case.source_path.join("acquire"))
                .unwrap()
                .is_empty()
        );
        assert!(
            case.control
                .lock()
                .unwrap()
                .neuron_feature_record(&case.request)
                .unwrap()
                .is_none()
        );
        case.issuer.abort();
        let _ = case.issuer.await;
    } else {
        let result = case.client.objective_start(case.ingress.clone()).await;
        if mode == "success" {
            let admitted = result.expect("ordinary source-bound model provider");
            assert!(
                matches!(&admitted,ObjectiveStartOutcome::Admitted {receipt} if receipt.disposition=="canonical_ready"),
                "{admitted:?}"
            );
            assert_eq!(case.provider.returned_ok.load(Ordering::SeqCst), 1);
            let status = case
                .client
                .run_status(case.ingress.body.run_id.clone())
                .await
                .unwrap()
                .unwrap();
            assert_eq!(status.phase, AgentRunPhase::ContextAttached);
            println!(
                "HEPTA_ORDINARY_Q24 provider_ok=1 numerical_execution=1 issuer_contacts=1 context_attached=1 outcome_appends=0 development_profile=1"
            );
        } else {
            let expected = match mode {
                "drive" => "returned_neural_input",
                "state" => "returned_neural_state",
                "objective" => "returned_objective",
                _ => panic!("unknown fixture mode"),
            };
            let error = result.unwrap_err();
            assert!(error.to_string().contains(expected), "{error}");
            assert_eq!(case.provider.returned_ok.load(Ordering::SeqCst), 0);
            assert!(
                case.client
                    .run_status(case.ingress.body.run_id.clone())
                    .await
                    .unwrap()
                    .is_none()
            );
        }
        case.issuer.await.unwrap().unwrap();
        assert_eq!(case.issuer_calls.load(Ordering::SeqCst), 1);
        let receipt = case
            .control
            .lock()
            .unwrap()
            .neuron_feature_record(&case.request)
            .unwrap()
            .unwrap()
            .receipt
            .clone()
            .unwrap();
        assert_eq!(receipt.drive_q24, vec![10_485_760, 0, 0, 0, 0]);
        assert_eq!(receipt.prediction_q24, vec![0; 5]);
        assert!(receipt.observed_memory_bytes > 0);
        assert!(!receipt.authority.grants_any());
    }
    // End this isolated qualification process without claiming a successful
    // downstream action, terminal Outcome, graceful drain or model adoption.
    case.runtime.abort();
    let _ = case.runtime.await;
}

fn child(mode: &str) {
    let output = std::process::Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "source_q24_fixture_child",
            "--ignored",
            "--nocapture",
        ])
        .env("HEPTA_Q24_FIXTURE_MODE", mode)
        .env("HEPTA_INTUITION_PROFILE", "development")
        .output()
        .unwrap();
    println!("{}", String::from_utf8_lossy(&output.stdout));
    assert!(
        output.status.success(),
        "fixture {mode} failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn source_q24_provider_returns_ok_on_ordinary_signed_ingress_and_context_is_attached() {
    child("success");
}

#[test]
fn source_q24_provider_rejects_returned_drive_state_and_objective_substitution() {
    for mode in ["drive", "state", "objective"] {
        child(mode);
    }
}

#[test]
fn source_q24_provider_rejects_another_run_before_issuer_or_numerical_intent() {
    child("foreign");
}

#[test]
#[ignore = "explicit isolated child selected by the three integration tests"]
fn source_q24_fixture_child() {
    let mode = std::env::var("HEPTA_Q24_FIXTURE_MODE").expect("isolated fixture mode is required");
    tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .enable_all()
        .build()
        .unwrap()
        .block_on(verify(&mode));
}
