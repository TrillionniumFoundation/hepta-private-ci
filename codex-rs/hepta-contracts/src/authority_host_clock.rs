//! Linux host clock protected by the separately retained root frontier.
//! OS time and boot identity are trusted; whole-host rollback is outside scope.

use crate::AuthorityClock;
use crate::AuthorityFrontierStore;
use crate::AuthorityTrustError;
use crate::HostAuthorityFrontierStore;
use crate::RootAuthorityDirectory;
use rustix::time::ClockId;
use rustix::time::DynamicClockId;
use rustix::time::Timespec;
use rustix::time::clock_gettime_dynamic;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::io::Read;
use std::sync::Arc;
use std::sync::Mutex;

const HORIZON_NS: u64 = 1_000_000_000;
const MAX_SAMPLE_SPAN_NS: u64 = 10_000_000;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct ClockRecord {
    boot_id: String,
    boottime_ns: u64,
    unix_ns: u64,
    wall_ns: u64,
    ceiling_ns: u64,
}

struct ClockSample {
    boot_id: String,
    before_ns: u64,
    after_ns: u64,
    realtime_ns: u64,
}

/// Public read-only projection, containing no signing material or grant.
/// `ceiling_unix_ms` is a durable upper bound, never a current timestamp. A
/// receiver must match the actual Linux boot ID, project elapsed BOOTTIME from
/// the anchor, and refuse observations beyond this ceiling. Feed freshness and
/// revocation-head/authority-epoch binding remain the host loader's responsibility.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct HostAuthorityClockProjection {
    pub schema_version: u32,
    pub boot_id: String,
    pub anchor_boottime_ns: u64,
    pub anchor_unix_ms: u64,
    pub ceiling_unix_ms: u64,
}

/// An actual post-I/O clock reading within its already durable projection.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HostAuthorityClockObservation {
    pub projection: HostAuthorityClockProjection,
    pub observed_unix_ms: u64,
}

/// Root-broker clock with durable time highwater, not a TPM/attestation claim.
///
/// Within a boot, CLOCK_BOOTTIME counts suspend and projects elapsed time from
/// the retained value. Realtime may move forwards, but cannot be behind an
/// retained anchor. Across reboot, realtime must reach the previous durable
/// ceiling, which bounds all values previously returned. A fixed one-second
/// horizon is persisted before publication. Time is sampled again after CAS
/// and fsync; slow I/O cannot return the earlier pre-I/O timestamp.
pub struct HostAuthorityClock {
    store: Arc<dyn AuthorityFrontierStore<ClockRecord>>,
    owner_id: String,
    serial: Mutex<()>,
}

impl HostAuthorityClock {
    /// Explicitly register a new clock. Existing registrations are never reset.
    pub fn initialize(
        root: Arc<RootAuthorityDirectory>,
        owner_id: String,
    ) -> Result<Self, AuthorityTrustError> {
        let initial = initial_record(sample_os_clock()?)?;
        let store = Arc::new(HostAuthorityFrontierStore::initialize(
            root,
            owner_id.clone(),
            initial.clone(),
        )?);
        observe_after_io(&initial, sample_os_clock()?)?;
        Ok(Self {
            store,
            owner_id,
            serial: Mutex::new(()),
        })
    }

    /// Open and verify existing state against the actual running host clock.
    pub fn open(
        root: Arc<RootAuthorityDirectory>,
        owner_id: String,
    ) -> Result<Self, AuthorityTrustError> {
        let clock = Self {
            store: Arc::new(HostAuthorityFrontierStore::open(root, owner_id.clone())?),
            owner_id,
            serial: Mutex::new(()),
        };
        clock.now_unix_ms()?;
        Ok(clock)
    }

    /// Renew one bounded observation window and return a post-durability
    /// sample plus its public projection. No future ceiling is returned as now.
    pub fn refresh_projection(&self) -> Result<HostAuthorityClockObservation, AuthorityTrustError> {
        let _serial = self
            .serial
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        let previous = self.store.load(&self.owner_id)?;
        self.renew_after_load(&previous)
    }

    fn renew_after_load(
        &self,
        previous: &ClockRecord,
    ) -> Result<HostAuthorityClockObservation, AuthorityTrustError> {
        let next = project(previous, sample_os_clock()?)?;
        self.store
            .compare_and_set(&self.owner_id, previous, &next)?;
        observe_after_io(&next, sample_os_clock()?)
    }
}

impl AuthorityClock for HostAuthorityClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        let _serial = self
            .serial
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        // Read the complete protected record on every call. Its already durable
        // ceiling bounds actual post-I/O time; it is never returned as "now".
        let previous = self.store.load(&self.owner_id)?;
        match observe_after_io(&previous, sample_os_clock()?) {
            Ok(observation) => Ok(observation.observed_unix_ms),
            Err(AuthorityTrustError::Unavailable) => {
                // Expiry, a forward wall step or a legal reboot needs the same
                // original durable renewal and post-CAS check. Invalid state
                // is never repaired, retried or replaced by genesis.
                Ok(self.renew_after_load(&previous)?.observed_unix_ms)
            }
            Err(error) => Err(error),
        }
    }
}

fn initial_record(sample: ClockSample) -> Result<ClockRecord, AuthorityTrustError> {
    Ok(ClockRecord {
        boot_id: sample.boot_id,
        boottime_ns: sample.before_ns,
        unix_ns: sample.realtime_ns,
        wall_ns: sample.realtime_ns,
        ceiling_ns: sample
            .realtime_ns
            .checked_add(HORIZON_NS)
            .ok_or(AuthorityTrustError::Invalid)?,
    })
}

fn observe_after_io(
    durable: &ClockRecord,
    sample: ClockSample,
) -> Result<HostAuthorityClockObservation, AuthorityTrustError> {
    if sample.boot_id != durable.boot_id {
        return Err(AuthorityTrustError::Unavailable);
    }
    let after_ns = sample.after_ns;
    let realtime_ns = sample.realtime_ns;
    // Validate the sampled wall highwater and BOOTTIME first. The wall sample
    // occurs between before/after; anchoring it at before is a conservative
    // upper projection, so time cannot move backwards on anchor replacement.
    project(durable, sample)?;
    let actual = durable
        .unix_ns
        .checked_add(
            after_ns
                .checked_sub(durable.boottime_ns)
                .ok_or(AuthorityTrustError::Invalid)?,
        )
        .ok_or(AuthorityTrustError::Invalid)?;
    if realtime_ns > actual {
        // A wall-clock step during I/O needs a new durable anchor. Do not
        // publish a projection that trails the newly sampled wall time.
        return Err(AuthorityTrustError::Unavailable);
    }
    if actual > durable.ceiling_ns {
        return Err(AuthorityTrustError::Unavailable);
    }
    Ok(HostAuthorityClockObservation {
        projection: HostAuthorityClockProjection {
            schema_version: 1,
            boot_id: durable.boot_id.clone(),
            // Keep the exact sub-ms phase when exposing an integer Unix-ms
            // anchor. Separately flooring Unix and elapsed time can make a
            // replacement projection appear to go backwards by one ms.
            anchor_boottime_ns: durable
                .boottime_ns
                .checked_sub(durable.unix_ns % 1_000_000)
                .ok_or(AuthorityTrustError::Invalid)?,
            anchor_unix_ms: durable.unix_ns / 1_000_000,
            ceiling_unix_ms: durable.ceiling_ns / 1_000_000,
        },
        observed_unix_ms: actual / 1_000_000,
    })
}

fn project(
    previous: &ClockRecord,
    sample: ClockSample,
) -> Result<ClockRecord, AuthorityTrustError> {
    if sample.after_ns < sample.before_ns
        || sample.after_ns - sample.before_ns > MAX_SAMPLE_SPAN_NS
        || previous.unix_ns.checked_add(HORIZON_NS) != Some(previous.ceiling_ns)
        || previous.wall_ns == 0
        || previous.wall_ns > previous.unix_ns
        || sample.realtime_ns < previous.wall_ns
    {
        return Err(AuthorityTrustError::Invalid);
    }
    let unix_ns = if sample.boot_id == previous.boot_id {
        let elapsed = sample
            .before_ns
            .checked_sub(previous.boottime_ns)
            .ok_or(AuthorityTrustError::Invalid)?;
        previous
            .unix_ns
            .checked_add(elapsed)
            .ok_or(AuthorityTrustError::Invalid)?
            .max(sample.realtime_ns)
    } else {
        // The ceiling is only a reboot rollback bound. During the same boot,
        // comparing realtime to this future bound would reject normal clocks.
        if sample.realtime_ns < previous.ceiling_ns {
            return Err(AuthorityTrustError::Invalid);
        }
        sample.realtime_ns
    };
    Ok(ClockRecord {
        boot_id: sample.boot_id,
        boottime_ns: sample.before_ns,
        unix_ns,
        wall_ns: sample.realtime_ns,
        ceiling_ns: unix_ns
            .checked_add(HORIZON_NS)
            .ok_or(AuthorityTrustError::Invalid)?,
    })
}

fn sample_os_clock() -> Result<ClockSample, AuthorityTrustError> {
    let mut boot_id = String::new();
    File::open("/proc/sys/kernel/random/boot_id")
        .map_err(|_| AuthorityTrustError::Unavailable)?
        .take(64)
        .read_to_string(&mut boot_id)
        .map_err(|_| AuthorityTrustError::Unavailable)?;
    let boot_id = boot_id.trim();
    if boot_id.len() != 36
        || !boot_id.bytes().enumerate().all(|(index, byte)| {
            if [8, 13, 18, 23].contains(&index) {
                byte == b'-'
            } else {
                byte.is_ascii_hexdigit()
            }
        })
    {
        return Err(AuthorityTrustError::Invalid);
    }
    let read = |id| {
        clock_gettime_dynamic(DynamicClockId::Known(id))
            .map_err(|_| AuthorityTrustError::Unavailable)
            .and_then(to_ns)
    };
    let before_ns = read(ClockId::Boottime)?;
    let realtime_ns = read(ClockId::Realtime)?;
    let after_ns = read(ClockId::Boottime)?;
    if after_ns < before_ns || after_ns - before_ns > MAX_SAMPLE_SPAN_NS {
        return Err(AuthorityTrustError::Invalid);
    }
    Ok(ClockSample {
        boot_id: boot_id.to_owned(),
        before_ns,
        after_ns,
        realtime_ns,
    })
}

fn to_ns(value: Timespec) -> Result<u64, AuthorityTrustError> {
    let seconds = u64::try_from(value.tv_sec).map_err(|_| AuthorityTrustError::Invalid)?;
    let nanos = u64::try_from(value.tv_nsec).map_err(|_| AuthorityTrustError::Invalid)?;
    if nanos >= 1_000_000_000 {
        return Err(AuthorityTrustError::Invalid);
    }
    seconds
        .checked_mul(1_000_000_000)
        .and_then(|value| value.checked_add(nanos))
        .ok_or(AuthorityTrustError::Invalid)
}

#[cfg(test)]
#[path = "authority_host_clock_slow_tests.rs"]
mod slow_tests;

#[cfg(test)]
#[path = "authority_host_clock_tests.rs"]
mod tests;
