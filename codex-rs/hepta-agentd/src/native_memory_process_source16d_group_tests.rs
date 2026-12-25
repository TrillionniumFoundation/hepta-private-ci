use super::GroupCustody;
use std::os::unix::process::CommandExt;
use std::process::Command;
use std::process::Stdio;

#[test]
fn consumed_wait_identity_disables_all_later_group_signals() {
    let temp = tempfile::tempdir().expect("private group custody directory");
    let cancellation = tokio_util::sync::CancellationToken::new();
    let mut owner = GroupCustody::reserve(&cancellation, temp.path()).expect("reserved custody");
    let mut command = Command::new("python3");
    command
        .args(["-I", "-B", "-c", "import time; time.sleep(30)"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .process_group(0);
    owner.spawn(&mut command).expect("actual owned child");
    let child = owner.inner.child.as_mut().expect("retained child handle");
    child.kill().expect("stop actual fixture child");
    child
        .wait()
        .expect("deliberately consume the wait identity");
    assert!(owner.stop_group().is_err());
    assert!(
        !owner.attempted,
        "no signal may use the consumed numeric identity"
    );
    assert!(owner.inner.wait_failed);
    assert!(cancellation.is_cancelled());
    assert!(owner.poll_exit().is_err());
    assert!(!owner.attempted);
    let cleanup = owner.finish();
    assert!(
        cleanup.pending,
        "uncertain custody is never certified as clean"
    );
    assert!(cleanup.status.is_none());
}
