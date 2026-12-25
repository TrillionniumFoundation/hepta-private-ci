//! Linux-only file and clock utilities. No native execution occurs here.
use super::Result;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemCreditClockV1;
use codex_hepta_neuron::CellMemCreditWindowV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;

pub fn read_bounded(path: &Path, limit: usize) -> Result<Vec<u8>> {
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW)
        .open(path)?;
    let before = file.metadata()?;
    if !before.is_file() || before.nlink() != 1 || before.len() > limit as u64 {
        return Err("bounded single-link regular original required".into());
    }
    let mut raw = Vec::new();
    (&file).take(limit as u64 + 1).read_to_end(&mut raw)?;
    let after = file.metadata()?;
    let identity = |m: &fs::Metadata| {
        (
            m.dev(),
            m.ino(),
            m.len(),
            m.mtime(),
            m.mtime_nsec(),
            m.ctime(),
            m.ctime_nsec(),
        )
    };
    if raw.len() as u64 != before.len() || identity(&before) != identity(&after) {
        return Err("original changed during read".into());
    }
    Ok(raw)
}

pub fn create_dir(path: &Path) -> Result<()> {
    fs::create_dir(path)?;
    File::open(path)?.sync_all()?;
    File::open(path.parent().ok_or("directory parent")?)?.sync_all()?;
    Ok(())
}
pub fn save(path: &Path, bytes: &[u8]) -> Result<()> {
    if bytes.len() > 2 * 1024 * 1024 {
        return Err("bounded retained artifact".into());
    }
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    File::open(path.parent().ok_or("artifact parent")?)?.sync_all()?;
    Ok(())
}
pub fn save_json(path: &Path, value: &Value) -> Result<()> {
    let mut raw = serde_json::to_vec_pretty(value)?;
    raw.push(b'\n');
    save(path, &raw)
}
pub fn field<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key]
        .as_str()
        .ok_or_else(|| format!("missing string {key}").into())
}
pub fn pinned(value: &Value, limit: usize) -> Result<Vec<u8>> {
    let raw = read_bounded(Path::new(field(value, "path")?), limit)?;
    if value["bytes"].as_u64() != Some(raw.len() as u64)
        || field(value, "sha256")? != Digest32::of_bytes(&raw).to_string()
    {
        return Err("frozen original identity differs".into());
    }
    Ok(raw)
}
pub fn epoch() -> Result<Value> {
    let boot = fs::read_to_string("/proc/sys/kernel/random/boot_id")?;
    if boot.trim().len() != 36 {
        return Err("boot identity".into());
    }
    Ok(json!({"kind":"CLOCK_MONOTONIC", "boot_id":boot.trim(),
        "time_namespace":fs::read_link("/proc/self/ns/time")?.to_string_lossy()}))
}
pub fn monotonic_ns() -> Result<u64> {
    let value = rustix::time::clock_gettime(rustix::time::ClockId::Monotonic);
    let seconds = u64::try_from(value.tv_sec)?;
    let nanos = u64::try_from(value.tv_nsec)?;
    if nanos >= 1_000_000_000 {
        return Err("monotonic subsecond field".into());
    }
    seconds
        .checked_mul(1_000_000_000)
        .and_then(|n| n.checked_add(nanos))
        .ok_or_else(|| "monotonic overflow".into())
}

#[derive(Clone)]
pub struct Clock {
    start: Instant,
    budget: Duration,
    pub deadline_ns: u64,
    pub epoch: Value,
    digest: Digest32,
    not_before_micros: u64,
}
impl Clock {
    pub fn begin(root: &Path, budget_ns: u64) -> Result<Self> {
        if budget_ns != 120_000_000_000 {
            return Err("fixed 120s episode budget".into());
        }
        // Instant precedes the external-clock sample; no later IPC renews it.
        let start = Instant::now();
        let sample = monotonic_ns()?;
        let clock_epoch = epoch()?;
        let elapsed = u64::try_from(start.elapsed().as_nanos())?;
        let remaining = budget_ns
            .checked_sub(elapsed)
            .filter(|v| *v > 0)
            .ok_or("budget exhausted at mapping")?;
        let deadline_ns = sample.checked_add(remaining).ok_or("deadline overflow")?;
        let digest = Digest32::of_bytes(&serde_json::to_vec(&clock_epoch)?);
        let clock = Self {
            start,
            budget: Duration::from_nanos(budget_ns),
            deadline_ns,
            epoch: clock_epoch,
            digest,
            not_before_micros: sample / 1000,
        };
        save_json(
            &root.join("CLOCK.json"),
            &json!({"epoch":clock.epoch,
            "epoch_digest":digest.to_string(), "sample_ns":sample,
            "elapsed_at_mapping_ns":elapsed, "deadline_ns":deadline_ns,
            "budget_ns":budget_ns, "mapping":"c1+B-(t2-t0)",
            "cleanup_tail_not_part_of_timely_success":true}),
        )?;
        clock.check()?;
        Ok(clock)
    }
    pub fn check(&self) -> Result<()> {
        if epoch()? != self.epoch
            || self.start.elapsed() >= self.budget
            || monotonic_ns()? >= self.deadline_ns
        {
            return Err("original clock/deadline expired".into());
        }
        Ok(())
    }
    pub fn window(&self) -> Result<CellMemCreditWindowV1> {
        // Floor the deadline, never floor remaining duration then extend it.
        Ok(CellMemCreditWindowV1::new(
            self.digest,
            self.not_before_micros,
            self.deadline_ns / 1000,
        )?)
    }
    pub fn now_micros(&self) -> Result<u64> {
        if epoch()? != self.epoch {
            return Err("clock epoch changed".into());
        }
        Ok(monotonic_ns()? / 1000)
    }
}
impl CellMemCreditClockV1 for Clock {
    fn epoch(&self) -> Digest32 {
        self.digest
    }
    fn now_micros(&mut self) -> std::result::Result<u64, CellExecutionError> {
        Clock::now_micros(self).map_err(|_| CellExecutionError::DeadlineExceeded)
    }
}

pub struct Config {
    pub path: PathBuf,
    pub digest: Digest32,
    pub value: Value,
}
impl Config {
    pub fn read(path: PathBuf, expected: Digest32) -> Result<Self> {
        let raw = read_bounded(&path, 65536)?;
        if Digest32::of_bytes(&raw) != expected {
            return Err("execution config pin".into());
        }
        let value: Value = serde_json::from_slice(&raw)?;
        if value["schema"] != "hepta.mem-credit.vertical-config.v1" {
            return Err("config schema".into());
        }
        let result = Self {
            path,
            digest: expected,
            value,
        };
        result.check()?;
        Ok(result)
    }
    pub fn check(&self) -> Result<()> {
        if Digest32::of_bytes(&read_bounded(&self.path, 65536)?) != self.digest {
            return Err("config changed".into());
        }
        for key in ["python", "bridge", "custody", "kill"] {
            pinned(&self.value[key], 64 * 1024 * 1024)?;
        }
        for kind in ["quarter", "trace", "memory"] {
            pinned(&self.value["libraries"][kind], 2 * 1024 * 1024)?;
            for source in self.value["source_sets"][kind]["files"]
                .as_array()
                .ok_or("source closure")?
            {
                pinned(source, 65536)?;
            }
        }
        Ok(())
    }
}
