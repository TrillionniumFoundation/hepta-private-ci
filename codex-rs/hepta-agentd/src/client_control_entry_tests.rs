//! These peers exercise the actual control framing and typed call entry points.
//! They do not validate AuthBus signatures or create a real task admission.

use std::time::Duration;

use codex_hepta_agent_protocol::AuthBusObjectiveBody;
use codex_hepta_agent_protocol::ObjectiveRunAdmission;
use pretty_assertions::assert_eq;

use super::*;

#[derive(Clone, Copy)]
enum StartCall {
    Immediate,
    Bounded,
}

fn protocol_request() -> AuthBusObjectiveIngress {
    let digest = "11".repeat(/*n*/ 32);
    AuthBusObjectiveIngress {
        issuer_id: "protocol-only-fixture".into(),
        key_epoch: 1,
        message_id: "one-objective-frame".into(),
        sequence: 1,
        expires_at_ms: 1,
        signature_hex: "22".repeat(/*n*/ 64),
        body: AuthBusObjectiveBody {
            spawn_generation: 1,
            run_id: "protocol-only-run".into(),
            objective_revision: 1,
            source_envelope_json: "{}".into(),
            runtime_body_digest: digest.clone(),
            preference_state_digest: digest.clone(),
            model_tuple_digest: digest.clone(),
            prompt_registry_digest: digest.clone(),
            artifact_set_digest: digest,
            authority_epoch: 1,
            frozen_credit_v1: None,
        },
    }
}

async fn observe_objective_reply(
    payload: Option<AgentdPayload>,
    call: StartCall,
) -> anyhow::Result<Result<ObjectiveStartReplyV1, AgentdError>> {
    let temp_root = if cfg!(target_os = "macos") {
        PathBuf::from("/tmp")
    } else {
        std::env::temp_dir()
    };
    let temp = tempfile::Builder::new()
        .prefix("hctrl-")
        .tempdir_in(temp_root)?;
    let socket = temp.path().join("objective.ctl");
    let mut listener = ControlListener::bind(&socket).await?;
    let original = protocol_request();
    let expected = original.clone();
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000001")?;
    let response_agent = agent_id.clone();
    let mut server = tokio::spawn(async move {
        let stream = listener.accept().await?;
        #[cfg(windows)]
        let stream = stream.authenticate().await?;
        let (reader, mut writer) = tokio::io::split(stream);
        let mut reader = BufReader::new(reader);
        let mut bytes = Vec::new();
        reader.read_until(b'\n', &mut bytes).await?;
        let observed: AgentdRequest = serde_json::from_slice(&bytes)?;
        assert_eq!(observed.schema_version, AGENTD_CONTROL_SCHEMA_VERSION);
        assert_eq!(observed.request_id, 1);
        assert_eq!(observed.spawn_generation, 1);
        let crate::AgentdMethod::ObjectiveStart { request } = observed.method else {
            anyhow::bail!("typed entry did not send ObjectiveStart");
        };
        assert_eq!(request, expected);
        if let Some(payload) = payload {
            let response = AgentdResponse {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: observed.request_id,
                agent_id: response_agent,
                spawn_generation: observed.spawn_generation,
                current_generation: 1,
                payload,
            };
            let mut bytes = serde_json::to_vec(&response)?;
            bytes.push(b'\n');
            writer.write_all(&bytes).await?;
        }
        Ok::<_, anyhow::Error>(())
    });
    let client = AgentdClient::new(socket, agent_id, /*spawn_generation*/ 1)?;
    let result = tokio::time::timeout(Duration::from_secs(/*secs*/ 2), async {
        match call {
            StartCall::Immediate => client.objective_start_once(original).await,
            StartCall::Bounded => {
                client
                    .objective_start_once_until(
                        original,
                        Instant::now() + Duration::from_secs(/*secs*/ 2),
                    )
                    .await
            }
        }
    })
    .await;
    let result = match result {
        Ok(result) => result,
        Err(_) => {
            server.abort();
            let _cancelled = server.await;
            anyhow::bail!("typed ObjectiveStart fixture did not terminate");
        }
    };
    match tokio::time::timeout(Duration::from_secs(/*secs*/ 2), &mut server).await {
        Ok(completion) => completion??,
        Err(_) => {
            server.abort();
            let _cancelled = server.await;
            anyhow::bail!("typed ObjectiveStart peer did not terminate");
        }
    }
    Ok(result)
}

#[tokio::test]
async fn typed_objective_entries_preserve_complete_admission_and_conflict() -> anyhow::Result<()> {
    let receipt = ObjectiveRunAdmission {
        run_id: "protocol-only-run".into(),
        objective_digest: "objective".into(),
        hard_constraint_digest: "constraint".into(),
        publication_digest: "publication".into(),
        chain_digest: "chain".into(),
        disposition: "protocol-only-observation".into(),
        idempotent: false,
        frozen_credit_preview_v1: None,
    };
    for call in [StartCall::Immediate, StartCall::Bounded] {
        match observe_objective_reply(Some(AgentdPayload::ObjectiveRun(receipt.clone())), call)
            .await?
        {
            Ok(ObjectiveStartReplyV1::Completed(outcome)) => {
                assert_eq!(
                    outcome,
                    ObjectiveStartOutcome::Admitted {
                        receipt: receipt.clone()
                    }
                );
            }
            _ => anyhow::bail!("validated admission was not returned intact"),
        }
        let expected = ObjectiveStartOutcome::Conflict {
            run_id: "protocol-only-run".into(),
            conflict_digest: "original-conflict".into(),
        };
        match observe_objective_reply(
            Some(AgentdPayload::ObjectiveConflict {
                run_id: "protocol-only-run".into(),
                conflict_digest: "original-conflict".into(),
            }),
            call,
        )
        .await?
        {
            Ok(ObjectiveStartReplyV1::Completed(outcome)) => assert_eq!(outcome, expected),
            _ => anyhow::bail!("validated conflict was not returned intact"),
        }
    }
    Ok(())
}

#[tokio::test]
async fn typed_objective_entries_keep_lost_ack_distinct_from_rejection() -> anyhow::Result<()> {
    for call in [StartCall::Immediate, StartCall::Bounded] {
        match observe_objective_reply(None, call).await? {
            Ok(ObjectiveStartReplyV1::AcknowledgementLost(error)) => {
                assert!(error.to_string().contains("invalid bounded response frame"));
            }
            _ => anyhow::bail!("missing postwrite ACK lost its uncertainty"),
        }
        match observe_objective_reply(
            Some(AgentdPayload::Error {
                code: "request_rejected".into(),
                message: "original rejection".into(),
            }),
            call,
        )
        .await?
        {
            Err(AgentdError::Protocol(message)) => {
                assert_eq!(
                    message,
                    "agentd rejected request (request_rejected): original rejection"
                );
            }
            _ => anyhow::bail!("explicit rejection became a lost ACK or completion"),
        }
    }
    Ok(())
}

#[tokio::test]
async fn cancelling_typed_objective_closes_transport_without_another_request() -> anyhow::Result<()>
{
    let temp_root = if cfg!(target_os = "macos") {
        PathBuf::from("/tmp")
    } else {
        std::env::temp_dir()
    };
    let temp = tempfile::Builder::new()
        .prefix("hctrl-")
        .tempdir_in(temp_root)?;
    let socket = temp.path().join("cancel.ctl");
    let mut listener = ControlListener::bind(&socket).await?;
    let request = protocol_request();
    let expected = request.clone();
    let (sent, received) = tokio::sync::oneshot::channel();
    let mut server = tokio::spawn(async move {
        let stream = listener.accept().await?;
        #[cfg(windows)]
        let stream = stream.authenticate().await?;
        let mut reader = BufReader::new(stream);
        let mut bytes = Vec::new();
        reader.read_until(b'\n', &mut bytes).await?;
        let frame: AgentdRequest = serde_json::from_slice(&bytes)?;
        assert_eq!(frame.request_id, 1);
        let crate::AgentdMethod::ObjectiveStart { request } = frame.method else {
            anyhow::bail!("cancelled typed entry did not send ObjectiveStart");
        };
        assert_eq!(request, expected);
        sent.send(())
            .map_err(|_| anyhow::anyhow!("request observation lost"))?;
        bytes.clear();
        assert_eq!(reader.read_until(b'\n', &mut bytes).await?, 0);
        // The peer still owns the original decoded request after the caller
        // cancels its wait. No second frame or fabricated completion is sent.
        assert_eq!(request, expected);
        Ok::<_, anyhow::Error>(())
    });
    let client = AgentdClient::new(
        socket,
        AgentId::parse("00000000-0000-4000-8000-000000000001")?,
        /*spawn_generation*/ 1,
    )?;
    let end = Instant::now() + Duration::from_secs(/*secs*/ 2);
    let mut call = Box::pin(client.objective_start_once_until(request, end));
    let observed = tokio::select! {
        result = tokio::time::timeout(Duration::from_secs(/*secs*/ 2), received) => {
            result.map_err(anyhow::Error::from).and_then(|value| value.map_err(anyhow::Error::from))
        }
        _ = &mut call => Err(anyhow::anyhow!("typed call completed before cancellation")),
    };
    drop(call);
    if let Err(error) = observed {
        server.abort();
        let _cancelled = server.await;
        return Err(error);
    }
    match tokio::time::timeout(Duration::from_secs(/*secs*/ 2), &mut server).await {
        Ok(completion) => completion??,
        Err(_) => {
            server.abort();
            let _cancelled = server.await;
            anyhow::bail!("cancelled ObjectiveStart did not close its original stream");
        }
    }
    Ok(())
}
