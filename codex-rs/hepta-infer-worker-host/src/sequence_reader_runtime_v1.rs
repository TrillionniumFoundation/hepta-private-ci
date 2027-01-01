//! Local executable snapshot for the Linux scalar CPU Q24 provider profile.
//! This is neither remote attestation nor execution/Cell/Circuit authorization.

use std::fmt;
use std::fs::File;
use std::io::Read;
#[cfg(target_os = "linux")]
use std::sync::OnceLock;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_types::Digest32;

const MAX_EXECUTABLE_BYTES: u64 = 2 * 1024 * 1024 * 1024;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SequenceRuntimeErrorV1 {
    UnsupportedPlatform,
    Io(std::io::ErrorKind),
    InvalidExecutable,
    ExecutableMismatch,
    ObservationUnavailable,
    ClockUnavailable,
}

impl fmt::Display for SequenceRuntimeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for SequenceRuntimeErrorV1 {}
impl From<std::io::Error> for SequenceRuntimeErrorV1 {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error.kind())
    }
}

/// Immutable bootstrap identity. The selected executable digest comes from
/// protected host configuration, never a model artifact or inference request.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceReaderRuntimeV1 {
    executable_digest: Digest32,
    source_fingerprint: Digest32,
    runtime_digest: Digest32,
    device_profile_digest: Digest32,
}

impl SequenceReaderRuntimeV1 {
    /// Linux /proc/self/exe names the process image rather than a mutable
    /// deployment pathname. Read it with bounded scratch space and reject an
    /// independently selected digest mismatch. PID/time do not enter identity.
    /// Other platforms explicitly reject; there is no source-only fallback.
    pub fn bootstrap(selected_executable_digest: Digest32) -> Result<Self, SequenceRuntimeErrorV1> {
        #[cfg(not(target_os = "linux"))]
        {
            let _ = selected_executable_digest;
            Err(SequenceRuntimeErrorV1::UnsupportedPlatform)
        }
        #[cfg(target_os = "linux")]
        {
            // This process image is immutable for the life of this Rust
            // address space. Cache only its observed bytes, never a host
            // selection or authorization; every bootstrap compares the pin.
            static OBSERVED_IMAGE: OnceLock<Result<Digest32, SequenceRuntimeErrorV1>> =
                OnceLock::new();
            let executable_digest = OBSERVED_IMAGE
                .get_or_init(|| {
                    let mut file = File::open("/proc/self/exe")?;
                    let metadata = file.metadata()?;
                    if !metadata.is_file()
                        || metadata.len() == 0
                        || metadata.len() > MAX_EXECUTABLE_BYTES
                    {
                        return Err(SequenceRuntimeErrorV1::InvalidExecutable);
                    }
                    let observed = Digest32::of_reader(&mut file, MAX_EXECUTABLE_BYTES)?;
                    if file.metadata()?.len() != metadata.len() {
                        return Err(SequenceRuntimeErrorV1::InvalidExecutable);
                    }
                    Ok(observed)
                })
                .clone()?;
            if selected_executable_digest.is_zero()
                || executable_digest != selected_executable_digest
            {
                return Err(SequenceRuntimeErrorV1::ExecutableMismatch);
            }
            let source_fingerprint = Digest32::of_parts(&[
                b"hepta.sequence-reader.sources.v1\0",
                Digest32::of_bytes(include_bytes!("model_worker_sequence_v3.rs")).as_array(),
                Digest32::of_bytes(include_bytes!("model_worker_sequence_canonical_v1.rs"))
                    .as_array(),
                Digest32::of_bytes(include_bytes!("model_worker_sequence_bias_v1.rs")).as_array(),
                Digest32::of_bytes(include_bytes!("sequence_reader_artifact_v1.rs")).as_array(),
                Digest32::of_bytes(include_bytes!("sequence_reader_provider_v1.rs")).as_array(),
                Digest32::of_bytes(include_bytes!("sequence_reader_runtime_v1.rs")).as_array(),
            ]);
            let target = format!(
                "{}:{}:{}",
                std::env::consts::OS,
                std::env::consts::ARCH,
                usize::BITS
            );
            // A software/target execution profile, not a unique physical CPU ID.
            let device_profile_digest =
                Digest32::of_parts(&[b"hepta.sequence-reader.scalar-cpu.v1\0", target.as_bytes()]);
            let runtime_digest = Digest32::of_parts(&[
                b"hepta.sequence-reader.runtime.v1\0",
                executable_digest.as_array(), source_fingerprint.as_array(), device_profile_digest.as_array(),
                b"abi=sequence-v3-q24-i64-i128;features=scalar,score-only,no-encoder,no-gpu;vector-cap=512",
            ]);
            Ok(Self {
                executable_digest,
                source_fingerprint,
                runtime_digest,
                device_profile_digest,
            })
        }
    }

    pub fn executable_digest(&self) -> Digest32 {
        self.executable_digest
    }
    pub fn source_fingerprint(&self) -> Digest32 {
        self.source_fingerprint
    }
    pub fn runtime_digest(&self) -> Digest32 {
        self.runtime_digest
    }
    pub fn device_profile_digest(&self) -> Digest32 {
        self.device_profile_digest
    }
}

pub(crate) fn unix_ms() -> Result<u64, SequenceRuntimeErrorV1> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| SequenceRuntimeErrorV1::ClockUnavailable)?;
    u64::try_from(elapsed.as_millis()).map_err(|_| SequenceRuntimeErrorV1::ClockUnavailable)
}

/// One actual process RSS sample; not model-resident bytes or peak allocation.
pub(crate) fn sample_process_rss() -> Result<u64, SequenceRuntimeErrorV1> {
    if !cfg!(target_os = "linux") {
        return Err(SequenceRuntimeErrorV1::UnsupportedPlatform);
    }
    let mut bytes = Vec::new();
    File::open("/proc/self/status")?
        .take(/*limit*/ 65_537)
        .read_to_end(&mut bytes)?;
    if bytes.len() > 65536 {
        return Err(SequenceRuntimeErrorV1::ObservationUnavailable);
    }
    let text =
        std::str::from_utf8(&bytes).map_err(|_| SequenceRuntimeErrorV1::ObservationUnavailable)?;
    let value = text
        .lines()
        .find_map(|line| line.strip_prefix("VmRSS:"))
        .ok_or(SequenceRuntimeErrorV1::ObservationUnavailable)?;
    let mut parts = value.split_whitespace();
    let kib = parts
        .next()
        .and_then(|value| value.parse::<u64>().ok())
        .ok_or(SequenceRuntimeErrorV1::ObservationUnavailable)?;
    if parts.next() != Some("kB") || parts.next().is_some() {
        return Err(SequenceRuntimeErrorV1::ObservationUnavailable);
    }
    kib.checked_mul(/*rhs*/ 1024)
        .filter(|value| *value != 0)
        .ok_or(SequenceRuntimeErrorV1::ObservationUnavailable)
}
