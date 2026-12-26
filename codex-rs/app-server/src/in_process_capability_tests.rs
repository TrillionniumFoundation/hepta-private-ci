use anyhow::Context;
use codex_app_server_protocol::ClientInfo;
use codex_app_server_protocol::InitializeCapabilities;
use codex_app_server_protocol::ProcessSpawnParams;
use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn process_spawn_requires_explicit_confirmation_shared_by_sender_clones()
-> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let params: ProcessSpawnParams = serde_json::from_value(serde_json::json!({
        "command": ["controlled-no-process-is-spawned"],
        "processHandle": "handshake",
        "cwd": directory.path(),
    }))?;
    for (response, confirmed) in [
        (serde_json::json!({}), false),
        (serde_json::json!({"processIndeterminate": false}), false),
        (serde_json::json!({"processIndeterminate": true}), true),
    ] {
        let (client_tx, mut client_rx) = mpsc::channel(/*buffer*/ 1);
        let client = InProcessClientSender {
            client_tx,
            process_indeterminate_enabled: Arc::default(),
        };
        let retained_sender = client.clone();
        let spawn_request = || ClientRequest::ProcessSpawn {
            request_id: RequestId::Integer(2),
            params: params.clone(),
        };
        let error = retained_sender
            .request(spawn_request())
            .await
            .err()
            .context("uninitialized process/spawn was accepted")?;
        assert_eq!(error.kind(), ErrorKind::Unsupported);
        assert!(matches!(
            client_rx.try_recv(),
            Err(mpsc::error::TryRecvError::Empty)
        ));

        let mut initialize = Box::pin(client.request(ClientRequest::Initialize {
            request_id: RequestId::Integer(1),
            params: InitializeParams {
                client_info: ClientInfo {
                    name: "process-confirmation".to_string(),
                    title: None,
                    version: "1".to_string(),
                },
                capabilities: Some(InitializeCapabilities {
                    experimental_api: true,
                    process_indeterminate: true,
                    ..Default::default()
                }),
            },
        }));
        assert!(futures::poll!(&mut initialize).is_pending());
        let InProcessClientMessage::Request {
            request,
            response_tx,
        } = client_rx.try_recv()?
        else {
            anyhow::bail!("initialize changed message kind");
        };
        assert!(matches!(*request, ClientRequest::Initialize { .. }));
        response_tx
            .send(Ok(response.clone()))
            .map_err(|_| anyhow::anyhow!("initialize receiver was dropped"))?;
        let observed = initialize
            .await?
            .map_err(|error| anyhow::anyhow!("initialize failed: {}", error.message))?;
        assert_eq!(observed, response);

        let mut spawn = Box::pin(retained_sender.request(spawn_request()));
        if confirmed {
            assert!(futures::poll!(&mut spawn).is_pending());
            let InProcessClientMessage::Request {
                request,
                response_tx,
            } = client_rx.try_recv()?
            else {
                anyhow::bail!("process/spawn changed message kind");
            };
            let ClientRequest::ProcessSpawn {
                request_id,
                params: forwarded,
            } = *request
            else {
                anyhow::bail!("process/spawn changed request kind");
            };
            assert_eq!(request_id, RequestId::Integer(2));
            assert_eq!(forwarded, params);
            response_tx
                .send(Ok(serde_json::json!({})))
                .map_err(|_| anyhow::anyhow!("process/spawn receiver was dropped"))?;
            let result = spawn
                .await?
                .map_err(|error| anyhow::anyhow!("process/spawn failed: {}", error.message))?;
            assert_eq!(result, serde_json::json!({}));
        } else {
            let error = spawn
                .await
                .err()
                .context("process/spawn without explicit confirmation was accepted")?;
            assert_eq!(error.kind(), ErrorKind::Unsupported);
        }
        assert!(matches!(
            client_rx.try_recv(),
            Err(mpsc::error::TryRecvError::Empty)
        ));
    }
    Ok(())
}
