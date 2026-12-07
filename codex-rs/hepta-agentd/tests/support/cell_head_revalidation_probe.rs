//! Observation only: each clock request calls the original clock exactly once.
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use serde::Serialize;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::time::Instant;

static START: OnceLock<Instant> = OnceLock::new();
static EVENTS: OnceLock<Mutex<Vec<Event>>> = OnceLock::new();
#[derive(Clone, Serialize)]
struct Event {
    kind: &'static str,
    label: String,
    start_ns: u64,
    duration_ns: u64,
    success: bool,
}
#[derive(Clone, Copy, Debug, Serialize)]
pub enum ClockRevalidation {
    FullRecords,
    ClockBytes,
}
pub static REVALIDATION: OnceLock<ClockRevalidation> = OnceLock::new();
pub fn init() -> super::TestResult {
    let profile = match std::env::var("HEPTA_CLOCK_REVALIDATION_PROFILE")?.as_str() {
        "full-records" => ClockRevalidation::FullRecords,
        "clock-bytes" => ClockRevalidation::ClockBytes,
        _ => return Err("unknown explicit clock revalidation profile".into()),
    };
    REVALIDATION
        .set(profile)
        .map_err(|_| "clock profile already frozen")?;
    START.get_or_init(Instant::now);
    EVENTS.get_or_init(|| Mutex::new(Vec::new()));
    Ok(())
}
pub fn record(kind: &'static str, label: &str, started: Instant, success: bool) {
    let elapsed = started.elapsed().as_nanos() as u64;
    push(kind, label, started, elapsed, success);
}
fn push(kind: &'static str, label: &str, started: Instant, nanos: u64, success: bool) {
    let origin = *START.get().expect("probe initialized before actual work");
    let event = Event {
        kind,
        label: label.into(),
        start_ns: started.duration_since(origin).as_nanos() as u64,
        duration_ns: nanos,
        success,
    };
    EVENTS
        .get()
        .expect("probe initialized")
        .lock()
        .expect("probe trace mutex")
        .push(event);
}
pub fn span(label: &str, started: Instant, nanos: u128) {
    push("phase", label, started, nanos as u64, /*success*/ true);
}
pub struct ObservedClock {
    label: String,
    original: Arc<dyn AuthorityClock>,
}
impl ObservedClock {
    pub fn new(root: &Path, original: Arc<dyn AuthorityClock>) -> Self {
        Self {
            label: root.display().to_string(),
            original,
        }
    }
}
impl AuthorityClock for ObservedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        let started = Instant::now();
        let value = self.original.now_unix_ms();
        record("clock", &self.label, started, value.is_ok());
        value
    }
}
pub fn seal(root: &Path, result: &str) -> super::TestResult {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;
    let events = EVENTS
        .get()
        .expect("probe initialized")
        .lock()
        .expect("probe trace mutex")
        .clone();
    let value = serde_json::json!({
        "purpose":"actual original-clock and fixture-I/O observation only",
        "original_clock_called_once_per_request":true,
        "clock_backend":"unchanged HostAnchoredAuthorityClockV1; explicit u64 frontier validation mode",
        "clock_revalidation":REVALIDATION.get().ok_or("clock profile absent")?,
        "production_modified":true,"deadline_or_durability_relaxed":false,
        "includes_observer_overhead":true,"result":result,"events":events,
        "phase_is_nested_not_additive":true,
        "clock_construction_initial_sample_not_wrapped":true,
        "trace_seal_outside_measured_owner_phases":true
    });
    let mut f = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(/*mode*/ 0o600)
        .open(root.join("cost-trace.json"))?;
    f.write_all(&serde_json::to_vec_pretty(&value)?)?;
    f.sync_all()?;
    std::fs::File::open(root)?.sync_all()?;
    Ok(())
}
