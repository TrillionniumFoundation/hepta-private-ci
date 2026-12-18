use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::ProcessCustody;
use super::Slot;

#[test]
fn unconfirmed_child_custody_closes_owner_and_reaps_without_reopening()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let cancellation = tokio_util::sync::CancellationToken::new();
    let table = std::sync::Mutex::new(Vec::new());
    let mut custody = ProcessCustody::from_table(&table, &cancellation, temp.path())?;
    let index = custody
        .slot
        .ok_or_else(|| std::io::Error::other("reserved custody slot is missing"))?;
    let mut command = Command::new("python3");
    command
        .args(["-I", "-B", "-c", "import time; time.sleep(30)"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    let pid = custody.spawn(&mut command)?;
    // The direct child is actually live at this observation. finish sends kill
    // but does not label the unobserved exit as reaped or discard its handle.
    let cleanup = custody.finish();
    assert!(cleanup.pending);
    assert!(cleanup.status.is_none());
    assert!(cancellation.is_cancelled());
    {
        let slots = table
            .lock()
            .map_err(|_| std::io::Error::other("test custody table is poisoned"))?;
        let Slot::Retained(retained) = &slots[index] else {
            panic!("actual child handle must remain in its reserved slot");
        };
        assert_eq!(retained.pid, Some(pid));
        assert_eq!(retained.child.id(), pid);
        assert_eq!(retained.receipt_directory, temp.path());
    }
    drop(custody);
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 3);
    while !temp.path().join("cleanup.json").exists() && Instant::now() < deadline {
        drop(ProcessCustody::from_table(
            &table,
            &tokio_util::sync::CancellationToken::new(),
            temp.path(),
        )?);
        std::thread::yield_now();
    }
    let reaped: serde_json::Value =
        serde_json::from_slice(&std::fs::read(temp.path().join("cleanup.json"))?)?;
    assert_eq!(
        reaped,
        serde_json::json!({
            "pid": pid,
            "exit_code": 1,
            "cleanup_pending": false,
            "reaped_after_retention": true,
            "owner_reopened": false,
        }),
    );
    assert!(cancellation.is_cancelled());
    Ok(())
}
