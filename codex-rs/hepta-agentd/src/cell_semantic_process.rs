//! Bounded subprocess transport for the existing host invocation-provider seam.
//! Each create-only attempt runs the pinned live model adapter once. Recovery
//! reads that attempt's terminal receipt and never repeats model execution.

use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::cell_semantic_source::SemanticProcessSourceV1;
use super::cell_semantic_source::SemanticSourceExpectationV1;
use super::cell_semantic_source::SoftwarePredictionObservationV1;
use super::cell_semantic_wire::*;

/// Supplied by the host, never by an objective, model output or daemon wire.
pub struct SoftwarePredictionProcessConfigV1 {
    pub python: PathBuf,
    pub project_root: PathBuf,
    pub assets: PathBuf,
    pub assets_digest: Digest32,
    pub checkpoint: PathBuf,
    pub checkpoint_digest: Digest32,
    /// Complete imported Python package pins, including transitive helpers.
    pub source_pins: BTreeMap<PathBuf, Digest32>,
    pub maximum_elapsed: Duration,
}

pub struct SoftwarePredictionProcessV1 {
    config: SoftwarePredictionProcessConfigV1,
    encoder: SemanticEncoderIdentityV1,
    base_digest: Digest32,
    feature_width: usize,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct TerminalReceipt {
    schema: String,
    request_digest: String,
    checkpoint_digest: String,
    stdout_digest: String,
    stderr_digest: String,
    exit_code: Option<i32>,
    elapsed_nanos: u128,
    deadline_or_output_limit: bool,
}

impl SoftwarePredictionProcessV1 {
    pub fn new(config: SoftwarePredictionProcessConfigV1) -> SemanticPredictionResultV1<Self> {
        if !config.python.is_absolute()
            || !config.project_root.is_absolute()
            || !config.assets.is_absolute()
            || !config.checkpoint.is_absolute()
            || !(Duration::from_secs(1)..=Duration::from_secs(600))
                .contains(&config.maximum_elapsed)
            || !(1..=64).contains(&config.source_pins.len())
        {
            return Err("explicit bounded host Python configuration required".into());
        }
        let checkpoint = read_pinned(
            &config.checkpoint,
            config.checkpoint_digest,
            /*maximum*/ 1024 * 1024,
        )?;
        let value: serde_json::Value = serde_json::from_slice(&checkpoint)?;
        if value["schema"] != "hepta.software-pred-checkpoint.v1" || value["target"] != "goal_error"
        {
            return Err("source-bound software prediction checkpoint required".into());
        }
        let encoder: SemanticEncoderIdentityV1 =
            serde_json::from_value(value["encoder_identity"].clone())?;
        encoder.validate()?;
        let feature_width = usize::try_from(
            value["heads"][0]["feature_count"]
                .as_u64()
                .ok_or("feature width absent")?,
        )?;
        if !(1..=1024).contains(&feature_width)
            || value["heads"].as_array().map(Vec::len) != Some(2)
            || value["heads"][1]["feature_count"].as_u64() != Some(feature_width as u64)
        {
            return Err("two actual heads must share a bounded semantic feature basis".into());
        }
        let base_digest = require_digest(
            value["base_sha256"]
                .as_str()
                .ok_or("trained base identity absent")?,
        )?;
        let process = Self {
            config,
            encoder,
            base_digest,
            feature_width,
        };
        process.require_current_files()?;
        Ok(process)
    }

    fn require_current_files(&self) -> SemanticPredictionResultV1<BTreeMap<PathBuf, Vec<u8>>> {
        read_pinned(
            &self.config.assets,
            self.config.assets_digest,
            /*maximum*/ 1024 * 1024,
        )?;
        read_pinned(
            &self.config.checkpoint,
            self.config.checkpoint_digest,
            /*maximum*/ 1024 * 1024,
        )?;
        let package = Path::new("experiments/verification_cell_verify1");
        let required = [
            "__init__.py",
            "software_service.py",
            "software_backend.py",
            "torch_backend.py",
            "software_readouts.py",
            "model_heads.py",
            "model_protocol.py",
            "model_backend.py",
            "software_tasks.py",
        ];
        if required
            .iter()
            .any(|name| !self.config.source_pins.contains_key(&package.join(name)))
        {
            return Err("predictor implementation source pins incomplete".into());
        }
        let mut sources = BTreeMap::new();
        for (relative, digest) in &self.config.source_pins {
            if relative.to_str().is_none()
                || relative.is_absolute()
                || relative
                    .components()
                    .any(|part| !matches!(part, std::path::Component::Normal(_)))
            {
                return Err("source pins must remain in the explicit project root".into());
            }
            sources.insert(
                relative.clone(),
                read_pinned(
                    &self.config.project_root.join(relative),
                    *digest,
                    /*maximum*/ 512 * 1024,
                )?,
            );
        }
        Ok(sources)
    }

    /// Run from an existing host-owned parent directory. An existing attempt is
    /// never overwritten or silently retried, even when no reply was received.
    pub fn predict_in_new_directory(
        &self,
        request: SoftwareInferenceRequestV1,
        attempt: &Path,
    ) -> SemanticPredictionResultV1<SoftwarePredictionObservationV1> {
        if !attempt.is_absolute() {
            return Err("an explicit absolute attempt directory is required".into());
        }
        let mut input = request.canonical_bytes()?;
        let sources = self.require_current_files()?;
        let assets = read_pinned(
            &self.config.assets,
            self.config.assets_digest,
            /*maximum*/ 1024 * 1024,
        )?;
        let checkpoint = read_pinned(
            &self.config.checkpoint,
            self.config.checkpoint_digest,
            /*maximum*/ 1024 * 1024,
        )?;
        let request_digest = Digest32::of_bytes(&input);
        std::fs::create_dir(attempt)?;
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(attempt, std::fs::Permissions::from_mode(0o700))?;
        }
        File::open(attempt.parent().ok_or("attempt parent absent")?)?.sync_all()?;
        input.push(b'\n');
        write_new(&attempt.join("request.json"), &input)?;
        // Execute exactly the already-read verified source bytes. Concurrent
        // changes in the shared development checkout cannot affect this child.
        let package = attempt.join("package");
        std::fs::create_dir(&package)?;
        for (relative, bytes) in sources {
            let path = package.join(relative);
            std::fs::create_dir_all(path.parent().ok_or("source package parent absent")?)?;
            write_new(&path, &bytes)?;
        }
        let namespace = package.join("experiments/__init__.py");
        if !namespace.exists() {
            write_new(
                &namespace,
                b"\"\"\"Isolated native inference package namespace.\"\"\"\n",
            )?;
        }
        for relative in self.config.source_pins.keys() {
            let mut directory = package
                .join(relative)
                .parent()
                .ok_or("source parent absent")?
                .to_path_buf();
            while directory.starts_with(&package) {
                File::open(&directory)?.sync_all()?;
                if !directory.pop() {
                    break;
                }
            }
        }
        write_new(&attempt.join("assets.json"), &assets)?;
        write_new(&attempt.join("checkpoint.json"), &checkpoint)?;
        File::open(attempt)?.sync_all()?;
        let stdout = private_new(&attempt.join("stdout.json"))?;
        let stderr = private_new(&attempt.join("stderr.log"))?;
        let journal = attempt.join("source-journal");
        let session = format!("native:{request_digest}");
        let started = Instant::now();
        let mut child = Command::new(&self.config.python)
            .args([
                "-B",
                "-m",
                "experiments.verification_cell_verify1.software_service",
                "serve",
                "--directory",
            ])
            .arg(&journal)
            .arg("--session-id")
            .arg(session)
            .arg("--assets")
            .arg(attempt.join("assets.json"))
            .arg("--assets-sha")
            .arg(self.config.assets_digest.to_string())
            .arg("--checkpoint")
            .arg(attempt.join("checkpoint.json"))
            .arg("--checkpoint-sha")
            .arg(self.config.checkpoint_digest.to_string())
            .args(["--device", "cpu"])
            .current_dir(package)
            .env_remove("PYTHONPATH")
            .stdin(Stdio::from(File::open(attempt.join("request.json"))?))
            .stdout(Stdio::from(stdout.try_clone()?))
            .stderr(Stdio::from(stderr.try_clone()?))
            .spawn()?;
        let mut limit = false;
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            if started.elapsed() >= self.config.maximum_elapsed
                || stdout.metadata()?.len() > 256 * 1024
                || stderr.metadata()?.len() > 64 * 1024
            {
                limit = true;
                child.kill()?;
                break child.wait()?;
            }
            std::thread::sleep(Duration::from_millis(10));
        };
        stdout.sync_all()?;
        stderr.sync_all()?;
        let elapsed_nanos = started.elapsed().as_nanos();
        // Streaming file hashes preserve an over-limit terminal attempt without
        // loading or clipping its output. Only bounded successful replies decode.
        let receipt = TerminalReceipt {
            schema: "hepta.agentd.semantic-process-terminal.v1".into(),
            request_digest: request_digest.to_string(),
            checkpoint_digest: self.config.checkpoint_digest.to_string(),
            stdout_digest: file_digest(&attempt.join("stdout.json"))?.to_string(),
            stderr_digest: file_digest(&attempt.join("stderr.log"))?.to_string(),
            exit_code: status.code(),
            elapsed_nanos,
            deadline_or_output_limit: limit,
        };
        write_new(
            &attempt.join("terminal.json"),
            &serde_json::to_vec(&receipt)?,
        )?;
        File::open(attempt)?.sync_all()?;
        self.recover_completed(request, attempt)
    }

    /// Exact terminal readback. Missing, failed, changed or oversized replies
    /// remain refused; this method has no process-spawn branch.
    pub fn recover_completed(
        &self,
        request: SoftwareInferenceRequestV1,
        attempt: &Path,
    ) -> SemanticPredictionResultV1<SoftwarePredictionObservationV1> {
        // Recovery validates the original private package, not a later mutable
        // checkout. It never loads Python or executes a replacement backend.
        for (relative, digest) in &self.config.source_pins {
            read_pinned(
                &attempt.join("package").join(relative),
                *digest,
                /*maximum*/ 512 * 1024,
            )?;
        }
        if !self
            .config
            .source_pins
            .contains_key(Path::new("experiments/__init__.py"))
            && read_bounded(
                &attempt.join("package/experiments/__init__.py"),
                /*maximum*/ 128,
            )? != b"\"\"\"Isolated native inference package namespace.\"\"\"\n"
        {
            return Err("original private package namespace changed".into());
        }
        read_pinned(
            &attempt.join("assets.json"),
            self.config.assets_digest,
            /*maximum*/ 1024 * 1024,
        )?;
        read_pinned(
            &attempt.join("checkpoint.json"),
            self.config.checkpoint_digest,
            /*maximum*/ 1024 * 1024,
        )?;
        let receipt: TerminalReceipt = serde_json::from_slice(&read_bounded(
            &attempt.join("terminal.json"),
            /*maximum*/ 4096,
        )?)?;
        let mut original = request.canonical_bytes()?;
        let request_digest = Digest32::of_bytes(&original);
        original.push(b'\n');
        if receipt.schema != "hepta.agentd.semantic-process-terminal.v1"
            || receipt.exit_code != Some(0)
            || receipt.deadline_or_output_limit
            || receipt.elapsed_nanos == 0
            || require_digest(&receipt.request_digest)? != request_digest
            || require_digest(&receipt.checkpoint_digest)? != self.config.checkpoint_digest
            || read_bounded(&attempt.join("request.json"), /*maximum*/ 65536)? != original
        {
            return Err("original semantic attempt is not a completed matching execution".into());
        }
        let response = read_pinned(
            &attempt.join("stdout.json"),
            require_digest(&receipt.stdout_digest)?,
            /*maximum*/ 256 * 1024,
        )?;
        read_pinned(
            &attempt.join("stderr.log"),
            require_digest(&receipt.stderr_digest)?,
            /*maximum*/ 64 * 1024,
        )?;
        let source = read_bounded(
            &attempt.join("source-journal/operations.jsonl"),
            /*maximum*/ 512 * 1024,
        )?;
        let plan = read_bounded(
            &attempt.join("source-journal/plan.json"),
            /*maximum*/ 64 * 1024,
        )?;
        let plan_value: serde_json::Value = serde_json::from_slice(&plan)?;
        for name in [
            "software_service.py",
            "software_backend.py",
            "torch_backend.py",
            "model_heads.py",
            "software_readouts.py",
        ] {
            let expected = self
                .config
                .source_pins
                .get(&Path::new("experiments/verification_cell_verify1").join(name))
                .ok_or("original package source pin absent")?;
            if plan_value["source_sha256"][name].as_str() != Some(expected.to_string().as_str()) {
                return Err("original service plan differs from the actual staged source".into());
            }
        }
        SoftwarePredictionObservationV1::from_completed_process(
            request,
            SemanticSourceExpectationV1 {
                encoder: &self.encoder,
                checkpoint: self.config.checkpoint_digest,
                base: self.base_digest,
                width: self.feature_width,
                implementation_manifest: &public_canonical_bytes(&serde_json::to_value(
                    self.config
                        .source_pins
                        .iter()
                        .map(|(path, digest)| {
                            let path = path.to_str().ok_or("source pin path is not UTF-8")?;
                            Ok((path.to_owned(), digest.to_string()))
                        })
                        .collect::<std::result::Result<BTreeMap<_, _>, &'static str>>()?,
                )?)?,
            },
            SemanticProcessSourceV1 {
                response: &response,
                operations: &source,
                plan: &plan,
                elapsed_nanos: receipt.elapsed_nanos,
            },
        )
    }
}

pub(crate) fn private_new(path: &Path) -> std::io::Result<File> {
    use std::os::unix::fs::OpenOptionsExt;
    OpenOptions::new()
        .write(true)
        .read(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
}

pub(crate) fn write_new(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut file = private_new(path)?;
    file.write_all(bytes)?;
    file.sync_all()
}

pub(crate) fn read_bounded(path: &Path, maximum: u64) -> SemanticPredictionResultV1<Vec<u8>> {
    let metadata = std::fs::symlink_metadata(path)?;
    if !metadata.file_type().is_file() || metadata.len() > maximum {
        return Err("bounded regular source file required".into());
    }
    let mut bytes = Vec::new();
    File::open(path)?
        .take(maximum + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err("source grew beyond its bound".into());
    }
    Ok(bytes)
}

pub(crate) fn read_pinned(
    path: &Path,
    digest: Digest32,
    maximum: u64,
) -> SemanticPredictionResultV1<Vec<u8>> {
    let bytes = read_bounded(path, maximum)?;
    if Digest32::of_bytes(&bytes) != digest {
        return Err("current source file differs from its exact pin".into());
    }
    Ok(bytes)
}

fn file_digest(path: &Path) -> SemanticPredictionResultV1<Digest32> {
    use sha2::Digest;
    let mut file = File::open(path)?;
    let mut hash = sha2::Sha256::new();
    let mut buffer = [0_u8; 8192];
    loop {
        let n = file.read(&mut buffer)?;
        if n == 0 {
            break;
        }
        hash.update(&buffer[..n]);
    }
    Ok(Digest32::from_array(hash.finalize().into()))
}

#[path = "cell_semantic_retained_process.rs"]
pub(crate) mod retained;
pub use retained::RetainedSoftwarePredictionProcessV1;
