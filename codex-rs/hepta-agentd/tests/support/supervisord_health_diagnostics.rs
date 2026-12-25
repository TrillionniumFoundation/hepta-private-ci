use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::Path;
use std::time::Duration;

use codex_hepta_agentd::AgentdClient;
use codex_hepta_supervisor::SupervisordAgentStatus;

use super::AgentFixture;

const ENDPOINT_DIAGNOSTIC_TIMEOUT: Duration = Duration::from_secs(1);
const LOG_TAIL_BYTES: u64 = 32_768;

pub(super) async fn unhealthy_peer(
    peer: &AgentFixture,
    status: &SupervisordAgentStatus,
    stage: &str,
    log_path: &Path,
) -> String {
    let endpoint = match status.spawn_generation {
        Some(generation) => match AgentdClient::new(
            peer.layout.agentd_control_socket().to_path_buf(),
            peer.agent_id.clone(),
            generation,
        ) {
            Ok(client) => {
                match tokio::time::timeout(ENDPOINT_DIAGNOSTIC_TIMEOUT, client.health()).await {
                    Ok(Ok(health)) => format!(
                        "health={health:?}; snapshot_pid_matches={}",
                        status.process_id == Some(u64::from(health.process_id)),
                    ),
                    Ok(Err(error)) => format!("health_request_error={error:?}"),
                    Err(error) => format!("health_diagnostic_timeout={error:?}"),
                }
            }
            Err(error) => format!("health_client_error={error:?}"),
        },
        None => "snapshot_missing_spawn_generation".to_owned(),
    };
    let log = match log_tail(log_path) {
        Ok(log) => log,
        Err(error) => format!("log_read_error={error:?}"),
    };
    // A later endpoint success never rescues the original unhealthy snapshot.
    // This is failure-only observation, not another readiness wait or retry.
    format!(
        "peer {} is not healthy at {stage}; status={status:?}; direct_endpoint={endpoint}; supervisord_log_tail={log}",
        peer.agent_id,
    )
}

pub(super) fn log_tail(path: &Path) -> io::Result<String> {
    let mut file = File::open(path)?;
    let observed_length = file.metadata()?.len();
    let offset = observed_length.saturating_sub(LOG_TAIL_BYTES);
    file.seek(SeekFrom::Start(offset))?;
    let mut bytes = Vec::new();
    file.take(LOG_TAIL_BYTES).read_to_end(&mut bytes)?;
    Ok(format!(
        "observed_length={observed_length}; offset={offset}; bytes={}; text={}",
        bytes.len(),
        String::from_utf8_lossy(&bytes),
    ))
}
