//! Real local sockets test the new one-shot client boundary, not Memory storage.
use pretty_assertions::assert_eq;
use std::time::Duration;

use anyhow::Context;
use codex_hepta_agent_protocol::MAX_DEV_NATIVE_RECORD_JSON_STRING_BYTES;
use codex_hepta_contracts::AgentId;
use serde_json::json;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::net::UnixListener;
use tokio::time::timeout;

use super::AgentdClient;
use crate::AgentdError;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AgentdResponse;
use crate::dev_native_record_diagnostics::DevNativeRecordStage;

fn identity() -> anyhow::Result<AgentId> {
    Ok(AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cda")?)
}

fn fixture() -> anyhow::Result<(tempfile::TempDir, UnixListener, AgentdClient)> {
    let directory = tempfile::tempdir()?;
    let socket = directory.path().canonicalize()?.join("record.sock");
    let listener = UnixListener::bind(&socket)?;
    let client = AgentdClient::new(socket, identity()?, /*spawn_generation*/ 1)?;
    assert_eq!(client.timeout, Duration::from_secs(2));
    Ok((directory, listener, client))
}

async fn accept(
    listener: &UnixListener,
) -> anyhow::Result<(AgentdRequest, tokio::net::unix::OwnedWriteHalf)> {
    let (stream, _) = timeout(Duration::from_secs(2), listener.accept()).await??;
    let (reader, writer) = stream.into_split();
    let mut reader = BufReader::new(reader).take(crate::MAX_CONTROL_FRAME_BYTES + 1);
    let mut raw = Vec::new();
    reader.read_until(b'\n', &mut raw).await?;
    anyhow::ensure!(
        raw.len() as u64 <= crate::MAX_CONTROL_FRAME_BYTES && raw.ends_with(b"\n"),
        "actual request frame differs"
    );
    let request: AgentdRequest = serde_json::from_slice(&raw)?;
    assert_eq!(request.spawn_generation, 1);
    assert!(matches!(&request.method,
        AgentdMethod::DevNativeRecordRemember { record_json } if record_json == "synthetic record"));
    Ok((request, writer))
}

async fn no_second_connection(listener: &UnixListener) -> anyhow::Result<()> {
    anyhow::ensure!(
        timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_err(),
        "client retried an unresolved write"
    );
    Ok(())
}

#[tokio::test]
async fn dev_record_client_requires_current_generation_and_exact_payload() -> anyhow::Result<()> {
    let safe_stage = DevNativeRecordStage::MemoryCall.public_stage_message();
    let safe_wire_message = AgentdError::Protocol(safe_stage.to_string()).to_string();
    for (spawn_generation, current_generation, payload, accepted, expected_stage) in [
        (
            1,
            2,
            AgentdPayload::DevNativeRecordStored {
                record: json!({"synthetic": true}),
            },
            true,
            None,
        ),
        (
            1,
            0,
            AgentdPayload::DevNativeRecordStored {
                record: json!({"synthetic": true}),
            },
            false,
            None,
        ),
        (
            1,
            1,
            AgentdPayload::DevNativeRecordStored {
                record: json!({"synthetic": true}),
            },
            false,
            None,
        ),
        (
            1,
            3,
            AgentdPayload::DevNativeRecordStored {
                record: json!({"synthetic": true}),
            },
            false,
            None,
        ),
        (
            1,
            u64::MAX,
            AgentdPayload::DevNativeRecordStored {
                record: json!({"synthetic": true}),
            },
            false,
            None,
        ),
        (
            2,
            2,
            AgentdPayload::DevNativeRecordStored {
                record: json!({"synthetic": true}),
            },
            false,
            None,
        ),
        (
            1,
            1,
            AgentdPayload::Error {
                code: "denied".to_string(),
                message: "private fixture body must not leak".to_string(),
            },
            false,
            None,
        ),
        (
            1,
            1,
            AgentdPayload::Error {
                code: "request_rejected".to_string(),
                message: safe_wire_message.clone(),
            },
            false,
            Some(safe_stage),
        ),
        (
            1,
            2,
            AgentdPayload::Error {
                code: "request_rejected".to_string(),
                message: safe_wire_message.clone(),
            },
            false,
            Some(safe_stage),
        ),
        (
            2,
            1,
            AgentdPayload::Error {
                code: "request_rejected".to_string(),
                message: safe_wire_message.clone(),
            },
            false,
            None,
        ),
        (
            1,
            1,
            AgentdPayload::Error {
                code: "denied".to_string(),
                message: safe_wire_message.clone(),
            },
            false,
            None,
        ),
        (
            1,
            1,
            AgentdPayload::Error {
                code: "request_rejected".to_string(),
                message: format!("{safe_wire_message}: private fixture body must not leak"),
            },
            false,
            None,
        ),
        (
            1,
            1,
            AgentdPayload::Error {
                code: "request_rejected".to_string(),
                message: safe_stage.to_string(),
            },
            false,
            None,
        ),
    ] {
        let (_directory, listener, client) = fixture()?;
        let server = tokio::spawn(async move {
            let (request, mut writer) = accept(&listener).await?;
            let response = AgentdResponse {
                schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: request.request_id,
                agent_id: identity()?,
                spawn_generation,
                current_generation,
                payload,
            };
            let mut bytes = serde_json::to_vec(&response)?;
            bytes.push(b'\n');
            writer.write_all(&bytes).await?;
            Ok::<_, anyhow::Error>(listener)
        });
        let result = client
            .remember_dev_native_record("synthetic record".to_string())
            .await;
        assert_eq!(result.is_ok(), accepted);
        if let Ok(record) = &result {
            assert_eq!(*record, json!({"synthetic": true}));
        }
        if let Err(error) = result {
            let message = error.to_string();
            assert!(!message.contains("private fixture body"));
            match expected_stage {
                Some(stage) => assert_eq!(message, format!("agentd protocol error: {stage}")),
                None => assert!(!message.contains("dev_native_record.stage.")),
            }
        }
        no_second_connection(&server.await??).await?;
    }
    Ok(())
}

#[tokio::test]
async fn dev_record_client_lost_reply_never_reconnects() -> anyhow::Result<()> {
    let (_directory, listener, client) = fixture()?;
    let server = tokio::spawn(async move {
        let (_request, writer) = accept(&listener).await?;
        drop(writer);
        Ok::<_, anyhow::Error>(listener)
    });
    let error = client
        .remember_dev_native_record("synthetic record".to_string())
        .await
        .err()
        .context("lost response was accepted")?;
    assert!(error.to_string().contains("invalid bounded response frame"));
    no_second_connection(&server.await??).await?;
    Ok(())
}

#[tokio::test]
async fn dev_record_client_encoded_bound_precedes_connection() -> anyhow::Result<()> {
    let (_directory, listener, client) = fixture()?;
    let record = "\0".repeat(10_000);
    assert!(record.len() < 65_536);
    assert!(serde_json::to_vec(&record)?.len() > MAX_DEV_NATIVE_RECORD_JSON_STRING_BYTES);
    let error = client
        .remember_dev_native_record(record)
        .await
        .err()
        .context("expanded record was accepted")?;
    assert!(error.to_string().contains("complete response frame"));
    no_second_connection(&listener).await?;
    let overflow_client = AgentdClient::new(client.socket_path.clone(), identity()?, u64::MAX)?;
    let error = overflow_client
        .remember_dev_native_record("synthetic record".to_string())
        .await
        .err()
        .context("overflowing Running generation was sent")?;
    assert!(error.to_string().contains("running generation overflow"));
    no_second_connection(&listener).await?;
    Ok(())
}

#[tokio::test]
async fn dev_record_client_rejects_oversized_response_without_retry() -> anyhow::Result<()> {
    let (_directory, listener, client) = fixture()?;
    let server = tokio::spawn(async move {
        let (request, mut writer) = accept(&listener).await?;
        let response = AgentdResponse {
            schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
            request_id: request.request_id,
            agent_id: identity()?,
            spawn_generation: 1,
            current_generation: 2,
            payload: AgentdPayload::DevNativeRecordStored {
                record: json!("x".repeat(65_536)),
            },
        };
        let mut bytes = serde_json::to_vec(&response)?;
        bytes.push(b'\n');
        assert!(bytes.len() as u64 > crate::MAX_CONTROL_FRAME_BYTES);
        if let Err(error) = writer.write_all(&bytes).await {
            anyhow::ensure!(
                matches!(
                    error.kind(),
                    std::io::ErrorKind::BrokenPipe | std::io::ErrorKind::ConnectionReset
                ),
                "unexpected response write error: {error}"
            );
        }
        Ok::<_, anyhow::Error>(listener)
    });
    assert!(
        client
            .remember_dev_native_record("synthetic record".to_string())
            .await
            .is_err()
    );
    no_second_connection(&server.await??).await?;
    Ok(())
}
