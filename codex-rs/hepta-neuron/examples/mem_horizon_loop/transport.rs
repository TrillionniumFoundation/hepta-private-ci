//! Linux-only bounded IPC. Unknown outcomes never acquire a second admission.

use super::Result;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::process::CommandExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::thread;
use std::time::Duration;
use std::time::Instant;

pub fn save(path: &Path, data: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(data)?;
    file.sync_all()?;
    File::open(path.parent().ok_or("parent directory")?)?.sync_all()?;
    Ok(())
}

pub fn save_json(path: &Path, value: &Value) -> Result<()> {
    let mut data = serde_json::to_vec_pretty(value)?;
    data.push(b'\n');
    save(path, &data)
}

pub struct Bridge {
    pub python: PathBuf,
    pub script: PathBuf,
    pub config: PathBuf,
}

struct OwnedChild {
    child: Child,
    root: PathBuf,
    reaped: bool,
}

impl Drop for OwnedChild {
    fn drop(&mut self) {
        if self.reaped {
            return;
        }
        // A file/parse error after spawn must not silently abandon a live task
        // process. Its unreaped PID cannot have been reused by another owner.
        let pid = self.child.id();
        let initial = self.child.try_wait();
        if matches!(initial, Ok(Some(_))) {
            self.reaped = true;
        }
        if matches!(initial, Ok(None)) {
            let _ = Command::new("/bin/kill")
                .args(["-KILL", "--", &format!("-{pid}")])
                .status();
            let started = Instant::now();
            while started.elapsed() < Duration::from_secs(2) {
                if matches!(self.child.try_wait(), Ok(Some(_))) {
                    self.reaped = true;
                    break;
                }
                thread::sleep(Duration::from_millis(10));
            }
        }
        let _ = save_json(
            &self.root.join("EARLY_ERROR_CLEANUP.json"),
            &json!({
            "leader_waited": self.reaped, "native_outcome_unknown": true,
            "automatic_retry": false, "group_completion_not_inferred": true}),
        );
    }
}

pub struct Deadline {
    start: Instant,
    budget: Duration,
    pub wire_ns: u64,
    pub epoch: Value,
}

pub fn map_deadline(sample_ns: u64, budget_ns: u64, elapsed_ns: u64) -> Result<u64> {
    let remaining = budget_ns
        .checked_sub(elapsed_ns)
        .filter(|n| *n > 0)
        .ok_or("deadline exhausted during clock probe")?;
    Ok(sample_ns
        .checked_add(remaining)
        .ok_or("deadline overflow")?)
}

impl Deadline {
    pub fn begin(bridge: &Bridge, root: &Path, budget_ns: u64) -> Result<Self> {
        if !(1_000_000_000..=120_000_000_000).contains(&budget_ns) {
            return Err("bounded host window required".into());
        }
        let start = Instant::now();
        let mut result = Self {
            start,
            budget: Duration::from_nanos(budget_ns),
            wire_ns: 0,
            epoch: Value::Null,
        };
        let sample = bridge.call("clock", &json!({}), root, &result)?;
        let elapsed = u64::try_from(start.elapsed().as_nanos())?;
        let epoch = json!({"kind": "CLOCK_MONOTONIC", "boot_id": fs::read_to_string("/proc/sys/kernel/random/boot_id")?.trim(),
            "time_namespace": fs::read_link("/proc/self/ns/time")?.to_string_lossy()});
        if sample["epoch"] != epoch {
            return Err("clock epoch mismatch".into());
        }
        // c1 + B - (t2-t0) <= C(t0)+B. Both terms are integer ns; there is
        // no floor-to-us elapsed or post-IPC renewal of the original Instant.
        result.wire_ns = map_deadline(
            sample["monotonic_ns"].as_u64().ok_or("clock sample")?,
            budget_ns,
            elapsed,
        )?;
        result.epoch = epoch;
        save_json(
            &root.join("DEADLINE.json"),
            &json!({"wire_ns": result.wire_ns,
            "epoch": result.epoch, "budget_ns": budget_ns, "elapsed_at_mapping_ns": elapsed,
            "sample_ns": sample["monotonic_ns"], "mapping": "c1+B-elapsed_at_t2"}),
        )?;
        result.check()?;
        Ok(result)
    }

    pub fn check(&self) -> Result<()> {
        if self.start.elapsed() >= self.budget {
            return Err("original host deadline expired".into());
        }
        Ok(())
    }

    pub fn expire_for_diagnostic(&self) {
        thread::sleep(self.budget.saturating_sub(self.start.elapsed()));
    }
}

fn active_group(group: u32) -> Result<Vec<String>> {
    let mut active = Vec::new();
    for entry in fs::read_dir("/proc")?.flatten() {
        let Ok(pid) = entry.file_name().to_string_lossy().parse::<u32>() else {
            continue;
        };
        let Ok(stat) = fs::read_to_string(entry.path().join("stat")) else {
            continue;
        };
        let Some((_, tail)) = stat.rsplit_once(") ") else {
            continue;
        };
        let fields: Vec<_> = tail.split_whitespace().collect();
        if fields.len() > 2 && fields[2].parse::<u32>()? == group && fields[0] != "Z" {
            active.push(format!("{pid}:{}", fields[0]));
        }
    }
    Ok(active)
}

impl Bridge {
    pub fn call(
        &self,
        mode: &str,
        request: &Value,
        root: &Path,
        deadline: &Deadline,
    ) -> Result<Value> {
        let started = Instant::now();
        deadline.check()?;
        fs::create_dir(root)?;
        let request_path = root.join("REQUEST.json");
        save_json(&request_path, request)?;
        let stdout = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(root.join("STDOUT.raw"))?;
        let stderr = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(root.join("STDERR.raw"))?;
        let child = Command::new(&self.python)
            .arg(&self.script)
            .arg(mode)
            .arg(&self.config)
            .arg(&request_path)
            .stdin(Stdio::null())
            .stdout(stdout.try_clone()?)
            .stderr(stderr.try_clone()?)
            .process_group(0)
            .spawn()?;
        let pid = child.id();
        let mut owned = OwnedChild {
            child,
            root: root.to_owned(),
            reaped: false,
        };
        save_json(
            &root.join("START.json"),
            &json!({"pid": pid, "process_group": pid,
            "mode": mode, "automatic_retry": false}),
        )?;
        let mut forced = None;
        let status = 'monitor: loop {
            if let Some(status) = owned.child.try_wait()? {
                break status;
            }
            if deadline.check().is_err()
                || stdout.metadata()?.len() > 32_768
                || stderr.metadata()?.len() > 32_768
            {
                forced = Some("deadline_or_output_limit; response outcome unknown");
                let killed = Command::new("/bin/kill")
                    .args(["-KILL", "--", &format!("-{pid}")])
                    .status()?;
                save_json(
                    &root.join("CANCEL.json"),
                    &json!({"signal_command_success": killed.success(),
                    "native_completion_not_inferred": true}),
                )?;
                if !killed.success() {
                    return Err("task child termination unconfirmed".into());
                }
                let wait_started = Instant::now();
                loop {
                    if let Some(status) = owned.child.try_wait()? {
                        break 'monitor status;
                    }
                    if wait_started.elapsed() > Duration::from_secs(2) {
                        return Err("task child termination remains unknown".into());
                    }
                    thread::sleep(Duration::from_millis(10));
                }
            } else {
                thread::sleep(Duration::from_millis(10));
                continue;
            }
        };
        owned.reaped = true;
        stdout.sync_all()?;
        stderr.sync_all()?;
        let active = active_group(pid)?;
        save_json(
            &root.join("TERMINATION.json"),
            &json!({"leader_status": status.to_string(),
            "leader_waited": true, "active_group_members": active, "forced": forced,
            "host_wall_ns": u64::try_from(started.elapsed().as_nanos())?,
            "native_completion_not_inferred": true}),
        )?;
        if forced.is_some() || !status.success() || !active.is_empty() {
            return Err("bridge stopped; retain original request and pending state".into());
        }
        if stdout.metadata()?.len() > 32_768 || stderr.metadata()?.len() > 32_768 {
            return Err("bounded IPC output exceeded".into());
        }
        deadline.check()?;
        Ok(serde_json::from_slice(&fs::read(root.join("STDOUT.raw"))?)?)
    }
}
