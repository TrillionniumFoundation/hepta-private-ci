//! One original CLOCK_MONOTONIC deadline, never renewed at phase boundaries.
use super::contract::ClockInput;
use super::contract::MAX_ACTIVE_NS;
use super::contract::MAX_RSS;
use anyhow::Result;
use anyhow::anyhow;
use anyhow::ensure;
use serde::Serialize;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[derive(Clone, Debug, Serialize)]
pub struct Sample {
    pub monotonic_ns: u64,
    pub unix_ms: u64,
    pub process_cpu_ns: u64,
    pub resident_bytes: u64,
    pub process_peak_rss_bytes: u64,
}

#[derive(Clone)]
pub struct Clock {
    original: ClockInput,
    state: Arc<Mutex<State>>,
}
struct State {
    last_monotonic_ns: u64,
    last_unix_ms: u64,
    invalidated: Option<String>,
}
fn nanoseconds(id: rustix::time::ClockId) -> Result<u64> {
    let value = rustix::time::clock_gettime(id);
    let seconds = u64::try_from(value.tv_sec)?;
    let nanos = u64::try_from(value.tv_nsec)?;
    seconds
        .checked_mul(1_000_000_000)
        .and_then(|v| v.checked_add(nanos))
        .ok_or_else(|| anyhow!("clock arithmetic"))
}
fn memory() -> Result<(u64, u64)> {
    let text = std::fs::read_to_string("/proc/self/status")?;
    ensure!(text.len() <= 65_536, "process status bound");
    let read = |prefix: &str| -> Result<u64> {
        let row = text
            .lines()
            .find_map(|v| v.strip_prefix(prefix))
            .ok_or_else(|| anyhow!("missing process memory sample"))?;
        let mut fields = row.split_whitespace();
        let kib: u64 = fields
            .next()
            .ok_or_else(|| anyhow!("memory value"))?
            .parse()?;
        ensure!(
            fields.next() == Some("kB") && fields.next().is_none(),
            "memory units"
        );
        kib.checked_mul(1024)
            .ok_or_else(|| anyhow!("memory arithmetic"))
    };
    Ok((read("VmRSS:")?, read("VmHWM:")?))
}
impl Clock {
    pub fn bind(original: ClockInput) -> Result<Self> {
        ensure!(
            original.boot_id == std::fs::read_to_string("/proc/sys/kernel/random/boot_id")?.trim(),
            "original boot"
        );
        ensure!(
            original.time_namespace == std::fs::read_link("/proc/self/ns/time")?.to_string_lossy(),
            "original time namespace"
        );
        ensure!(
            (1..=MAX_ACTIVE_NS).contains(&original.remaining_unit_active_ns),
            "shared active budget"
        );
        let span = original
            .deadline_monotonic_ns
            .checked_sub(original.caller_monotonic_ns)
            .ok_or_else(|| anyhow!("reversed original deadline"))?;
        ensure!(
            span > 0 && span <= original.remaining_unit_active_ns,
            "deadline cannot renew unit budget"
        );
        let clock = Self {
            state: Arc::new(Mutex::new(State {
                last_monotonic_ns: original.caller_monotonic_ns,
                last_unix_ms: 0,
                invalidated: None,
            })),
            original,
        };
        clock.sample()?;
        Ok(clock)
    }
    pub fn sample(&self) -> Result<Sample> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| anyhow!("clock lock poisoned"))?;
        ensure!(
            state.invalidated.is_none(),
            "clock permanently invalidated: {:?}",
            state.invalidated
        );
        let result = (|| {
            let monotonic_ns = nanoseconds(rustix::time::ClockId::Monotonic)?;
            let unix_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
            ensure!(
                monotonic_ns >= state.last_monotonic_ns && unix_ms >= state.last_unix_ms,
                "clock moved backwards"
            );
            ensure!(
                monotonic_ns < self.original.deadline_monotonic_ns
                    && unix_ms < self.original.original_expires_unix_ms,
                "original deadline expired"
            );
            let (resident_bytes, process_peak_rss_bytes) = memory()?;
            ensure!(
                resident_bytes <= MAX_RSS && process_peak_rss_bytes <= MAX_RSS,
                "two GiB process RSS ceiling"
            );
            let result = Sample {
                monotonic_ns,
                unix_ms,
                process_cpu_ns: nanoseconds(rustix::time::ClockId::ProcessCPUTime)?,
                resident_bytes,
                process_peak_rss_bytes,
            };
            state.last_monotonic_ns = monotonic_ns;
            state.last_unix_ms = unix_ms;
            Ok(result)
        })();
        if let Err(error) = &result {
            state.invalidated = Some(format!("{error:#}"));
        }
        result
    }
    /// Diagnostics after expiry keep actual cost samples; they cannot reopen use.
    pub fn terminal_sample(&self) -> Result<Sample> {
        let (resident_bytes, process_peak_rss_bytes) = memory()?;
        Ok(Sample {
            monotonic_ns: nanoseconds(rustix::time::ClockId::Monotonic)?,
            unix_ms: u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?,
            process_cpu_ns: nanoseconds(rustix::time::ClockId::ProcessCPUTime)?,
            resident_bytes,
            process_peak_rss_bytes,
        })
    }
    pub fn remaining_micros(&self) -> Result<u64> {
        let now = self.sample()?;
        Ok((self.original.deadline_monotonic_ns - now.monotonic_ns) / 1000)
    }
    pub fn deadline_micros(&self) -> u64 {
        self.original.deadline_monotonic_ns / 1000
    }
    pub fn expiry_ms(&self) -> u64 {
        self.original.original_expires_unix_ms
    }
    pub fn input(&self) -> &ClockInput {
        &self.original
    }
    pub fn millisecond_reader(&self) -> Box<dyn FnMut() -> u64 + Send> {
        let clock = self.clone();
        Box::new(move || clock.sample().map(|v| v.unix_ms).unwrap_or(u64::MAX))
    }
    pub fn microsecond_reader(&self) -> Box<dyn FnMut() -> u64 + Send> {
        let clock = self.clone();
        Box::new(move || {
            clock
                .sample()
                .map(|v| v.monotonic_ns / 1000)
                .unwrap_or(u64::MAX)
        })
    }
}
