use std::process::Stdio;
use std::time::Duration;

use anyhow::Context;
use pretty_assertions::assert_eq;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::BufReader;
use tokio::process::ChildStdout;
use tokio::process::Command;
use tokio::time::timeout;

use super::StdioTransport;

const FIXTURE_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_MARKER_BYTES: u64 = 64;
const PROCESS_TREE: &str = r#"
exec 3<&0
trap 'printf "parent-term\n"; exit 0' TERM
/bin/sh -c 'trap "" TERM HUP; printf "descendant-ready\n"; IFS= read -r held' <&3 &
printf 'parent-ready\n'
wait
"#;

enum TerminationRequest {
    Explicit,
    LastHandleDrop,
}

struct ProcessGroupGuard(Option<u32>);

impl Drop for ProcessGroupGuard {
    fn drop(&mut self) {
        if let Some(process_group_id) = self.0 {
            let _ = codex_utils_pty::process_group::kill_process_group(process_group_id);
        }
    }
}

#[tokio::test]
async fn stdio_terminate_cleans_descendant_after_leader_exits() -> anyhow::Result<()> {
    assert_process_group_cleanup(TerminationRequest::Explicit).await
}

#[tokio::test]
async fn stdio_last_handle_drop_cleans_descendant_after_leader_exits() -> anyhow::Result<()> {
    assert_process_group_cleanup(TerminationRequest::LastHandleDrop).await
}

async fn assert_process_group_cleanup(request: TerminationRequest) -> anyhow::Result<()> {
    let mut command = Command::new("/bin/sh");
    command
        .args(["-c", PROCESS_TREE])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit())
        .process_group(/*pgroup*/ 0)
        .kill_on_drop(/*kill_on_drop*/ true);
    let mut child = command.spawn()?;
    let process_group_id = child.id().context("fixture child has no process ID")?;
    let mut group_guard = ProcessGroupGuard(Some(process_group_id));
    let stdin = child.stdin.take().context("fixture stdin is missing")?;
    let stdout = child.stdout.take().context("fixture stdout is missing")?;
    let mut output = BufReader::new(stdout);

    // Both processes acknowledge their signal handlers before termination.
    // The descendant explicitly inherits the held stdin instead of /dev/null.
    let mut ready = vec![
        read_marker(&mut output).await?,
        read_marker(&mut output).await?,
    ];
    ready.sort();
    assert_eq!(
        ready,
        vec!["descendant-ready\n".to_string(), "parent-ready\n".to_string()]
    );

    let transport = StdioTransport::spawn(child);
    let _retained_transport = match request {
        TerminationRequest::Explicit => {
            transport.terminate();
            Some(transport)
        }
        TerminationRequest::LastHandleDrop => {
            drop(transport);
            None
        }
    };

    // This marker proves the leader handled TERM; a grace-period SIGKILL
    // cannot produce it. Its child still ignores TERM and holds stdout open.
    assert_eq!(read_marker(&mut output).await?, "parent-term\n");
    let mut next_byte = [0_u8; 1];
    let bytes_read = timeout(FIXTURE_TIMEOUT, output.read(&mut next_byte))
        .await
        .context("stdio descendant kept stdout open after its leader exited")??;
    assert_eq!(bytes_read, 0);

    // Hold the input writer through EOF so closing stdin cannot rescue a
    // missing group kill. On any earlier failure, the guard kills this group.
    group_guard.0 = None;
    drop(stdin);
    Ok(())
}

async fn read_marker(output: &mut BufReader<ChildStdout>) -> anyhow::Result<String> {
    let mut marker = String::new();
    timeout(
        FIXTURE_TIMEOUT,
        output.take(MAX_MARKER_BYTES).read_line(&mut marker),
    )
    .await
    .context("stdio fixture did not acknowledge its current phase")??;
    assert!(marker.ends_with('\n'), "incomplete fixture marker: {marker:?}");
    Ok(marker)
}
