//! Owned finite-control process groups. Drop also covers an earlier test panic.
use super::fixture::Case;
use super::fixture::write_retained;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::process::CommandExt;
use std::os::unix::process::ExitStatusExt;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

pub(super) struct OwnedChild {
    child: Option<Child>,
    directory: PathBuf,
    mode: String,
    collected: bool,
}
impl Drop for OwnedChild {
    fn drop(&mut self) {
        let Some(mut child) = self.child.take() else {
            return;
        };
        let pid = child.id();
        // Before collector receipt validation no try_wait/reap is allowed.
        // The unreaped group leader therefore still reserves this owned PID.
        let group = format!("-{pid}");
        let signal = if pid > 1 {
            Command::new("/bin/kill")
                .args(["-KILL", "--", &group])
                .output()
        } else {
            Err(std::io::Error::other(
                "refuse nonpositive/system process group",
            ))
        };
        let started = Instant::now();
        let outcome = loop {
            match child.try_wait() {
                Ok(Some(status)) => break format!("leader_status={status:?}"),
                Err(error) => break format!("leader_wait_error={error:?}"),
                Ok(None) if started.elapsed() >= Duration::from_secs(2) => {
                    break "leader_reap_unconfirmed".to_owned();
                }
                Ok(None) => std::thread::sleep(Duration::from_millis(10)),
            }
        };
        // A group signal is not a fabricated wait4 receipt for its descendants.
        let text = format!(
            "owned_group={pid}\nsignal_result={signal:?}\n{outcome}\nrust_wait4_verified=false\nall_descendants_reaped=false\n"
        );
        let path = self
            .directory
            .join(format!("{}-drop-cleanup.txt", self.mode));
        if let Ok(mut file) = OpenOptions::new().write(true).create_new(true).open(path) {
            let _ = file.write_all(text.as_bytes());
            let _ = file.sync_all();
        }
        for stream in ["stdout", "stderr"] {
            if let Ok(file) = OpenOptions::new()
                .write(true)
                .open(self.directory.join(format!("{}-{stream}.log", self.mode)))
            {
                let _ = file.sync_all();
            }
        }
    }
}

pub(super) fn spawn(case: &Case, mode: &str) -> OwnedChild {
    let exe = std::env::current_exe().expect("test executable");
    let filter = "product_runner::tests::original_result_controls::control_child";
    let collector = std::env::var_os("HEPTA_RECOVERY_CHILD_COLLECTOR");
    let collected = collector.is_some();
    let mut command = match collector {
        Some(collector) => {
            let python =
                std::env::var_os("HEPTA_RECOVERY_PYTHON").expect("declared collector interpreter");
            let mut command = Command::new(python);
            command
                .arg(collector)
                .arg("--receipt")
                .arg(case.file(&format!("{mode}-owned-process.json")))
                .arg("--parent-handoff")
                .arg("--")
                .arg(&exe);
            command
        }
        None => Command::new(&exe),
    };
    command
        .process_group(/*pgroup*/ 0)
        .args(["--exact", filter, "--ignored", "--nocapture"])
        .env("HEPTA_RECOVERY_CHILD_CASE", &case.path)
        .env("HEPTA_RECOVERY_CHILD_MODE", mode)
        .stdin(Stdio::piped());
    for (stream, is_stdout) in [("stdout", true), ("stderr", false)] {
        let file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(case.file(&format!("{mode}-{stream}.log")))
            .expect("fresh raw child output");
        if is_stdout {
            command.stdout(Stdio::from(file));
        } else {
            command.stderr(Stdio::from(file));
        }
    }
    write_retained(
        &case.file(&format!("{mode}-command.txt")),
        format!("{command:?}\n").as_bytes(),
    );
    let mut owned = OwnedChild {
        child: None,
        directory: case.path.clone(),
        mode: mode.to_owned(),
        collected,
    };
    owned.child = Some(command.spawn().expect("launch owned child group"));
    owned
}

fn read_wait4(case: &Case, mode: &str, pid: u32, expected: i32) {
    let path = case.file(&format!("{mode}-owned-process.wait4"));
    assert_eq!(fs::metadata(&path).expect("actual wait4 frame").len(), 108);
    let frame = fs::read(path).expect("single wait4-frame read");
    assert_eq!(frame.len(), 108);
    assert_eq!(&frame[..8], b"HPWAIT01");
    let unsigned =
        |offset: usize| u64::from_be_bytes(frame[offset..offset + 8].try_into().expect("field"));
    let signed =
        |offset: usize| i32::from_be_bytes(frame[offset..offset + 4].try_into().expect("field"));
    assert_eq!(unsigned(8), u64::from(pid));
    assert_eq!(unsigned(16), u64::from(pid));
    assert!(unsigned(24) > 1 && unsigned(24) != u64::from(pid));
    assert_eq!(unsigned(32), u64::from(pid));
    assert_eq!(ExitStatus::from_raw(signed(40)).code(), Some(expected));
    assert_eq!(signed(44), expected);
    assert!(unsigned(48) > 0);
    for offset in [56, 64] {
        let cpu = f64::from_bits(unsigned(offset));
        assert!(cpu.is_finite() && cpu >= 0.0, "actual finite wait4 usage");
    }
    assert_eq!(
        u32::from_be_bytes(frame[104..108].try_into().expect("complete flag")),
        1
    );
    let path = case.file(&format!("{mode}-owned-process.json"));
    assert!(fs::metadata(&path).expect("actual JSON receipt").len() <= 65_536);
    let receipt = fs::read(path).expect("single original receipt read");
    assert!(receipt.len() <= 65_536);
    assert_eq!(
        Digest32::of_bytes(&receipt).as_array().as_slice(),
        &frame[72..104]
    );
    write_retained(
        &case.file(&format!("{mode}-parent-verified-receipt.json")),
        &receipt,
    );
    write_retained(
        &case.file(&format!("{mode}-parent-verified-wait4.bin")),
        &frame,
    );
}

pub(super) fn finish(case: &Case, mode: &str, mut owned: OwnedChild, expected: i32) {
    let pid = owned.child.as_ref().expect("owned child").id();
    let started = Instant::now();
    let mut acknowledged = !owned.collected;
    let status = loop {
        if !acknowledged {
            if case.file(&format!("{mode}-owned-process.wait4")).exists() {
                // The typed wait4 record binds the same original JSON bytes,
                // actual PID/group, raw exit status, finite usage and completion.
                read_wait4(case, mode, pid, expected);
                owned
                    .child
                    .as_mut()
                    .expect("unreaped collector")
                    .stdin
                    .take()
                    .expect("private ACK pipe")
                    .write_all(b"R")
                    .expect("ACK verified wait4 receipt");
                acknowledged = true;
            }
        } else if let Some(status) = owned
            .child
            .as_mut()
            .expect("owned child")
            .try_wait()
            .expect("poll after verified receipt")
        {
            break status;
        }
        if started.elapsed() >= Duration::from_secs(30) {
            write_retained(&case.file(&format!("{mode}-parent-timeout.txt")),
                b"Parent deadline reached. No unverified helper termination or complete receipt is inferred; owned Drop requests whole-group cleanup.\n");
            panic!("owned child timeout; raw outputs and Drop cleanup retained");
        }
        std::thread::sleep(Duration::from_millis(10));
    };
    // try_wait reaped the leader only after the actual collected child receipt
    // was checked. Never send a later group signal through a recycled PID.
    owned.child.take();
    for stream in ["stdout", "stderr"] {
        OpenOptions::new()
            .write(true)
            .open(case.file(&format!("{mode}-{stream}.log")))
            .expect("retained output")
            .sync_all()
            .expect("sync raw output");
    }
    write_retained(
        &case.file(&format!("{mode}-status.txt")),
        format!(
            "pid={pid}\nstatus={status:?}\nwall={:?}\nwait4_verified={}\ntimed_out=false\n",
            started.elapsed(),
            owned.collected
        )
        .as_bytes(),
    );
    assert_eq!(status.code(), Some(expected), "child failure logs retained");
}
