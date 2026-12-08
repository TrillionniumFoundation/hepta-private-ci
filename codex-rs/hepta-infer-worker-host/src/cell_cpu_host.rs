//! Linux observations for one explicitly identified CPU measurement profile.
//! These are local host facts, not model qualification or remote attestation.

use std::fs::File;
use std::io::Read;
use std::time::Instant;

use codex_hepta_types::Digest32;

use super::cell_cpu_observer::CpuReadoutObservationErrorV1;

const PROFILE: &[u8] = b"hepta.cell.cpu.observation.v1:linux-smaps-two-samples;begin-finish-evaluate-window;process-rust-globalalloc-success-request-sum;direct-no-internal-queue;not-peak-or-ffi-or-whole-port";
const QUANTIZATION: &[u8] = b"hepta.cell.readout.q24.v1:diagonal-i128-product;nearest-ties-away;input-and-weight-8q;legacy-output-8q";

/// Local executable identity and logical Linux boot/CPU profile. It does not
/// identify every loaded library, attest hardware, or pin execution to one core.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LinuxCpuReadoutHostV1 {
    pub(crate) process_id: u32,
    pub(crate) process_identity: Digest32,
    executable_digest: Digest32,
    executable_bytes: u64,
    runtime_digest: Digest32,
    device_digest: Digest32,
}

impl LinuxCpuReadoutHostV1 {
    /// Probe this running process, with a bounded executable stream and bounded
    /// proc reads. Failure returns no replacement or guessed host identity.
    pub fn probe() -> Result<Self, CpuReadoutObservationErrorV1> {
        #[cfg(not(target_os = "linux"))]
        {
            Err(CpuReadoutObservationErrorV1::UnsupportedPlatform)
        }
        #[cfg(target_os = "linux")]
        {
            let mut executable = File::open("/proc/self/exe")
                .map_err(|_| CpuReadoutObservationErrorV1::ExecutableUnavailable)?;
            let before = executable
                .metadata()
                .map_err(|_| CpuReadoutObservationErrorV1::ExecutableUnavailable)?;
            if !before.is_file() || before.len() == 0 || before.len() > 1 << 30 {
                return Err(CpuReadoutObservationErrorV1::ExecutableUnavailable);
            }
            let executable_digest = Digest32::of_reader(&mut executable, 1 << 30)
                .map_err(|_| CpuReadoutObservationErrorV1::ExecutableUnavailable)?;
            let after = executable
                .metadata()
                .map_err(|_| CpuReadoutObservationErrorV1::ExecutableUnavailable)?;
            if before.len() != after.len() || before.modified().ok() != after.modified().ok() {
                return Err(CpuReadoutObservationErrorV1::ExecutableUnavailable);
            }
            let boot = bounded_text("/proc/sys/kernel/random/boot_id", /*limit*/ 64)?;
            let boot = boot.trim();
            if boot.len() != 36
                || boot.bytes().enumerate().any(|(index, byte)| {
                    if [8, 13, 18, 23].contains(&index) {
                        byte != b'-'
                    } else {
                        !byte.is_ascii_hexdigit()
                    }
                })
            {
                return Err(CpuReadoutObservationErrorV1::HostIdentityUnavailable);
            }
            let process_id = std::process::id();
            let stat = bounded_text("/proc/self/stat", /*limit*/ 8192)?;
            let close = stat
                .rfind(") ")
                .ok_or(CpuReadoutObservationErrorV1::HostIdentityUnavailable)?;
            let recorded_pid = stat
                .split_ascii_whitespace()
                .next()
                .and_then(|value| value.parse::<u32>().ok());
            let start_ticks = stat[close + 2..]
                .split_ascii_whitespace()
                .nth(19)
                .and_then(|value| value.parse::<u64>().ok())
                .ok_or(CpuReadoutObservationErrorV1::HostIdentityUnavailable)?;
            if recorded_pid != Some(process_id) {
                return Err(CpuReadoutObservationErrorV1::HostIdentityUnavailable);
            }
            let boot_digest = Digest32::of_bytes(boot.as_bytes());
            let device_digest = Digest32::of_parts(&[
                b"hepta.logical-cpu-host.linux-boot-arch.v1\0",
                std::env::consts::ARCH.as_bytes(),
                b"\0",
                boot_digest.as_array(),
            ]);
            Ok(Self {
                process_id,
                process_identity: Digest32::of_parts(&[
                    b"hepta.cpu-allocation-counter.process.v1\0",
                    boot_digest.as_array(),
                    &process_id.to_be_bytes(),
                    &start_ticks.to_be_bytes(),
                ]),
                executable_digest,
                executable_bytes: before.len(),
                runtime_digest: Digest32::of_parts(&[
                    b"hepta.cell.cpu.runtime-profile.v1\0",
                    executable_digest.as_array(),
                    Self::measurement_profile_digest().as_array(),
                ]),
                device_digest,
            })
        }
    }

    pub fn executable_digest(&self) -> Digest32 {
        self.executable_digest
    }

    pub fn executable_bytes(&self) -> u64 {
        self.executable_bytes
    }

    pub fn runtime_digest(&self) -> Digest32 {
        self.runtime_digest
    }

    pub fn device_digest(&self) -> Digest32 {
        self.device_digest
    }

    /// The application counter must keep one epoch for this process lifetime.
    pub fn process_identity_digest(&self) -> Digest32 {
        self.process_identity
    }

    pub fn measurement_profile_digest() -> Digest32 {
        Digest32::of_bytes(PROFILE)
    }

    pub fn quantization_digest() -> Digest32 {
        Digest32::of_bytes(QUANTIZATION)
    }
}

/// One kernel-reported RSS sample. This is neither per-model memory nor a
/// high-water bound. The original field is retained for independent readback.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CpuRssSampleV1 {
    pub bytes: u64,
    pub original_rss_field: String,
    pub proc_body_digest: Digest32,
    pub read_duration_micros: u64,
}

pub(super) fn read_rss() -> Result<CpuRssSampleV1, CpuReadoutObservationErrorV1> {
    let began = Instant::now();
    let body = bounded_text("/proc/self/smaps_rollup", /*limit*/ 32768)
        .map_err(|_| CpuReadoutObservationErrorV1::RssUnavailable)?;
    let fields = body
        .lines()
        .filter(|line| line.starts_with("Rss:"))
        .collect::<Vec<_>>();
    let [field] = fields.as_slice() else {
        return Err(CpuReadoutObservationErrorV1::RssUnavailable);
    };
    let mut words = field.split_ascii_whitespace();
    let value = match (words.next(), words.next(), words.next(), words.next()) {
        (Some("Rss:"), Some(value), Some("kB"), None) => value.parse::<u64>().ok(),
        _ => None,
    }
    .and_then(|value| value.checked_mul(1024))
    .filter(|value| *value > 0)
    .ok_or(CpuReadoutObservationErrorV1::RssUnavailable)?;
    Ok(CpuRssSampleV1 {
        bytes: value,
        original_rss_field: (*field).to_owned(),
        proc_body_digest: Digest32::of_bytes(body.as_bytes()),
        read_duration_micros: u64::try_from(began.elapsed().as_micros())
            .map_err(|_| CpuReadoutObservationErrorV1::ClockUnavailable)?,
    })
}

fn bounded_text(path: &str, limit: u64) -> Result<String, CpuReadoutObservationErrorV1> {
    let mut text = String::new();
    File::open(path)
        .and_then(|file| file.take(limit + 1).read_to_string(&mut text))
        .map_err(|_| CpuReadoutObservationErrorV1::HostIdentityUnavailable)?;
    if text.len() as u64 > limit {
        return Err(CpuReadoutObservationErrorV1::HostIdentityUnavailable);
    }
    Ok(text)
}
