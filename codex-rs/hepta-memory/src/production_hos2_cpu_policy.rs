//! CPU admission whose effects are closed over fixed ReadUsage and value operations.
//! Neither this state nor its clock accepts a caller-supplied function.

use crate::HOS2_CPU_PERIOD_NS;
use crate::Hos2CpuUsage;
use crate::Hos2CpuUsageReader;
use crate::Hos2InstallBudgetV1;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::MutexGuard;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

const CPU_POLICY_MAX_AGE_NS: u64 = 2_000_000_000;

/// Closed clock selection. Scripted atomic data is explicitly a fixture and
/// cannot establish native or trusted-clock qualification.
#[derive(Clone)]
pub struct Hos2CpuPolicyClock(ClockSource);

#[derive(Clone)]
enum ClockSource {
    Boottime,
    Scripted(Arc<AtomicU64>),
}

impl Hos2CpuPolicyClock {
    pub fn boottime() -> Self {
        Self(ClockSource::Boottime)
    }
    pub fn scripted_fixture(value: Arc<AtomicU64>) -> Self {
        Self(ClockSource::Scripted(value))
    }
    pub fn read(&self) -> Result<u64, String> {
        match &self.0 {
            ClockSource::Boottime => {
                let mut value = libc::timespec {
                    tv_sec: 0,
                    tv_nsec: 0,
                };
                // SAFETY: value is initialized and writable for this synchronous
                // OS call. This path invokes no embedding-supplied callback.
                if unsafe { libc::clock_gettime(libc::CLOCK_BOOTTIME, &mut value) } != 0 {
                    return Err(format!(
                        "CLOCK_BOOTTIME observation failed: {}",
                        std::io::Error::last_os_error()
                    ));
                }
                let seconds = u64::try_from(value.tv_sec)
                    .map_err(|_| "CLOCK_BOOTTIME seconds are negative".to_string())?;
                let nanos = u64::try_from(value.tv_nsec)
                    .map_err(|_| "CLOCK_BOOTTIME nanoseconds are negative".to_string())?;
                if nanos >= 1_000_000_000 {
                    return Err("CLOCK_BOOTTIME nanoseconds are out of range".to_string());
                }
                seconds
                    .checked_mul(1_000_000_000)
                    .and_then(|s| s.checked_add(nanos))
                    .ok_or_else(|| "CLOCK_BOOTTIME observation overflowed".to_string())
            }
            ClockSource::Scripted(value) => match value.load(Ordering::SeqCst) {
                u64::MAX => Err("explicit fixture clock unavailable".to_string()),
                now => Ok(now),
            },
        }
    }
}

#[derive(Debug, Eq, PartialEq, thiserror::Error)]
pub enum Hos2CpuPolicyError {
    #[error("invalid CPU policy envelope or native observation")]
    Invalid,
    #[error("CPU observation is stale, future-dated or regressed")]
    Stale,
    #[error("CPU observation belongs to a different native lifetime")]
    IdentityChanged,
    #[error("CPU event loss requires independent reconciliation")]
    EventLoss,
    #[error("CPU policy tick is inside the one-second sampling interval")]
    RateLimited,
    #[error("the actual wait reason is unavailable")]
    UnknownDemand,
    #[error("the native revision or proposed budget changed")]
    Conflict,
    #[error("another CPU policy proposal is retained or its consumer is busy")]
    Busy,
    #[error("original native observation or request refused: {0}")]
    Native(String),
}

/// Value-only copy of a valid original proposal. Private fields prevent an
/// invalid timestamp envelope from reaching subtraction in revalidation.
pub struct Hos2CpuPolicySnapshot {
    observed: Hos2CpuUsage,
    demand_sample_boottime_ns: u64,
    proposed_at_ns: u64,
    cap_ns: u64,
    maximum_cap_ns: u64,
}

impl Hos2CpuPolicySnapshot {
    pub fn new(
        observed: Hos2CpuUsage,
        demand_sample_boottime_ns: u64,
        proposed_at_ns: u64,
        cap_ns: u64,
        maximum_cap_ns: u64,
    ) -> Result<Self, Hos2CpuPolicyError> {
        validate_usage(&observed, proposed_at_ns)?;
        if demand_sample_boottime_ns > proposed_at_ns
            || proposed_at_ns - demand_sample_boottime_ns > CPU_POLICY_MAX_AGE_NS
        {
            return Err(Hos2CpuPolicyError::Stale);
        }
        if !(10..=HOS2_CPU_PERIOD_NS).contains(&maximum_cap_ns)
            || cap_ns > maximum_cap_ns
            || observed.active_cap_ns > maximum_cap_ns
            || observed.active_cap_ns.abs_diff(cap_ns) > maximum_cap_ns / 10
        {
            return Err(Hos2CpuPolicyError::Invalid);
        }
        Ok(Self {
            observed,
            demand_sample_boottime_ns,
            proposed_at_ns,
            cap_ns,
            maximum_cap_ns,
        })
    }
    pub fn revalidate(
        &self,
        current: &Hos2CpuUsage,
        now_boottime_ns: u64,
    ) -> Result<(), Hos2CpuPolicyError> {
        validate_usage(current, now_boottime_ns)?;
        same_lifetime(&self.observed, current)?;
        if now_boottime_ns < self.proposed_at_ns
            || now_boottime_ns - self.observed.sample_boottime_ns > CPU_POLICY_MAX_AGE_NS
            || now_boottime_ns - self.demand_sample_boottime_ns > CPU_POLICY_MAX_AGE_NS
            || current.sample_boottime_ns < self.observed.sample_boottime_ns
            || current.cumulative_cpu_ns < self.observed.cumulative_cpu_ns
            || current.event_sequence < self.observed.event_sequence
        {
            return Err(Hos2CpuPolicyError::Stale);
        }
        if current.revision != self.observed.revision
            || current.active_cap_ns != self.observed.active_cap_ns
            || self.cap_ns > self.maximum_cap_ns
            || current.active_cap_ns.abs_diff(self.cap_ns) > self.maximum_cap_ns / 10
        {
            return Err(Hos2CpuPolicyError::Conflict);
        }
        Ok(())
    }
}

fn same_lifetime(left: &Hos2CpuUsage, right: &Hos2CpuUsage) -> Result<(), Hos2CpuPolicyError> {
    if left.boot_id != right.boot_id || left.observer_space_id != right.observer_space_id {
        return Err(Hos2CpuPolicyError::IdentityChanged);
    }
    Ok(())
}

fn validate_usage(value: &Hos2CpuUsage, now: u64) -> Result<(), Hos2CpuPolicyError> {
    if value.sample_boottime_ns > now || now - value.sample_boottime_ns > CPU_POLICY_MAX_AGE_NS {
        return Err(Hos2CpuPolicyError::Stale);
    }
    if value.dropped_events != 0 {
        return Err(Hos2CpuPolicyError::EventLoss);
    }
    let window = value.sample_boottime_ns - value.sample_boottime_ns % HOS2_CPU_PERIOD_NS;
    let elapsed = value.sample_boottime_ns - window;
    if value.boot_id == [0; 16]
        || value.observer_space_id == [0; 16]
        || value.revision == 0
        || value.active_period_ns != HOS2_CPU_PERIOD_NS
        || value.window_start_ns != window
        || value.window_consumed_ns > elapsed
        || value.window_consumed_ns > value.cumulative_cpu_ns
        || value.cumulative_cpu_ns > value.sample_boottime_ns
        || value.cumulative_cpu_ns - value.window_consumed_ns > window
        || value.active_cap_ns > HOS2_CPU_PERIOD_NS
    {
        return Err(Hos2CpuPolicyError::Invalid);
    }
    Ok(())
}

struct Pending {
    snapshot: Hos2CpuPolicySnapshot,
    request: Hos2InstallBudgetV1,
}

/// Only this concrete admission qualifies for a non-entry refusal. Its entire
/// execution is fixed readonly I/O, atomics, a mutex, and pure value checks.
pub struct Hos2CpuPolicyAdmission {
    reader: Hos2CpuUsageReader,
    clock: Hos2CpuPolicyClock,
    pending: Mutex<Option<Pending>>,
    lost_events: AtomicBool,
}

pub struct Hos2CpuPolicyReservation<'a> {
    pending: MutexGuard<'a, Option<Pending>>,
}

impl Hos2CpuPolicyAdmission {
    pub fn new(reader: Hos2CpuUsageReader, clock: Hos2CpuPolicyClock) -> Self {
        Self {
            reader,
            clock,
            pending: Mutex::new(None),
            lost_events: AtomicBool::new(false),
        }
    }
    pub fn reserve(&self) -> Result<Hos2CpuPolicyReservation<'_>, Hos2CpuPolicyError> {
        let pending = self
            .pending
            .try_lock()
            .map_err(|_| Hos2CpuPolicyError::Busy)?;
        if pending.is_some() {
            return Err(Hos2CpuPolicyError::Busy);
        }
        if self.lost_events.load(Ordering::Acquire) {
            return Err(Hos2CpuPolicyError::EventLoss);
        }
        Ok(Hos2CpuPolicyReservation { pending })
    }
    pub fn latch_event_loss(&self) {
        self.lost_events.store(true, Ordering::Release);
    }
    pub fn read_boottime(&self) -> Result<u64, String> {
        self.clock.read()
    }
    pub fn clear_if_same_request(&self, request: &Hos2InstallBudgetV1) {
        if let Ok(mut pending) = self.pending.lock()
            && pending
                .as_ref()
                .is_some_and(|value| &value.request == request)
        {
            *pending = None;
        }
    }
    pub fn check(&self, request: &Hos2InstallBudgetV1) -> Result<(), String> {
        if self.lost_events.load(Ordering::Acquire) {
            return Err(Hos2CpuPolicyError::EventLoss.to_string());
        }
        let pending = self
            .pending
            .try_lock()
            .map_err(|_| "CPU policy admission is busy or poisoned".to_string())?;
        let pending = pending
            .as_ref()
            .ok_or("original CPU policy proposal is no longer retained")?;
        if &pending.request != request {
            return Err(
                "CPU policy proposal differs from the immutable original request".to_string(),
            );
        }
        // Only opcode 2 is available, and neither clock form executes user code.
        let current = self.reader.read()?;
        if current.dropped_events != 0 {
            self.latch_event_loss();
        }
        let now = self.clock.read()?;
        pending
            .snapshot
            .revalidate(&current, now)
            .map_err(|error| error.to_string())
    }
}

impl Hos2CpuPolicyReservation<'_> {
    pub fn retain(
        mut self,
        snapshot: Hos2CpuPolicySnapshot,
        request: Hos2InstallBudgetV1,
    ) -> Result<(), Hos2CpuPolicyError> {
        request.to_json().map_err(Hos2CpuPolicyError::Native)?;
        if request.delivery.boot_id != snapshot.observed.boot_id
            || request.delivery.space_id != snapshot.observed.observer_space_id
            || request.expected_revision != snapshot.observed.revision
            || request.cap_ns != snapshot.cap_ns
        {
            return Err(Hos2CpuPolicyError::Conflict);
        }
        *self.pending = Some(Pending { snapshot, request });
        Ok(())
    }
}
