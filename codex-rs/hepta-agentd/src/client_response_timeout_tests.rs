//! Exercise real delayed control responses. Extending waiting never dispatches
//! a retry, changes request bytes, or accepts another request/agent identity.

use super::*;
use tokio::net::UnixListener;

#[tokio::test]
async fn bounded_response_wait_preserves_default_timeout_and_original_request_identity() {
    let temp = tempfile::tempdir().unwrap();
    let agent = AgentId::parse("00000000-0000-4000-8000-000000000763").unwrap();
    for (label, wait, expected) in [
        ("default", None, "outcome unknown"),
        ("longer", Some(Duration::from_secs(3)), "delayed terminal"),
    ] {
        let path = temp.path().join(label);
        let listener = UnixListener::bind(&path).unwrap();
        let owner = agent.clone();
        let server = tokio::spawn(async move {
            let (stream, _) = listener.accept().await.unwrap();
            let (reader, mut writer) = tokio::io::split(stream);
            let mut bytes = Vec::new();
            BufReader::new(reader)
                .read_until(b'\n', &mut bytes)
                .await
                .unwrap();
            let request: AgentdRequest = serde_json::from_slice(&bytes).unwrap();
            tokio::time::sleep(Duration::from_millis(2200)).await;
            let response = AgentdResponse {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: request.request_id,
                agent_id: owner,
                spawn_generation: request.spawn_generation,
                current_generation: request.spawn_generation,
                payload: AgentdPayload::Error {
                    code: "development-delay".into(),
                    message: "delayed terminal".into(),
                },
            };
            let mut reply = serde_json::to_vec(&response).unwrap();
            reply.push(b'\n');
            let _ = writer.write_all(&reply).await;
            assert!(
                tokio::time::timeout(Duration::from_millis(100), listener.accept())
                    .await
                    .is_err()
            );
            request
        });
        let client = AgentdClient::new(path, agent.clone(), 1).unwrap();
        let client = match wait {
            Some(wait) => client.with_response_timeout(wait).unwrap(),
            None => client,
        };
        let error = client.capabilities().await.unwrap_err().to_string();
        assert!(error.contains(expected), "{error}");
        let original = server.await.unwrap();
        assert_eq!((original.request_id, original.spawn_generation), (1, 1));
    }
    for invalid in [Duration::ZERO, Duration::from_secs(601)] {
        assert!(
            AgentdClient::new(temp.path().join("never-connected"), agent.clone(), 1)
                .unwrap()
                .with_response_timeout(invalid)
                .is_err()
        );
    }
}
