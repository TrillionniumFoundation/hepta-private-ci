//! Actual control-socket ingress with development readiness fixtures. These tests
//! do not start a model consumer or establish production/paid-effect authority.

use std::sync::Arc;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_memory::CognitiveStore;
use codex_uds::UnixListener;
use codex_uds::UnixStream;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio_util::sync::CancellationToken;

use super::pon_host_tests::ProcessFixture;
use super::tests::Fixture;
use super::tests::effect_intent;
use super::tests::hex;
use super::tests::prepare_effect;
use super::tests::signed_final_use;
use super::*;
use crate::AgentdClient;
use crate::AgentdControlServer;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AgentdResponse;
use crate::AgentdState;
use crate::AutomationEffectObservation;
use crate::AutomationEffectWireProfile;
use crate::intuition_policy_serving::ServingProfile;

pub(crate) struct NativeControlFixture {
    pub(crate) client: AgentdClient,
    state: Arc<AgentdState>,
    references_after_close: usize,
    cancellation: CancellationToken,
    task: Option<tokio::task::JoinHandle<Result<(), AgentdError>>>,
}

impl NativeControlFixture {
    pub(super) async fn start(fixture: &Fixture, config: &Path) -> anyhow::Result<Self> {
        let identity = &fixture.identity;
        fs::create_dir_all(&identity.home_root)?;
        fs::create_dir_all(&identity.run_root)?;
        let record = fixture.registry.load_agent(&identity.agent_id)?;
        if record.lifecycle.generation == 0 {
            fixture.registry.compare_and_transition(
                &identity.agent_id,
                0,
                AgentLifecycle::Starting,
            )?;
            fixture.registry.compare_and_transition(
                &identity.agent_id,
                1,
                AgentLifecycle::Running,
            )?;
        } else {
            anyhow::ensure!(
                record.lifecycle.generation == 2
                    && record.lifecycle.lifecycle == AgentLifecycle::Running,
                "control fixture must reopen the original running generation"
            );
        }
        let state = Arc::new(AgentdState::new_with_intuition_profile(
            identity.clone(),
            fixture.registry.clone(),
            32,
            ServingProfile::Development,
        )?);
        state.attach_cognitive_store(Arc::new(CognitiveStore::open(&identity.layout).await?))?;
        state.attach_automation_store(fixture.store.clone())?;
        state.attach_automation_effect_host(Arc::new(AgentdAutomationEffectHost::open(
            identity, config,
        )?))?;
        state.refresh_generation()?;
        state.mark_runtime_prerequisites_ready()?;
        // Only the App Server readiness signal is a fixture. The control server,
        // capability negotiation, authorization and exact-byte owner are real.
        state.mark_app_server_ready()?;
        Self::bind(state).await
    }

    pub(crate) async fn bind(state: Arc<AgentdState>) -> anyhow::Result<Self> {
        let identity = state.identity().clone();
        let references_after_close = Arc::strong_count(&state);
        let cancellation = CancellationToken::new();
        let server = AgentdControlServer::bind(
            identity.control_socket.clone(),
            Arc::clone(&state),
            cancellation.clone(),
        )
        .await?;
        let task = tokio::spawn(server.run());
        let client = AgentdClient::new(
            identity.control_socket.clone(),
            identity.agent_id.clone(),
            identity.spawn_generation,
        )?;
        Ok(Self {
            client,
            state,
            references_after_close,
            cancellation,
            task: Some(task),
        })
    }

    pub(crate) async fn close(mut self) -> anyhow::Result<()> {
        self.cancellation.cancel();
        if let Some(task) = self.task.take() {
            task.await??;
        }
        // A received response may precede the connection task's final drop.
        // Wait for our original state owner before testing a cold authority reopen.
        tokio::time::timeout(Duration::from_secs(2), async {
            while Arc::strong_count(&self.state) != self.references_after_close {
                tokio::task::yield_now().await;
            }
        })
        .await?;
        Ok(())
    }
}

impl Drop for NativeControlFixture {
    fn drop(&mut self) {
        self.cancellation.cancel();
    }
}

async fn raw_request(
    fixture: &Fixture,
    request: &AgentdRequest,
) -> anyhow::Result<Option<AgentdResponse>> {
    let mut stream = UnixStream::connect(&fixture.identity.control_socket).await?;
    let mut bytes = serde_json::to_vec(request)?;
    bytes.push(b'\n');
    if let Err(error) = stream.write_all(&bytes).await {
        if matches!(
            error.kind(),
            io::ErrorKind::BrokenPipe | io::ErrorKind::ConnectionReset
        ) {
            return Ok(None);
        }
        return Err(error.into());
    }
    let mut response = Vec::new();
    let mut reader = BufReader::new(stream).take(crate::MAX_CONTROL_FRAME_BYTES + 1);
    match tokio::time::timeout(
        Duration::from_secs(2),
        reader.read_until(b'\n', &mut response),
    )
    .await?
    {
        Ok(_) => {}
        Err(error) if error.kind() == io::ErrorKind::ConnectionReset => return Ok(None),
        Err(error) => return Err(error.into()),
    }
    if response.is_empty() {
        return Ok(None);
    }
    anyhow::ensure!(
        response.len() as u64 <= crate::MAX_CONTROL_FRAME_BYTES && response.ends_with(b"\n"),
        "invalid bounded response"
    );
    Ok(Some(serde_json::from_slice(&response)?))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_control_maximum_packet_crosses_public_route_and_rejects_bad_ingress()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let process = ProcessFixture::new(&fixture, 10_000)?;
    let profile = AutomationEffectWireProfile::ExactPublicPacketV1;
    let packet: Vec<u8> = (0..profile.maximum_payload_bytes())
        .map(|index| (index % 251) as u8)
        .collect();
    fs::write(process.store.join("expected"), &packet)?;
    let now = super::pon_host_tests::now_ms()?;
    let mut intent = effect_intent(&process.scope);
    intent.payload_digest = Sha256Digest::for_bytes(&packet);
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &process.signing_key)?;
    let control = NativeControlFixture::start(&fixture, &process.config).await?;
    let caps = control.client.capabilities().await?;
    assert!(caps.capabilities.iter().any(|cap| cap.id
        == crate::AGENTD_CAPABILITY_AUTOMATION_EXACT_PACKET_V1
        && cap.major == 1));
    let oversized = vec![0; profile.maximum_payload_bytes() + 1];
    assert!(matches!(
        control
            .client
            .automation_execute_effect(
                intent.clone(),
                &oversized,
                grant.clone(),
                "oversized".to_string()
            )
            .await,
        Err(AgentdError::Invalid(_))
    ));
    for invalid in ["", "0", "zz"] {
        let request = AgentdRequest::automation_execute_effect(
            50,
            1,
            intent.clone(),
            invalid.to_string(),
            grant.clone(),
            "invalid-hex".to_string(),
        );
        let response = raw_request(&fixture, &request)
            .await?
            .expect("bounded error response");
        assert!(matches!(response.payload, AgentdPayload::Error { .. }));
    }
    let large_ordinary = AgentdRequest {
        schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 51,
        spawn_generation: 1,
        method: AgentdMethod::AuthBusTextStatus {
            delivery_id: "x".repeat(crate::MAX_CONTROL_FRAME_BYTES as usize),
        },
    };
    assert!(raw_request(&fixture, &large_ordinary).await?.is_none());
    let large_metadata = AgentdRequest::automation_execute_effect(
        52,
        1,
        intent.clone(),
        "00".to_string(),
        grant.clone(),
        "x".repeat(crate::MAX_CONTROL_FRAME_BYTES as usize),
    );
    assert!(raw_request(&fixture, &large_metadata).await?.is_none());
    let too_many_hex = AgentdRequest::automation_execute_effect(
        53,
        1,
        intent.clone(),
        hex(&oversized),
        grant.clone(),
        "oversized-raw".to_string(),
    );
    assert!(raw_request(&fixture, &too_many_hex).await?.is_none());
    assert!(process.calls()?.is_empty());
    let receipt = control
        .client
        .automation_execute_effect(
            intent.clone(),
            &packet,
            grant.clone(),
            "maximum-packet".to_string(),
        )
        .await?;
    assert_eq!(receipt.observation, AutomationEffectObservation::Succeeded);
    assert_eq!(
        control
            .client
            .automation_execute_effect(intent, &packet, grant, "maximum-packet".to_string())
            .await?,
        receipt
    );
    assert_eq!(process.calls()?, vec!["submit", "packet-status"]);
    assert_eq!(fs::read(process.store.join("received-submit"))?, packet);
    control.close().await?;
    fixture.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_control_client_refuses_large_body_without_exact_packet_capability()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let socket = &fixture.identity.control_socket;
    codex_uds::prepare_private_socket_directory(socket.parent().expect("socket parent")).await?;
    let mut listener = UnixListener::bind(socket).await?;
    let owner = fixture.identity.agent_id.clone();
    let server = tokio::spawn(async move {
        let stream = listener.accept().await?;
        let (reader, mut writer) = tokio::io::split(stream);
        let mut reader = BufReader::new(reader).take(crate::MAX_CONTROL_FRAME_BYTES + 1);
        let mut bytes = Vec::new();
        reader.read_until(b'\n', &mut bytes).await?;
        let request: AgentdRequest = serde_json::from_slice(&bytes)?;
        assert_eq!(request.method, AgentdMethod::Capabilities);
        let response = AgentdResponse {
            schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
            request_id: request.request_id,
            agent_id: owner,
            spawn_generation: 1,
            current_generation: 1,
            payload: AgentdPayload::Capabilities(
                crate::AgentdCapabilitySet::new(vec![
                    crate::AgentdCapability::new(
                        crate::AGENTD_CAPABILITY_AUTOMATION_EXTERNAL_EFFECT,
                        1,
                        0,
                    )
                    .map_err(anyhow::Error::msg)?,
                ])
                .map_err(anyhow::Error::msg)?,
            ),
        };
        let mut bytes = serde_json::to_vec(&response)?;
        bytes.push(b'\n');
        writer.write_all(&bytes).await?;
        writer.shutdown().await?;
        Ok::<_, anyhow::Error>(())
    });
    let client = AgentdClient::new(socket.clone(), fixture.identity.agent_id.clone(), 1)?;
    let scope = Sha256Digest::for_bytes(b"wire-negotiation-only");
    let mut intent = effect_intent(&scope);
    let packet = vec![0; crate::MAX_AUTOMATION_EFFECT_WIRE_BYTES + 1];
    intent.payload_digest = Sha256Digest::for_bytes(&packet);
    let grant = signed_final_use(
        &intent,
        super::pon_host_tests::now_ms()?,
        &ed25519_dalek::SigningKey::from_bytes(&[29; 32]),
    )?;
    let error = client
        .automation_execute_effect(intent, &packet, grant, "capability-denied".to_string())
        .await
        .expect_err("peer lacks larger packet capability");
    assert!(
        matches!(error, AgentdError::Invalid(message) if message.contains("advertised wire profile"))
    );
    server.await??;
    fixture.store.close().await;
    Ok(())
}
