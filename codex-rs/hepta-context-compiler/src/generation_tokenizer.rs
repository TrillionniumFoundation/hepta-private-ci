//! Fixed generation-tokenizer assets for one explicitly admitted host selection.
//!
//! The manifest pin is supplied by the existing host configuration owner. This
//! adapter does not approve a manifest, discover a model, mint CURRENT, or infer
//! a hosted provider's billing semantics. Missing approved assets fail closed.

use std::fs::Metadata;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

use crate::ContextCompilerV2Error;
use crate::ExactProviderRequestTokenizerV2;
use crate::ExactTokenizerIdentityV2;
use crate::ExactTokenizerV2;
use crate::MAX_PROVIDER_FINAL_REQUEST_BYTES_V2;
use crate::ProviderRequestProofErrorV2;

#[cfg(target_os = "linux")]
#[path = "generation_tokenizer_process.rs"]
mod process;

#[path = "generation_tokenizer_worker.rs"]
mod worker;

// Fixed-capacity instrumentation of the original count phases.
#[path = "generation_tokenizer_diagnostics.rs"]
mod diagnostics;

const PRODUCER_SHA256: &str = "05f3b47a061bf94cb0c60a26a442150a14ac9dab6364292e0c81903dfe8a6677";

/// Physical locations; no PATH lookup, download or fallback is performed.
#[derive(Clone, Debug)]
pub struct GenerationTokenizerArtifactRuntimeV1 {
    pub python: PathBuf,
    pub python_sha256: Digest32,
    pub producer: PathBuf,
    pub runtime_root: PathBuf,
    pub artifact_root: PathBuf,
    pub manifest: PathBuf,
}

/// The host's already admitted exact model/profile/manifest selection.
/// A digest establishes byte equality, not independent permission or freshness.
#[derive(Clone, Debug)]
pub struct GenerationTokenizerSelectionV1 {
    pub provider_id: String,
    pub model: String,
    pub revision: String,
    pub manifest_sha256: Digest32,
    pub counting_profile_sha256: Digest32,
}

/// Both Context and physical-request counting use this same actual artifact.
/// The host must prepare it before starting a Memory read lease. The fixed worker
/// expires after 30 seconds and is never silently renewed or replaced.
#[derive(Debug)]
pub struct GenerationTokenizerArtifactV1 {
    attempt_id: StableId,
    selection: GenerationTokenizerSelectionV1,
    observation: Observation,
    identity: ExactTokenizerIdentityV2,
    host_inputs: Vec<PhysicalPin>,
    worker: Mutex<worker::Worker>,
    diagnostics: Mutex<diagnostics::Diagnostics>,
}

/// A checked local readiness observation. It grants no model or data permission
/// and cannot renew either the worker lifetime or the Memory owner's deadline.
#[derive(Clone, Debug)]
pub struct GenerationTokenizerAttemptReadinessV1 {
    attempt_id: StableId,
    tokenizer_identity_digest: Digest32,
    counting_profile_sha256: Digest32,
    expires_at: Instant,
}

impl GenerationTokenizerAttemptReadinessV1 {
    pub fn attempt_id(&self) -> &StableId {
        &self.attempt_id
    }
    pub fn tokenizer_identity_digest(&self) -> Digest32 {
        self.tokenizer_identity_digest
    }
    pub fn counting_profile_sha256(&self) -> Digest32 {
        self.counting_profile_sha256
    }
    pub fn expires_at(&self) -> Instant {
        self.expires_at
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct Observation {
    schema: String,
    provider_id: String,
    model: String,
    revision: String,
    manifest_sha256: String,
    profile_sha256: String,
    tokenizer_version: String,
    tokenizer_binary_sha256: String,
    vocabulary_sha256: String,
    normalization_sha256: String,
    artifact_owner_sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Count {
    schema: String,
    binding: Observation,
    payload_bytes: usize,
    payload_sha256: String,
    token_count: u64,
    token_ids_sha256: String,
}

fn unavailable(message: impl Into<String>) -> ContextCompilerV2Error {
    ContextCompilerV2Error::Tokenizer(message.into())
}

fn require_preparation_budget(
    deadline: Instant,
    cancelled: Option<&AtomicBool>,
) -> Result<(), ContextCompilerV2Error> {
    if Instant::now() >= deadline || cancelled.is_some_and(|value| value.load(Ordering::Acquire)) {
        return Err(unavailable(
            "generation-tokenizer preparation deadline or ownership expired",
        ));
    }
    Ok(())
}

fn parse_digest(value: &str) -> Result<Digest32, ContextCompilerV2Error> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(unavailable("invalid generation-tokenizer digest"));
    }
    let mut bytes = [0_u8; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&value[index * 2..index * 2 + 2], /*radix*/ 16)
            .map_err(|error| unavailable(error.to_string()))?;
    }
    let digest = Digest32::from_array(bytes);
    if digest.is_zero() {
        return Err(unavailable("zero generation-tokenizer digest"));
    }
    Ok(digest)
}

fn same_physical_file(left: &Metadata, right: &Metadata) -> bool {
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        (
            left.dev(),
            left.ino(),
            left.mode(),
            left.nlink(),
            left.uid(),
            left.gid(),
            left.len(),
            left.mtime(),
            left.mtime_nsec(),
            left.ctime(),
            left.ctime_nsec(),
        ) == (
            right.dev(),
            right.ino(),
            right.mode(),
            right.nlink(),
            right.uid(),
            right.gid(),
            right.len(),
            right.mtime(),
            right.mtime_nsec(),
            right.ctime(),
            right.ctime_nsec(),
        ) && left.nlink() == 1
    }
    #[cfg(not(unix))]
    {
        let _ = (left, right);
        false
    }
}

struct PinnedFile {
    bytes: Vec<u8>,
    pin: PhysicalPin,
}

#[derive(Debug)]
struct PhysicalPin {
    path: PathBuf,
    maximum: u64,
    digest: Digest32,
    physical: Metadata,
}

fn read_pinned(
    path: &Path,
    maximum: u64,
    expected: Digest32,
    deadline: Instant,
    cancelled: Option<&AtomicBool>,
) -> Result<PinnedFile, ContextCompilerV2Error> {
    require_preparation_budget(deadline, cancelled)?;
    if !path.is_absolute() || expected.is_zero() {
        return Err(unavailable(
            "explicit absolute generation-tokenizer path and pin required",
        ));
    }
    for parent in path.ancestors() {
        require_preparation_budget(deadline, cancelled)?;
        if std::fs::symlink_metadata(parent)
            .map_err(|error| unavailable(error.to_string()))?
            .file_type()
            .is_symlink()
        {
            return Err(unavailable("generation-tokenizer input contains a symlink"));
        }
    }
    let before = std::fs::symlink_metadata(path).map_err(|error| unavailable(error.to_string()))?;
    if !before.is_file() || before.len() == 0 || before.len() > maximum {
        return Err(unavailable(
            "generation-tokenizer input exceeds its physical bound",
        ));
    }
    read_pinned_observed(path, maximum, expected, before, deadline, cancelled)
}

fn open_descriptor(path: &Path) -> Result<std::fs::File, ContextCompilerV2Error> {
    #[cfg(target_os = "linux")]
    {
        use rustix::fs::Mode;
        use rustix::fs::OFlags;
        let descriptor = rustix::fs::open(
            path,
            OFlags::RDONLY | OFlags::CLOEXEC | OFlags::NOFOLLOW | OFlags::NONBLOCK,
            Mode::empty(),
        )
        .map_err(|error| unavailable(error.to_string()))?;
        Ok(std::fs::File::from(descriptor))
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = path;
        Err(unavailable(
            "generation-tokenizer physical inputs require Linux",
        ))
    }
}

fn read_pinned_observed(
    path: &Path,
    maximum: u64,
    expected: Digest32,
    before: Metadata,
    deadline: Instant,
    cancelled: Option<&AtomicBool>,
) -> Result<PinnedFile, ContextCompilerV2Error> {
    require_preparation_budget(deadline, cancelled)?;
    let mut file = open_descriptor(path)?;
    let opened = file
        .metadata()
        .map_err(|error| unavailable(error.to_string()))?;
    if !opened.is_file()
        || opened.len() == 0
        || opened.len() > maximum
        || !same_physical_file(&before, &opened)
    {
        return Err(unavailable(
            "generation-tokenizer descriptor is not the original bounded regular file",
        ));
    }
    let mut bytes = Vec::new();
    let mut block = [0_u8; 32 * 1024];
    loop {
        require_preparation_budget(deadline, cancelled)?;
        let remaining = maximum.saturating_add(1).saturating_sub(bytes.len() as u64);
        if remaining == 0 {
            return Err(unavailable(
                "generation-tokenizer physical read exceeds its bound",
            ));
        }
        let length = remaining.min(block.len() as u64) as usize;
        match file.read(&mut block[..length]) {
            Ok(0) => break,
            Ok(count) => bytes.extend_from_slice(&block[..count]),
            Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(unavailable(error.to_string())),
        }
        if bytes.len() as u64 > maximum {
            return Err(unavailable(
                "generation-tokenizer physical read exceeds its bound",
            ));
        }
    }
    require_preparation_budget(deadline, cancelled)?;
    let after = file
        .metadata()
        .map_err(|error| unavailable(error.to_string()))?;
    let named = std::fs::symlink_metadata(path).map_err(|error| unavailable(error.to_string()))?;
    let digest = Digest32::of_bytes(&bytes);
    require_preparation_budget(deadline, cancelled)?;
    if !same_physical_file(&before, &after)
        || !same_physical_file(&before, &named)
        || bytes.len() as u64 != before.len()
        || digest != expected
    {
        return Err(unavailable(
            "generation-tokenizer file changed or has the wrong pin",
        ));
    }
    Ok(PinnedFile {
        bytes,
        pin: PhysicalPin {
            path: path.to_owned(),
            maximum,
            digest: expected,
            physical: before,
        },
    })
}

fn verify_host_inputs(
    inputs: &[PhysicalPin],
    deadline: Instant,
    cancelled: Option<&AtomicBool>,
) -> Result<(), ContextCompilerV2Error> {
    for initial in inputs {
        let after = read_pinned(
            &initial.path,
            initial.maximum,
            initial.digest,
            deadline,
            cancelled,
        )?;
        if !same_physical_file(&initial.physical, &after.pin.physical) {
            return Err(unavailable(
                "generation-tokenizer host input changed during execution",
            ));
        }
    }
    Ok(())
}

impl GenerationTokenizerArtifactV1 {
    /// Prepare against the actual Core attempt ID before entering the Memory
    /// read window. This call performs the potentially expensive cold load.
    pub fn prepare_for_attempt(
        runtime: GenerationTokenizerArtifactRuntimeV1,
        selection: GenerationTokenizerSelectionV1,
        attempt_id: StableId,
    ) -> Result<Self, ContextCompilerV2Error> {
        Self::prepare_for_attempt_until(
            runtime,
            selection,
            attempt_id,
            Instant::now() + Duration::from_secs(30),
            &AtomicBool::new(false),
        )
    }

    /// Async hosts run this synchronous operation on their blocking executor.
    /// Their owning future sets `cancelled` on cancellation; a caller deadline
    /// can only shorten the original cold-start bound. No process is restarted.
    pub fn prepare_for_attempt_until(
        runtime: GenerationTokenizerArtifactRuntimeV1,
        selection: GenerationTokenizerSelectionV1,
        attempt_id: StableId,
        deadline: Instant,
        cancelled: &AtomicBool,
    ) -> Result<Self, ContextCompilerV2Error> {
        let deadline = deadline.min(Instant::now() + Duration::from_secs(30));
        require_preparation_budget(deadline, Some(cancelled))?;
        if !cfg!(all(target_os = "linux", target_arch = "x86_64")) {
            return Err(unavailable(
                "qualified generation tokenizer requires Linux x86_64",
            ));
        }
        let (mut worker, raw, host_inputs) =
            Self::start_worker(&runtime, &selection, deadline, cancelled)?;
        let admitted = (|| {
            verify_host_inputs(&host_inputs, deadline, Some(cancelled))?;
            require_preparation_budget(deadline, Some(cancelled))?;
            let observation: Observation =
                serde_json::from_slice(&raw).map_err(|error| unavailable(error.to_string()))?;
            if observation.schema != "hepta.generation-tokenizer-observation.v1"
                || observation.provider_id != selection.provider_id
                || observation.model != selection.model
                || observation.revision != selection.revision
                || parse_digest(&observation.manifest_sha256)? != selection.manifest_sha256
                || parse_digest(&observation.profile_sha256)? != selection.counting_profile_sha256
            {
                return Err(unavailable(
                    "generation-tokenizer observation does not bind the admitted selection",
                ));
            }
            parse_digest(&observation.artifact_owner_sha256)?;
            let identity = ExactTokenizerIdentityV2::new(
                observation.provider_id.clone(),
                observation.model.clone(),
                observation.tokenizer_version.clone(),
                parse_digest(&observation.tokenizer_binary_sha256)?,
                parse_digest(&observation.vocabulary_sha256)?,
                parse_digest(&observation.normalization_sha256)?,
            )
            .map_err(|error| unavailable(error.to_string()))?;
            Ok((observation, identity))
        })();
        match admitted {
            Ok((observation, identity)) => {
                let prepared = Self {
                    attempt_id,
                    selection,
                    observation,
                    identity,
                    host_inputs,
                    worker: Mutex::new(worker),
                    diagnostics: Mutex::new(diagnostics::Diagnostics::new()),
                };
                prepared.ready_for_attempt_until(
                    &prepared.attempt_id,
                    deadline.min(Instant::now() + Duration::from_secs(1)),
                    Some(cancelled),
                )?;
                Ok(prepared)
            }
            Err(error) => {
                worker
                    .abort()
                    .map_err(|cleanup| unavailable(cleanup.to_string()))?;
                Err(error)
            }
        }
    }

    /// The explicit whole-payload profile, independently admitted by the host.
    pub fn counting_profile_sha256(&self) -> Digest32 {
        self.selection.counting_profile_sha256
    }

    /// Call immediately before the actual attempt acquires its Memory read
    /// lease. A different attempt, expired worker or changed asset is rejected;
    /// this path never starts a process or extends a deadline.
    pub fn assert_ready_for_attempt(
        &self,
        attempt_id: &StableId,
    ) -> Result<GenerationTokenizerAttemptReadinessV1, ContextCompilerV2Error> {
        self.ready_for_attempt_until(attempt_id, Instant::now() + Duration::from_secs(1), None)
    }

    fn ready_for_attempt_until(
        &self,
        attempt_id: &StableId,
        deadline: Instant,
        cancelled: Option<&AtomicBool>,
    ) -> Result<GenerationTokenizerAttemptReadinessV1, ContextCompilerV2Error> {
        if &self.attempt_id != attempt_id {
            return Err(unavailable(
                "generation-tokenizer worker belongs to a different attempt",
            ));
        }
        let mut worker = self
            .worker
            .try_lock()
            .map_err(|_| unavailable("generation-tokenizer owner is busy or poisoned"))?;
        let readiness = (|| {
            require_preparation_budget(deadline, cancelled)?;
            verify_host_inputs(&self.host_inputs, deadline, cancelled)?;
            worker
                .assert_ready()
                .map_err(|error| unavailable(error.to_string()))?;
            let raw = match cancelled {
                Some(value) => worker.observation_until(deadline, value),
                None => worker.observation(deadline),
            }
            .map_err(|error| unavailable(error.to_string()))?;
            let observation: Observation =
                serde_json::from_slice(&raw).map_err(|error| unavailable(error.to_string()))?;
            if observation != self.observation {
                return Err(unavailable(
                    "generation-tokenizer readiness does not bind its original immutable owner",
                ));
            }
            verify_host_inputs(&self.host_inputs, deadline, cancelled)?;
            require_preparation_budget(deadline, cancelled)?;
            let expires_at = worker
                .assert_ready()
                .map_err(|error| unavailable(error.to_string()))?;
            if Instant::now() >= deadline {
                return Err(unavailable(
                    "generation-tokenizer readiness exceeded its one-second ceiling",
                ));
            }
            Ok(GenerationTokenizerAttemptReadinessV1 {
                attempt_id: self.attempt_id.clone(),
                tokenizer_identity_digest: self.identity.identity_digest(),
                counting_profile_sha256: self.selection.counting_profile_sha256,
                expires_at,
            })
        })();
        if readiness.is_err() {
            worker
                .abort()
                .map_err(|error| unavailable(error.to_string()))?;
        }
        readiness
    }

    /// Explicit host lifecycle completion verifies kill, reap and group absence.
    pub fn close(&self) -> Result<(), ContextCompilerV2Error> {
        self.worker
            .try_lock()
            .map_err(|_| unavailable("generation-tokenizer owner is busy or poisoned"))?
            .abort()
            .map_err(|error| unavailable(error.to_string()))
    }

    fn start_worker(
        runtime: &GenerationTokenizerArtifactRuntimeV1,
        selection: &GenerationTokenizerSelectionV1,
        deadline: Instant,
        cancelled: &AtomicBool,
    ) -> Result<(worker::Worker, Vec<u8>, Vec<PhysicalPin>), ContextCompilerV2Error> {
        let inputs = [
            (&runtime.python, 128 * 1024 * 1024, runtime.python_sha256),
            (
                &runtime.producer,
                128 * 1024,
                parse_digest(PRODUCER_SHA256)?,
            ),
            (&runtime.manifest, 16 * 1024, selection.manifest_sha256),
        ];
        let mut before = Vec::new();
        for (path, maximum, digest) in inputs {
            require_preparation_budget(deadline, Some(cancelled))?;
            before.push(read_pinned(
                path,
                maximum,
                digest,
                deadline,
                Some(cancelled),
            )?);
        }
        require_preparation_budget(deadline, Some(cancelled))?;
        if selection.counting_profile_sha256.is_zero() {
            return Err(unavailable(
                "missing approved generation-tokenizer counting profile",
            ));
        }
        let producer = std::str::from_utf8(&before[1].bytes)
            .map_err(|_| unavailable("producer source is not UTF-8"))?;
        let mut command = Command::new(&runtime.python);
        // Execute the already pinned source bytes, not a second path read.
        command.args(["-I", "-S", "-B", "-c",
            "import sys;__file__=sys.argv.pop(1);exec(compile(sys.argv.pop(1),__file__,'exec'))"])
            .arg(&runtime.producer).arg(producer).arg("serve")
            .arg("--artifact-root").arg(&runtime.artifact_root)
            .arg("--runtime-root").arg(&runtime.runtime_root)
            .arg("--manifest").arg(&runtime.manifest)
            .arg("--manifest-sha256").arg(selection.manifest_sha256.to_string())
            .arg("--provider-id").arg(&selection.provider_id)
            .arg("--model").arg(&selection.model).arg("--revision").arg(&selection.revision)
            .arg("--profile-sha256").arg(selection.counting_profile_sha256.to_string())
            .env_clear().env("TOKENIZERS_PARALLELISM", "false").env("HF_HUB_OFFLINE", "1");
        let (worker, observation) = worker::Worker::start_until(&mut command, deadline, cancelled)
            .map_err(|error| unavailable(error.to_string()))?;
        Ok((
            worker,
            observation,
            before.into_iter().map(|input| input.pin).collect(),
        ))
    }

    /// Begin one bounded phase diagnostic after readiness and before counting.
    /// Counts acquire the diagnostic mutex even while sampling is inactive.
    pub fn start_count_phase_diagnostics(&self) -> Result<(), ContextCompilerV2Error> {
        self.diagnostics
            .try_lock()
            .map_err(|_| unavailable("count phase diagnostic is busy or poisoned"))?
            .start()
            .map_err(unavailable)
    }

    /// Serialize retained rows after the caller has finished its count burst.
    /// The example does this after attempting checked close(); this method does
    /// not independently check lifecycle completion. A killed process can lose
    /// this in-memory prefix, and sampling has a real runtime cost.
    pub fn take_count_phase_diagnostics(
        &self,
    ) -> Result<serde_json::Value, ContextCompilerV2Error> {
        self.diagnostics
            .try_lock()
            .map_err(|_| unavailable("count phase diagnostic is busy or poisoned"))?
            .take()
            .map_err(unavailable)
    }

    fn count_complete(&self, payload: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        let call_started = Instant::now();
        let deadline = call_started + Duration::from_secs(1);
        if payload.is_empty() || payload.len() > MAX_PROVIDER_FINAL_REQUEST_BYTES_V2 {
            return Err(unavailable(
                "invalid complete generation-tokenizer input length",
            ));
        }
        std::str::from_utf8(payload)
            .map_err(|_| unavailable("generation-tokenizer input is not UTF-8"))?;
        let mut worker = self
            .worker
            .try_lock()
            .map_err(|_| unavailable("generation-tokenizer owner is busy or poisoned"))?;
        let mut diagnostics = match self.diagnostics.try_lock() {
            Ok(diagnostics) => diagnostics,
            Err(_) => {
                worker
                    .abort()
                    .map_err(|error| unavailable(error.to_string()))?;
                return Err(unavailable("count phase diagnostic is busy or poisoned"));
            }
        };
        let mut sample = diagnostics.begin(payload.len(), call_started);
        let mut counted = (|| {
            let verified = verify_host_inputs(&self.host_inputs, deadline, None);
            if let Some(sample) = &mut sample {
                sample.phase_returned(/*phase*/ 0, verified.is_ok());
            }
            verified?;
            let replied = worker
                .request(payload, deadline)
                .map_err(|error| unavailable(error.to_string()));
            if let Some(sample) = &mut sample {
                sample.phase_returned(/*phase*/ 1, replied.is_ok());
            }
            let raw = replied?;
            let verified = verify_host_inputs(&self.host_inputs, deadline, None);
            if let Some(sample) = &mut sample {
                sample.phase_returned(/*phase*/ 2, verified.is_ok());
            }
            verified?;
            let validated = (|| {
                let count: Count =
                    serde_json::from_slice(&raw).map_err(|error| unavailable(error.to_string()))?;
                let tokens = count.validate(&self.observation, payload)?;
                if Instant::now() >= deadline {
                    return Err(unavailable(
                        "generation-tokenizer count exceeded its unchanged one-second ceiling",
                    ));
                }
                Ok(tokens)
            })();
            if let Some(sample) = &mut sample {
                sample.phase_returned(/*phase*/ 3, validated.is_ok());
            }
            validated
        })();
        if let Some(sample) = sample {
            let row = sample.finish(counted.is_ok());
            let index = row.call_index;
            diagnostics.retain(row);
            // Apply the same original ceiling after retaining the sample.
            // This additional refusal can never extend the worker/session.
            if counted.is_ok() && Instant::now() >= deadline {
                diagnostics.reject_deadline(index);
                counted = Err(unavailable(
                    "generation-tokenizer count exceeded its unchanged one-second ceiling",
                ));
            }
        }
        drop(diagnostics);
        if counted.is_err() {
            worker
                .abort()
                .map_err(|error| unavailable(error.to_string()))?;
        }
        counted
    }
}

impl Count {
    fn validate(
        &self,
        expected: &Observation,
        payload: &[u8],
    ) -> Result<u64, ContextCompilerV2Error> {
        if self.schema != "hepta.generation-tokenizer-count.v1"
            || &self.binding != expected
            || self.payload_bytes != payload.len()
            || parse_digest(&self.payload_sha256)? != Digest32::of_bytes(payload)
            || self.token_count == 0
            || self.token_count > 4_000_000
        {
            return Err(unavailable(
                "generation-tokenizer response does not bind the complete input and owner",
            ));
        }
        parse_digest(&self.token_ids_sha256)?;
        Ok(self.token_count)
    }
}

impl ExactTokenizerV2 for GenerationTokenizerArtifactV1 {
    fn tokenizer_digest(&self) -> Digest32 {
        self.identity.identity_digest()
    }

    fn count_tokens(&self, payload: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        self.count_complete(payload)
    }
}

impl ExactProviderRequestTokenizerV2 for GenerationTokenizerArtifactV1 {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        Ok(self.identity.clone())
    }

    fn count_final_request_tokens(
        &self,
        payload: &[u8],
    ) -> Result<u64, ProviderRequestProofErrorV2> {
        self.count_complete(payload)
            .map_err(ProviderRequestProofErrorV2::Context)
    }
}

#[cfg(test)]
#[path = "generation_tokenizer_tests.rs"]
mod tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "generation_tokenizer_inputs_tests.rs"]
mod inputs_tests;
