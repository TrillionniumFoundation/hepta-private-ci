//! Closed ReadUsage transport for CPU admission. No caller-supplied code is
//! invoked here. The only native frame this module can issue has opcode 2.

use std::collections::VecDeque;
use std::fs::File;
use std::os::fd::AsRawFd;
use std::sync::Arc;
use std::sync::Mutex;

use crate::HOS2_CPU_PERIOD_NS;

#[cfg(target_env = "musl")]
const HOS2_IOCTL: libc::c_int = libc::c_int::from_ne_bytes(0xc020_4802_u32.to_ne_bytes());
#[cfg(not(target_env = "musl"))]
const HOS2_IOCTL: libc::c_ulong = 0xc020_4802;

/// Read-only data from one correlated HOS2 observation. This value conveys no
/// install capability, delivery sequence, native qualification or authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Hos2CpuUsage {
    pub boot_id: [u8; 16],
    pub observer_space_id: [u8; 16],
    pub revision: u64,
    pub sample_boottime_ns: u64,
    pub cumulative_cpu_ns: u64,
    pub window_start_ns: u64,
    pub window_consumed_ns: u64,
    pub active_cap_ns: u64,
    pub active_period_ns: u64,
    pub event_sequence: u64,
    pub dropped_events: u64,
}

/// Response data shared with the existing deterministic transport fixture.
/// These bytes are not a device, callback, grant or terminal receipt.
pub struct Hos2FrameResponse {
    pub status: u16,
    pub revision: u64,
    pub payload: Vec<u8>,
}

/// Explicit fixture data, not a native transport qualification. The admission
/// path only records its fixed read frame and consumes one matching response.
/// There is no function, task, future or install-capable object in this state.
pub struct Hos2ReadScript {
    pub replies: VecDeque<(u16, Result<Hos2FrameResponse, String>)>,
    pub requests: Vec<Vec<u8>>,
}

/// A closed transport: either a retained file used by a fixed ReadUsage ioctl,
/// or inert scripted fixture data. Arbitrary transport implementations cannot
/// be registered. Scripted data must never be reported as native evidence.
pub struct Hos2ReadOnlyTransport(ReadOnlyTransport);

enum ReadOnlyTransport {
    Native(File),
    Scripted(Arc<Mutex<Hos2ReadScript>>),
}

impl Hos2ReadOnlyTransport {
    pub fn from_file(file: File) -> Self {
        Self(ReadOnlyTransport::Native(file))
    }

    pub fn scripted_fixture(script: Arc<Mutex<Hos2ReadScript>>) -> Self {
        Self(ReadOnlyTransport::Scripted(script))
    }
}

/// Namespace and already-delegated observer slot. The actual native host
/// obtains these from its validated bootstrap, before exposing its target.
pub struct Hos2CpuUsageReader {
    transport: Hos2ReadOnlyTransport,
    boot_id: [u8; 16],
    observer_space_id: [u8; 16],
    observe_slot: u64,
    observe_generation: u64,
}

impl Hos2CpuUsageReader {
    pub fn new(
        transport: Hos2ReadOnlyTransport,
        boot_id: [u8; 16],
        observer_space_id: [u8; 16],
        observe_slot: u64,
        observe_generation: u64,
    ) -> Result<Self, String> {
        if boot_id == [0; 16]
            || observer_space_id == [0; 16]
            || observe_slot == 0
            || observe_generation == 0
        {
            return Err("invalid HOS2 read-only observation binding".to_string());
        }
        Ok(Self {
            transport,
            boot_id,
            observer_space_id,
            observe_slot,
            observe_generation,
        })
    }

    pub(super) fn read(&self) -> Result<Hos2CpuUsage, String> {
        // This frame is built here, not supplied by an admission callback.
        // No public API can select InstallBudget, QueryDelivery or Retire.
        let mut input = [0_u8; 64];
        input[..4].copy_from_slice(b"HOS2");
        input[4..6].copy_from_slice(&2_u16.to_le_bytes());
        input[8..10].copy_from_slice(&2_u16.to_le_bytes());
        input[12..16].copy_from_slice(&64_u32.to_le_bytes());
        input[24..32].copy_from_slice(&u64::MAX.to_le_bytes());
        input[40..48].copy_from_slice(&self.observe_slot.to_le_bytes());
        input[48..56].copy_from_slice(&self.observe_generation.to_le_bytes());
        let mut output = [0_u8; 128];
        match &self.transport.0 {
            ReadOnlyTransport::Native(file) => {
                let mut descriptor = [0_u8; 32];
                descriptor[..8].copy_from_slice(&(input.as_ptr() as u64).to_le_bytes());
                descriptor[8..16].copy_from_slice(&(output.as_mut_ptr() as u64).to_le_bytes());
                descriptor[16..20].copy_from_slice(&(input.len() as u32).to_le_bytes());
                descriptor[20..24].copy_from_slice(&(output.len() as u32).to_le_bytes());
                // SAFETY: fixed, initialized buffers and this descriptor remain
                // live for this synchronous ioctl. The retained File owns its
                // descriptor. The device copies both frames before returning.
                let result =
                    unsafe { libc::ioctl(file.as_raw_fd(), HOS2_IOCTL, descriptor.as_mut_ptr()) };
                if result != 0 {
                    return Err(format!(
                        "HOS2 ioctl did not return a complete result: {}",
                        std::io::Error::last_os_error()
                    ));
                }
            }
            ReadOnlyTransport::Scripted(state) => {
                let mut script = state.lock().map_err(|error| error.to_string())?;
                script.requests.push(input.to_vec());
                let (opcode, response) = script
                    .replies
                    .pop_front()
                    .ok_or_else(|| "unexpected native exchange".to_string())?;
                if opcode != 2 {
                    return Err("scripted response does not match fixed ReadUsage".to_string());
                }
                let response = response?;
                if response.payload.len() > 64 {
                    return Err("scripted ReadUsage response exceeds its frame".to_string());
                }
                output[..4].copy_from_slice(b"HOSR");
                output[4..6].copy_from_slice(&2_u16.to_le_bytes());
                output[8..10].copy_from_slice(&2_u16.to_le_bytes());
                output[10..12].copy_from_slice(&response.status.to_le_bytes());
                output[12..16].copy_from_slice(&64_u32.to_le_bytes());
                output[16..20].copy_from_slice(&(response.payload.len() as u32).to_le_bytes());
                output[24..40].copy_from_slice(&input[24..40]);
                // Preserve the existing scripted transport's fixed boot body.
                output[40..56].copy_from_slice(&[1; 16]);
                output[56..64].copy_from_slice(&response.revision.to_le_bytes());
                output[64..64 + response.payload.len()].copy_from_slice(&response.payload);
            }
        }
        let length = read32(&output, /*offset*/ 16)? as usize;
        let status = read16(&output, /*offset*/ 10)?;
        if &output[..4] != b"HOSR"
            || read16(&output, /*offset*/ 4)? != 2
            || read16(&output, /*offset*/ 6)? != 0
            || read16(&output, /*offset*/ 8)? != 2
            || read32(&output, /*offset*/ 12)? != 64
            || read32(&output, /*offset*/ 20)? != 0
            || output[24..40] != input[24..40]
            || output[40..56] != self.boot_id
            || status > 11
            || length > 64
            || (status != 0 && (length != 0 || read64(&output, /*offset*/ 56)? != 0))
        {
            return Err("uncorrelated or malformed HOS2 response".to_string());
        }
        let revision = read64(&output, /*offset*/ 56)?;
        if status != 0 || revision == 0 || length != 64 {
            return Err("native CPU usage observation is unavailable".to_string());
        }
        let bytes = &output[64..];
        let usage = Hos2CpuUsage {
            boot_id: self.boot_id,
            observer_space_id: self.observer_space_id,
            revision,
            sample_boottime_ns: read64(bytes, /*offset*/ 0)?,
            cumulative_cpu_ns: read64(bytes, /*offset*/ 8)?,
            window_start_ns: read64(bytes, /*offset*/ 16)?,
            window_consumed_ns: read64(bytes, /*offset*/ 24)?,
            active_cap_ns: read64(bytes, /*offset*/ 32)?,
            active_period_ns: read64(bytes, /*offset*/ 40)?,
            event_sequence: read64(bytes, /*offset*/ 48)?,
            dropped_events: read64(bytes, /*offset*/ 56)?,
        };
        let elapsed = usage
            .sample_boottime_ns
            .checked_sub(usage.window_start_ns)
            .ok_or_else(|| "native CPU usage window starts after its sample".to_string())?;
        let expected_start =
            usage.sample_boottime_ns - usage.sample_boottime_ns % HOS2_CPU_PERIOD_NS;
        if usage.active_period_ns != HOS2_CPU_PERIOD_NS
            || usage.window_start_ns != expected_start
            || usage.window_consumed_ns > elapsed
            || usage.window_consumed_ns > usage.cumulative_cpu_ns
            || usage.cumulative_cpu_ns - usage.window_consumed_ns > usage.window_start_ns
            || usage.cumulative_cpu_ns > usage.sample_boottime_ns
            || usage.active_cap_ns > usage.active_period_ns
            || usage.dropped_events > usage.event_sequence
        {
            return Err("native CPU usage violates the single-CPU accounting profile".to_string());
        }
        Ok(usage)
    }
}

fn read16(bytes: &[u8], offset: usize) -> Result<u16, String> {
    let value = bytes
        .get(offset..offset + 2)
        .ok_or_else(|| "truncated HOS2 field".to_string())?
        .try_into()
        .map_err(|_| "invalid HOS2 field length".to_string())?;
    Ok(u16::from_le_bytes(value))
}

fn read32(bytes: &[u8], offset: usize) -> Result<u32, String> {
    let value = bytes
        .get(offset..offset + 4)
        .ok_or_else(|| "truncated HOS2 field".to_string())?
        .try_into()
        .map_err(|_| "invalid HOS2 field length".to_string())?;
    Ok(u32::from_le_bytes(value))
}

fn read64(bytes: &[u8], offset: usize) -> Result<u64, String> {
    let value = bytes
        .get(offset..offset + 8)
        .ok_or_else(|| "truncated HOS2 field".to_string())?
        .try_into()
        .map_err(|_| "invalid HOS2 field length".to_string())?;
    Ok(u64::from_le_bytes(value))
}
