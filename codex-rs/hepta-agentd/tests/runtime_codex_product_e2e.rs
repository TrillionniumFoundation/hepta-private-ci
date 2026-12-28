#![cfg(unix)]

use std::collections::BTreeSet;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use app_test_support::MockResponsesConfig;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeBoundaryStatus;
use codex_hepta_infer_worker_host::native_app_server::NativeRunStatus;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use core_test_support::responses;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde::Serialize;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio_util::sync::CancellationToken;
use wiremock::Mock;
use wiremock::ResponseTemplate;
use wiremock::matchers::header;
use wiremock::matchers::method;
use wiremock::matchers::path_regex;

mod support;

use support::fleet::FleetHarness;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
const MODEL: &str = "gpt-5.2";
const REQUEST_ID: &str = "runtime-codex-product-e2e";
const AUTHORITY_SCHEMA: u32 = 1;
const AUTHORITY_OPERATION: &str = "runtime.codex.turn_start";
// Synthetic local-provider fixture only. No real credential or account is used.
const BORROWED_ACCESS: &str = "header.eyJleHAiOjQxMDI0NDQ4MDB9.signature";
const BORROWED_ID: &str = "header.eyJodHRwczovL2FwaS5vcGVuYWkuY29tL2F1dGgiOnsiY2hhdGdwdF9hY2NvdW50X2lkIjoiZml4dHVyZS1hY2NvdW50IiwiY2hhdGdwdF91c2VyX2lkIjoiZml4dHVyZS11c2VyIn19.signature";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct IssuerRequest {
    schema_version: u32,
    operation: String,
    binding: FinalUseBinding,
}

#[derive(Serialize)]
#[serde(deny_unknown_fields)]
struct IssuerResponse {
    schema_version: u32,
    revocations: FinalUseRevocations,
    grant: Option<SignedFinalUseGrant>,
    denial_reason: Option<String>,
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn runtime_codex_product_caller_commits_one_authorized_terminal_turn() -> Result<()> {
    run_native_provider_turn(ProviderAuth::Runtime).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn borrowed_provider_auth_native_driver_keeps_account_and_runtime_separate() -> Result<()> {
    run_native_provider_turn(ProviderAuth::Borrowed).await
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum ProviderAuth {
    Runtime,
    Borrowed,
}

async fn run_native_provider_turn(auth: ProviderAuth) -> Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register(AGENT_ID, "runtime-codex-workspace")?;

    let provider = responses::start_mock_server().await;
    let source_home = tempfile::tempdir()?;
    let source_home_path = source_home.path().canonicalize()?;
    if auth == ProviderAuth::Borrowed {
        for home in [&source_home_path, &agent.layout.home_root().to_path_buf()] {
            std::fs::set_permissions(home, std::fs::Permissions::from_mode(0o700))?;
            MockResponsesConfig::new(&provider.uri())
                .with_provider_config("requires_openai_auth = true")
                .with_root_config(&format!("chatgpt_base_url = {:?}", provider.uri()))
                .write(home)?;
        }
        let auth_file = source_home_path.join("auth.json");
        std::fs::write(
            &auth_file,
            serde_json::to_vec(&serde_json::json!({
                "auth_mode":"chatgpt", "OPENAI_API_KEY":null,
                "tokens":{"id_token":BORROWED_ID, "access_token":BORROWED_ACCESS,
                    "refresh_token":"synthetic-refresh", "account_id":"fixture-account"},
                "last_refresh":"2099-01-01T00:00:00Z"
            }))?,
        )?;
        std::fs::set_permissions(auth_file, std::fs::Permissions::from_mode(0o600))?;
    } else {
        MockResponsesConfig::new(&provider.uri()).write(agent.layout.home_root())?;
    }
    mount_terminal_response(&provider, auth).await;

    // Keep an earlier Result error visible before the mock's Drop verification.
    let outcome: Result<()> = async {
        if auth == ProviderAuth::Borrowed {
            let command = codex_hepta_supervisor::AgentCommand::new(
                support::fleet::agentd_binary()?,
                [
                    vec![
                        "--borrowed-provider-auth-store".into(),
                        source_home_path.as_os_str().to_owned(),
                    ],
                    agent.recovery_args(),
                ]
                .concat(),
            )?;
            fleet.start_command(&agent, command)?;
        } else {
            fleet.start(&agent)?;
        }

        let (_, health) = fleet.wait_ready(&agent, /*generation*/ 1).await?;
        ensure!(health.ready && !health.fenced);
        let original_auth = if auth == ProviderAuth::Borrowed {
            let original = std::fs::read(source_home_path.join("auth.json"))?;
            let client = support::fleet::connect_app_server(
                agent.layout.app_server_socket(),
                "borrowed-provider-auth-test",
                64,
            )
            .await?;
            ensure!(client.codex_home() == Some(agent.layout.home_root().to_string_lossy().as_ref()));
            let handle = client.request_handle();
            for (index, (method, params)) in [
                ("account/login/start", serde_json::json!({"type":"apiKey", "apiKey":"replacement-synthetic-key"})),
                ("account/login/start", serde_json::json!({"type":"chatgptAuthTokens", "accessToken":"synthetic", "chatgptAccountId":"fixture"})),
                ("account/logout", serde_json::Value::Null),
                ("getAuthStatus", serde_json::json!({"includeToken":true, "refreshToken":false})),
            ].into_iter().enumerate() {
                let response = handle.request_json_rpc(codex_app_server_protocol::JSONRPCRequest {
                    trace: None,
                    id: codex_app_server_protocol::RequestId::Integer(index as i64 + 1),
                    method: method.into(), params: Some(params),
                }).await?;
                let error = match response {
                    Err(error) => error,
                    Ok(response) => anyhow::bail!(
                        "borrowed account mutation/export must be rejected: {response:?}"
                    ),
                };
                ensure!(error.message.starts_with("borrowed provider authentication is owned by the host"));
            }
            let metadata = handle
                .request_json_rpc(codex_app_server_protocol::JSONRPCRequest {
                    trace: None,
                    id: codex_app_server_protocol::RequestId::Integer(10),
                    method: "getAuthStatus".into(),
                    params: Some(serde_json::json!({"includeToken":false, "refreshToken":false})),
                })
                .await?
                .map_err(|error| anyhow::anyhow!("metadata request failed: {error:?}"))?;
            ensure!(
                metadata
                    .get("authToken")
                    .is_some_and(serde_json::Value::is_null)
            );
            Some(original)
        } else {
            None
        };

        let authority_root = tempfile::tempdir()?;
        std::fs::set_permissions(
            authority_root.path(),
            std::fs::Permissions::from_mode(0o700),
        )?;
        let authority_socket = authority_root.path().join("final-use.sock");
        let listener = UnixListener::bind(&authority_socket)?;
        std::fs::set_permissions(&authority_socket, std::fs::Permissions::from_mode(0o660))?;
        let issuer_uid = std::fs::metadata(&authority_socket)?.uid();

        let signer = SigningKey::from_bytes(&[73; 32]);
        let authorizer = UnixFinalUseAuthorizer::from_config(FinalUseAuthorizerConfig {
            issuer_socket: authority_socket,
            issuer_uid,
            signer_id: "authority-owner".to_string(),
            verifying_key: signer.verifying_key().to_bytes(),
            authority_state_dir: authority_root.path().join("authority-state"),
            authority_epoch: 9,
            revocation_revision: 1,
            revoked_grant_ids: BTreeSet::new(),
            issuer_timeout_ms: 2_000,
            issuer_process_identity: None,
        })
        .map_err(|error| anyhow::anyhow!(error.to_string()))?;

        let issuer = tokio::spawn(async move { serve_one_grant(listener, signer).await });

        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: agent.layout.agentd_control_socket().to_path_buf(),
            agent_id: agent.agent_id.clone(),
            generation: 1,
            model: MODEL.to_string(),
            timeout: Duration::from_secs(20),
        })
        .map_err(|error| anyhow::anyhow!(error.to_string()))?
        .with_turn_start_authorizer(Arc::new(authorizer));

        let journal_root = tempfile::tempdir()?;
        let journal = journal_root.path().join("runtime-codex.journal");
        let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 32)?;
        let cancellation = CancellationToken::new();
        let output = driver
            .run(
                &mut control,
                NativeAdmission {
                    request_id: REQUEST_ID.to_string(),
                    maximum_in_flight: 1,
                },
                "Return the exact phrase runtime codex e2e.".to_string(),
                None,
                &cancellation,
            )
            .await
            .map_err(|error| anyhow::anyhow!(error.to_string()))?;

        issuer
            .await
            .context("final-use issuer task failed to join")??;

        ensure!(output.status == NativeRunStatus::Completed);
        ensure!(output.boundary_status == NativeBoundaryStatus::Succeeded);
        ensure!(output.terminal_observed);
        ensure!(
            output
                .codex_terminal_correlation_digest
                .as_deref()
                .is_some_and(|digest| digest.len() == 64),
            "terminal success omitted its exact Codex correlation digest"
        );

        let record = control
            .native_record(REQUEST_ID)
            .context("durable runtime.codex record disappeared")?;
        ensure!(
            record
                .dispatch
                .as_ref()
                .and_then(|dispatch| dispatch.codex_authority_witness_sha256.as_deref())
                .is_some_and(|digest| digest.len() == 64),
            "durable dispatch omitted the final-use authority witness"
        );
        let dispatch = record
            .dispatch
            .as_ref()
            .context("durable runtime.codex dispatch disappeared")?;
        ensure!(
            dispatch.codex_authority_epoch == Some(9),
            "durable dispatch omitted or changed the final-use authority epoch"
        );
        ensure!(
            dispatch.codex_revocation_revision == Some(1),
            "durable dispatch omitted or changed the final-use revocation revision"
        );
        ensure!(
            dispatch
                .codex_revocation_head_sha256
                .as_deref()
                .is_some_and(|digest| digest.len() == 64),
            "durable dispatch omitted the exact final-use revocation-head digest"
        );
        ensure!(
            record
                .observation
                .as_ref()
                .is_some_and(|observed| observed.terminal_observed),
            "durable owner did not persist the terminal observation"
        );

        let physical_sends = provider
            .received_requests()
            .await
            .unwrap_or_default()
            .into_iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count();
        ensure!(
            physical_sends == 1,
            "runtime.codex product caller sent {physical_sends} physical provider requests instead of exactly one"
        );
        if let Some(original) = original_auth {
            ensure!(std::fs::read(source_home_path.join("auth.json"))? == original);
            ensure!(!agent.layout.home_root().join("auth.json").exists());
            let source_files = std::fs::read_dir(&source_home_path)?
                .map(|entry| entry.map(|entry| entry.file_name()))
                .collect::<std::io::Result<BTreeSet<_>>>()?;
            ensure!(source_files == BTreeSet::from(["auth.json".into(), "config.toml".into()]));
        }

        drop(fleet);
        Ok(())
    }
    .await;
    if let Err(error) = &outcome {
        eprintln!("runtime.codex product fixture failed before mock verification: {error:#}");
    }
    outcome
}

async fn mount_terminal_response(server: &wiremock::MockServer, auth: ProviderAuth) {
    let body = responses::sse(vec![
        responses::ev_assistant_message("runtime-codex-message", "runtime codex e2e"),
        responses::ev_completed("runtime-codex-response"),
    ]);
    let mock = Mock::given(method("POST")).and(path_regex(".*/responses$"));
    let mock = if auth == ProviderAuth::Borrowed {
        mock.and(header("authorization", format!("Bearer {BORROWED_ACCESS}")))
    } else {
        mock
    };
    mock.respond_with(
        ResponseTemplate::new(200)
            .insert_header("content-type", "text/event-stream")
            .set_body_string(body),
    )
    .expect(1)
    .mount(server)
    .await;
}

async fn serve_one_grant(listener: UnixListener, signer: SigningKey) -> Result<()> {
    let (mut stream, _) = listener.accept().await?;
    let mut length = [0_u8; 4];
    stream.read_exact(&mut length).await?;
    let request_len = usize::try_from(u32::from_be_bytes(length))?;
    ensure!(
        (1..=16 * 1024).contains(&request_len),
        "invalid final-use authority request length"
    );
    let mut request_bytes = vec![0_u8; request_len];
    stream.read_exact(&mut request_bytes).await?;
    let request: IssuerRequest = serde_json::from_slice(&request_bytes)?;
    ensure!(request.schema_version == AUTHORITY_SCHEMA);
    ensure!(request.operation == AUTHORITY_OPERATION);

    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "authority-owner".to_string(),
        authority_epoch: head.authority_epoch,
        grant_id: "runtime-codex-product-e2e-grant".to_string(),
        nonce: [91; 32],
        binding: request.binding,
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now
            .checked_add(60_000)
            .context("test grant expiry overflow")?,
    };
    let signature = signer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    let response = IssuerResponse {
        schema_version: AUTHORITY_SCHEMA,
        revocations: head,
        grant: Some(SignedFinalUseGrant { grant, signature }),
        denial_reason: None,
    };
    let bytes = serde_json::to_vec(&response)?;
    let response_len = u32::try_from(bytes.len())?;
    stream.write_all(&response_len.to_be_bytes()).await?;
    stream.write_all(&bytes).await?;
    stream.flush().await?;
    Ok(())
}
