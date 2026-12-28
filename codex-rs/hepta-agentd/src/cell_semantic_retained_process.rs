//! Retained-descriptor live prediction using one canonical invocation window.
//! Existing attempts are read-only recovery; no failure starts a replacement child.

use std::collections::BTreeMap;
use std::ffi::OsStr;
use std::fs::File;
use std::os::fd::AsRawFd;
use std::os::unix::process::CommandExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::SoftwarePredictionProcessConfigV1;
use crate::AgentdIntelligenceInvocationContextV1;
use crate::SemanticEncoderIdentityV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_source::SemanticProcessSourceV1;
use crate::cell_semantic_source::SemanticSourceExpectationV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::cell_semantic_wire::require_digest;

#[path = "cell_semantic_retained_files.rs"]
mod files;
pub(crate) use files::Directory;
use files::HeldFile;

const PACKAGE: &str = "experiments/verification_cell_verify1";
const REQUIRED: [&str; 9] = [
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

/// Host configuration with original input descriptors. No model or source path
/// can be selected by a daemon request. Construction does not execute Python.
pub struct RetainedSoftwarePredictionProcessV1 {
    config: SoftwarePredictionProcessConfigV1,
    sources: BTreeMap<PathBuf, HeldFile>,
    assets: HeldFile,
    checkpoint: HeldFile,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct RetainedTerminal {
    schema: String,
    original_run_start: String,
    request_digest: String,
    original_assets_digest: String,
    staged_assets_digest: String,
    checkpoint_digest: String,
    implementation_digest: String,
    stdout_digest: String,
    stderr_digest: String,
    exit_code: Option<i32>,
    elapsed_nanos: u128,
    deadline_or_output_limit: bool,
}

impl RetainedSoftwarePredictionProcessV1 {
    pub fn new(config: SoftwarePredictionProcessConfigV1) -> SemanticPredictionResultV1<Self> {
        if !config.python.is_absolute()
            || !config.project_root.is_absolute()
            || !config.assets.is_absolute()
            || !config.checkpoint.is_absolute()
            || !(Duration::from_secs(1)..=Duration::from_secs(600))
                .contains(&config.maximum_elapsed)
            || config.source_pins.len() != REQUIRED.len()
            || REQUIRED.iter().any(|name| {
                !config
                    .source_pins
                    .contains_key(&Path::new(PACKAGE).join(name))
            })
            || config.assets_digest.is_zero()
            || config.checkpoint_digest.is_zero()
            || config.source_pins.values().any(|digest| digest.is_zero())
        {
            return Err("explicit complete retained predictor configuration required".into());
        }
        let project = Directory::open(&config.project_root)?;
        let mut sources = BTreeMap::new();
        for relative in config.source_pins.keys() {
            sources.insert(relative.clone(), project.relative_file(relative)?);
        }
        let assets = absolute_file(&config.assets)?;
        let checkpoint = absolute_file(&config.checkpoint)?;
        Ok(Self {
            config,
            sources,
            assets,
            checkpoint,
        })
    }

    pub(crate) fn predict(
        &self,
        context: &AgentdIntelligenceInvocationContextV1,
        request: SoftwareInferenceRequestV1,
        attempts: &Directory,
    ) -> SemanticPredictionResultV1<SoftwarePredictionObservationV1> {
        context.require_writer()?;
        attempts.require_private()?;
        let mut input = request.canonical_bytes()?;
        if input.len() >= 65_536 {
            return Err("bounded original semantic request required".into());
        }
        let request_digest = Digest32::of_bytes(&input);
        let implementation = self.implementation()?;
        let mut binding = b"hepta.agentd.retained-semantic-attempt.v1\0".to_vec();
        for digest in [
            context.record_binding(),
            request_digest,
            self.config.checkpoint_digest,
            self.config.assets_digest,
            Digest32::of_bytes(&implementation),
        ] {
            binding.extend_from_slice(digest.as_array());
        }
        let name = Digest32::of_bytes(&binding).to_string();
        let exists = attempts.contains(OsStr::new(&name))?;
        let attempt = if exists {
            attempts.child(OsStr::new(&name))?
        } else {
            attempts.create_child(OsStr::new(&name))?
        };
        attempt.require_private()?;
        // Exclusive ownership remains held through actual child completion and
        // readback. An incomplete attempt is never rerun.
        let lock = if exists {
            attempt.open_file(OsStr::new("owner.lock"))?
        } else {
            attempt.new_file(OsStr::new("owner.lock"))?.seal()?
        };
        let lease = AttemptLease::acquire(lock)?;
        if !exists {
            input.push(b'\n');
            self.execute(context, &attempt, &input, request_digest, &implementation)?;
        }
        lease.original.require_current()?;
        let result = self.recover(context, request, &attempt, &implementation);
        lease.original.require_current()?;
        result
    }

    fn implementation(&self) -> SemanticPredictionResultV1<Vec<u8>> {
        public_canonical_bytes(&serde_json::to_value(
            self.config
                .source_pins
                .iter()
                .map(|(path, digest)| {
                    Ok((
                        path.to_str().ok_or("non-UTF8 predictor source")?.to_owned(),
                        digest.to_string(),
                    ))
                })
                .collect::<Result<BTreeMap<_, _>, &str>>()?,
        )?)
    }

    fn execute(
        &self,
        context: &AgentdIntelligenceInvocationContextV1,
        attempt: &Directory,
        input: &[u8],
        request_digest: Digest32,
        implementation: &[u8],
    ) -> SemanticPredictionResultV1<()> {
        context.require_live()?;
        let input_file = attempt.write_new(OsStr::new("request.json"), input)?;
        let checkpoint = self.checkpoint.read(/*maximum*/ 1024 * 1024, context)?;
        if Digest32::of_bytes(&checkpoint) != self.config.checkpoint_digest {
            return Err("original checkpoint changed".into());
        }
        attempt.write_new(OsStr::new("checkpoint.json"), &checkpoint)?;
        let package = attempt.create_child(OsStr::new("package"))?;
        let experiments = package.create_child(OsStr::new("experiments"))?;
        experiments.write_new(
            OsStr::new("__init__.py"),
            b"\"\"\"Isolated native inference package namespace.\"\"\"\n",
        )?;
        let code = experiments.create_child(OsStr::new("verification_cell_verify1"))?;
        let mut staged = Vec::new();
        for (path, source) in &self.sources {
            let bytes = source.read(/*maximum*/ 512 * 1024, context)?;
            if Digest32::of_bytes(&bytes) != self.config.source_pins[path] {
                return Err("retained implementation source changed".into());
            }
            staged.push(code.write_new(path.file_name().ok_or("source filename absent")?, &bytes)?);
        }
        let assets = self.assets.read(/*maximum*/ 1024 * 1024, context)?;
        if Digest32::of_bytes(&assets) != self.config.assets_digest {
            return Err("original assets manifest changed".into());
        }
        let mut value: serde_json::Value = serde_json::from_slice(&assets)?;
        let models = attempt.create_child(OsStr::new("models"))?;
        let mut immutable_directories = vec![package.clone(), experiments, code, models.clone()];
        stage_models(
            &mut value,
            &models,
            &mut staged,
            &mut immutable_directories,
            context,
        )?;
        let staged_assets = serde_json::to_vec(&value)?;
        let staged_assets_digest = Digest32::of_bytes(&staged_assets);
        staged.push(attempt.write_new(OsStr::new("assets.json"), &staged_assets)?);
        staged.push(attempt.open_file(OsStr::new("checkpoint.json"))?);
        let stdout = attempt.new_file(OsStr::new("stdout.json"))?;
        let stderr = attempt.new_file(OsStr::new("stderr.log"))?;
        let journal_parent = attempt.create_child(OsStr::new("journal"))?;
        // The child creates only journal/source-journal. All package/model
        // directories and the attempt's immediate entries are frozen before spawn.
        immutable_directories.push(attempt.clone());
        let seals = immutable_directories
            .iter()
            .map(Directory::seal_directory)
            .collect::<SemanticPredictionResultV1<Vec<_>>>()?;
        context.require_writer()?;
        let package_fd = Arc::clone(&package.file);
        let mut command = Command::new(&self.config.python);
        command
            .args([
                "-B",
                "-m",
                "experiments.verification_cell_verify1.software_service",
                "serve",
                "--directory",
                "../journal/source-journal",
                "--session-id",
            ])
            .arg(format!("native:{request_digest}"))
            .args(["--assets", "../assets.json", "--assets-sha"])
            .arg(staged_assets_digest.to_string())
            .args(["--checkpoint", "../checkpoint.json", "--checkpoint-sha"])
            .arg(self.config.checkpoint_digest.to_string())
            .args(["--device", "cpu"])
            .env_remove("PYTHONPATH")
            .env_remove("PYTHONHOME")
            .stdin(input_file.stdio()?)
            .stdout(Stdio::from(stdout.file.try_clone()?))
            .stderr(Stdio::from(stderr.file.try_clone()?));
        // SAFETY: fchdir is async-signal-safe. The closure only uses the held
        // directory descriptor, retained until spawn returns, and allocates nothing.
        unsafe {
            command.pre_exec(move || {
                if libc::fchdir(package_fd.as_raw_fd()) == 0 {
                    Ok(())
                } else {
                    Err(std::io::Error::last_os_error())
                }
            });
        }
        let started = Instant::now();
        let configured = started
            .checked_add(self.config.maximum_elapsed)
            .ok_or("predictor cutoff overflow")?;
        let deadline = context.deadline().min(configured);
        let mut child = ChildCustody(command.spawn()?);
        let (status, limited) = loop {
            if let Some(status) = child.0.try_wait()? {
                break (status, false);
            }
            if Instant::now() >= deadline
                || context.require_live().is_err()
                || stdout.file.metadata()?.len() > 256 * 1024
                || stderr.file.metadata()?.len() > 64 * 1024
            {
                child.0.kill()?;
                break (child.0.wait()?, true);
            }
            std::thread::sleep(Duration::from_millis(10));
        };
        stdout.file.sync_all()?;
        stderr.file.sync_all()?;
        stdout.require_current()?;
        stderr.require_current()?;
        for seal in &seals {
            seal.require_current()?;
        }
        for file in &staged {
            file.require_current()?;
        }
        journal_parent.require_current()?;
        // Bounded failures leave an immutable attempt even when the original
        // window has elapsed; recovery never spawns from a missing terminal.
        if limited || context.require_live().is_err() {
            return Err("original semantic invocation cutoff or output limit reached".into());
        }
        let out = stdout.seal()?.read(/*maximum*/ 256 * 1024, context)?;
        let err = stderr.seal()?.read(/*maximum*/ 64 * 1024, context)?;
        let terminal = RetainedTerminal {
            schema: "hepta.agentd.retained-semantic-terminal.v1".into(),
            original_run_start: context.record_binding().to_string(),
            request_digest: request_digest.to_string(),
            original_assets_digest: self.config.assets_digest.to_string(),
            staged_assets_digest: staged_assets_digest.to_string(),
            checkpoint_digest: self.config.checkpoint_digest.to_string(),
            implementation_digest: Digest32::of_bytes(implementation).to_string(),
            stdout_digest: Digest32::of_bytes(&out).to_string(),
            stderr_digest: Digest32::of_bytes(&err).to_string(),
            exit_code: status.code(),
            elapsed_nanos: started.elapsed().as_nanos(),
            deadline_or_output_limit: limited,
        };
        attempt.write_new(OsStr::new("terminal.json"), &serde_json::to_vec(&terminal)?)?;
        context.require_live()?;
        Ok(())
    }

    fn recover(
        &self,
        context: &AgentdIntelligenceInvocationContextV1,
        request: SoftwareInferenceRequestV1,
        attempt: &Directory,
        implementation: &[u8],
    ) -> SemanticPredictionResultV1<SoftwarePredictionObservationV1> {
        context.require_writer()?;
        let read = |path: &str, maximum| {
            attempt
                .relative_file(Path::new(path))?
                .read(maximum, context)
        };
        let terminal: RetainedTerminal = serde_json::from_slice(&read("terminal.json", 4096)?)?;
        let mut input = request.canonical_bytes()?;
        let digest = Digest32::of_bytes(&input);
        input.push(b'\n');
        if terminal.schema != "hepta.agentd.retained-semantic-terminal.v1"
            || terminal.original_run_start != context.record_binding().to_string()
            || terminal.request_digest != digest.to_string()
            || terminal.original_assets_digest != self.config.assets_digest.to_string()
            || terminal.checkpoint_digest != self.config.checkpoint_digest.to_string()
            || terminal.implementation_digest != Digest32::of_bytes(implementation).to_string()
            || terminal.exit_code != Some(0)
            || terminal.deadline_or_output_limit
            || terminal.elapsed_nanos == 0
            || terminal.elapsed_nanos > self.config.maximum_elapsed.as_nanos()
            || read("request.json", 65_536)? != input
        {
            return Err("same completed original RunStart attempt required".into());
        }
        for (relative, expected) in &self.config.source_pins {
            let source = attempt
                .relative_file(&Path::new("package").join(relative))?
                .read(/*maximum*/ 512 * 1024, context)?;
            if Digest32::of_bytes(&source) != *expected {
                return Err("staged source changed".into());
            }
        }
        if read("package/experiments/__init__.py", 128)?
            != b"\"\"\"Isolated native inference package namespace.\"\"\"\n"
        {
            return Err("staged package namespace changed".into());
        }
        let checkpoint = read("checkpoint.json", 1024 * 1024)?;
        let assets = read("assets.json", 1024 * 1024)?;
        if Digest32::of_bytes(&checkpoint) != self.config.checkpoint_digest
            || Digest32::of_bytes(&assets) != require_digest(&terminal.staged_assets_digest)?
        {
            return Err("staged model contract changed".into());
        }
        let value: serde_json::Value = serde_json::from_slice(&checkpoint)?;
        if value["schema"] != "hepta.software-pred-checkpoint.v1" || value["target"] != "goal_error"
        {
            return Err("source-bound prediction checkpoint required".into());
        }
        let encoder: SemanticEncoderIdentityV1 =
            serde_json::from_value(value["encoder_identity"].clone())?;
        encoder.validate()?;
        let width = usize::try_from(
            value["heads"][0]["feature_count"]
                .as_u64()
                .ok_or("feature width absent")?,
        )?;
        if !(1..=1024).contains(&width)
            || value["heads"].as_array().map(Vec::len) != Some(2)
            || value["heads"][1]["feature_count"].as_u64() != Some(width as u64)
        {
            return Err("two same-width bounded actual heads required".into());
        }
        let response = read("stdout.json", 256 * 1024)?;
        let stderr = read("stderr.log", 64 * 1024)?;
        if Digest32::of_bytes(&response) != require_digest(&terminal.stdout_digest)?
            || Digest32::of_bytes(&stderr) != require_digest(&terminal.stderr_digest)?
        {
            return Err("original output changed".into());
        }
        let operations = read("journal/source-journal/operations.jsonl", 512 * 1024)?;
        let plan = read("journal/source-journal/plan.json", 64 * 1024)?;
        let plan_value: serde_json::Value = serde_json::from_slice(&plan)?;
        if plan_value["assets_sha256"].as_str() != Some(terminal.staged_assets_digest.as_str())
            || plan_value["checkpoint_sha256"].as_str() != Some(terminal.checkpoint_digest.as_str())
            || plan_value["session_id"].as_str() != Some(format!("native:{digest}").as_str())
        {
            return Err("actual private process plan changed".into());
        }
        for name in [
            "software_service.py",
            "software_backend.py",
            "torch_backend.py",
            "model_heads.py",
            "software_readouts.py",
        ] {
            if plan_value["source_sha256"][name].as_str()
                != Some(
                    self.config.source_pins[&Path::new(PACKAGE).join(name)]
                        .to_string()
                        .as_str(),
                )
            {
                return Err("actual process used another implementation".into());
            }
        }
        context.require_live()?;
        SoftwarePredictionObservationV1::from_completed_process(
            request,
            SemanticSourceExpectationV1 {
                encoder: &encoder,
                checkpoint: self.config.checkpoint_digest,
                base: require_digest(
                    value["base_sha256"]
                        .as_str()
                        .ok_or("base identity absent")?,
                )?,
                width,
                implementation_manifest: implementation,
            },
            SemanticProcessSourceV1 {
                response: &response,
                operations: &operations,
                plan: &plan,
                elapsed_nanos: terminal.elapsed_nanos,
            },
        )
    }
}

fn absolute_file(path: &Path) -> SemanticPredictionResultV1<HeldFile> {
    Directory::open(path.parent().ok_or("input parent absent")?)?
        .open_file(path.file_name().ok_or("input name absent")?)
}

fn stage_models(
    manifest: &mut serde_json::Value,
    models: &Directory,
    staged: &mut Vec<HeldFile>,
    directories: &mut Vec<Directory>,
    context: &AgentdIntelligenceInvocationContextV1,
) -> SemanticPredictionResultV1<()> {
    if manifest["schema"] != "hepta.verify1.model-preparation.v1" || manifest["status"] != "READY" {
        return Err("complete pinned model preparation required".into());
    }
    let rows = manifest["models"]
        .as_array_mut()
        .ok_or("model rows absent")?;
    if rows.len() != 2 {
        return Err("two pinned model sources required".into());
    }
    let allowed = [
        "model.safetensors",
        "config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "generation_config.json",
        "special_tokens_map.json",
        "vocab.json",
        "merges.txt",
        "LICENSE",
        "README.md",
    ];
    let mut total = 0_u64;
    for (index, row) in rows.iter_mut().enumerate() {
        let source = Directory::open(Path::new(
            row["directory"]
                .as_str()
                .ok_or("model source directory absent")?,
        ))?;
        let name = format!("model-{index}");
        let destination = models.create_child(OsStr::new(&name))?;
        let entries = row["files"].as_array().ok_or("model files absent")?;
        let mut seen = std::collections::BTreeSet::new();
        let mut verified = std::collections::BTreeSet::new();
        for entry in entries {
            let name = entry["filename"].as_str().ok_or("model filename absent")?;
            if !allowed.contains(&name) || !seen.insert(name.to_owned()) {
                return Err("unexpected or repeated model file".into());
            }
            if entry["status"] == "OPTIONAL_404" {
                if [
                    "model.safetensors",
                    "config.json",
                    "tokenizer.json",
                    "tokenizer_config.json",
                ]
                .contains(&name)
                    || entry["http_status"].as_u64() != Some(404)
                    || source.contains(OsStr::new(name))?
                {
                    return Err("optional missing file differs from the pinned source".into());
                }
                continue;
            }
            if entry["status"] != "VERIFIED" {
                return Err("unverified model file".into());
            }
            let size = entry["bytes"].as_u64().ok_or("model file size absent")?;
            total = total.checked_add(size).ok_or("model total overflow")?;
            if size > 8 * 1024 * 1024 * 1024 || total > 16 * 1024 * 1024 * 1024 {
                return Err("bounded model preparation exceeded".into());
            }
            let digest = require_digest(entry["sha256"].as_str().ok_or("model digest absent")?)?;
            if let Some(expected) = entry["expected_lfs_sha256"].as_str()
                && require_digest(expected)? != digest
            {
                return Err("prepared model content identity changed".into());
            }
            staged.push(source.open_file(OsStr::new(name))?.copy_pinned(
                &destination,
                OsStr::new(name),
                digest,
                size,
                context,
            )?);
            verified.insert(name.to_owned());
        }
        if [
            "model.safetensors",
            "config.json",
            "tokenizer.json",
            "tokenizer_config.json",
        ]
        .iter()
        .any(|name| !verified.contains(*name))
        {
            return Err("required model file absent".into());
        }
        let expected_visible = verified.iter().map(PathBuf::from).collect();
        if source.visible_regular_files(/*maximum_entries*/ 128, context)? != expected_visible {
            return Err("unmanifested original model files".into());
        }
        // The original Python verifier still checks every declared file and
        // model revision. Only its private directory location changes.
        row["directory"] = serde_json::Value::String(format!("../models/model-{index}"));
        directories.push(destination);
    }
    Ok(())
}

struct AttemptLease {
    original: HeldFile,
    file: Arc<File>,
}
impl AttemptLease {
    fn acquire(original: HeldFile) -> SemanticPredictionResultV1<Self> {
        let file = original.stdio_file()?;
        // SAFETY: this File owns the fd, retained until the guard is dropped.
        if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
            return Err(std::io::Error::last_os_error().into());
        }
        original.require_current()?;
        Ok(Self { original, file })
    }
}
impl Drop for AttemptLease {
    fn drop(&mut self) {
        // SAFETY: the owned fd is alive for this final unlock.
        unsafe {
            libc::flock(self.file.as_raw_fd(), libc::LOCK_UN);
        }
    }
}

struct ChildCustody(Child);
impl Drop for ChildCustody {
    fn drop(&mut self) {
        if !matches!(self.0.try_wait(), Ok(Some(_))) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }
}

#[cfg(test)]
#[path = "cell_semantic_retained_tests.rs"]
pub(crate) mod tests;
