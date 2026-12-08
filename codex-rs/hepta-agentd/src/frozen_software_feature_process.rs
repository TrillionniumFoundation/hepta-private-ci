//! Normal create-only host execution of the feature-only Qwen protocol.
//! Reopening reads original terminal/source bytes; it has no spawn fallback.
use crate::{FrozenSoftwareFeatureBasisV1, FrozenSoftwareFeaturesV1, SemanticPredictionResultV1 as Result, SoftwareInferenceRequestV1};
use crate::cell_semantic_process::{private_new, read_bounded, read_pinned, write_new};
use crate::cell_semantic_wire::public_canonical_bytes;
use codex_hepta_types::Digest32;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::fs::File;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::process::ExitStatusExt;
use std::path::{Component, Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

#[path = "frozen_software_feature_process_recovery.rs"]
mod recovery;

const BOOTSTRAP: &str = "import runpy,sys;sys.path.insert(0,sys.argv.pop(1));runpy.run_module('experiments.verification_cell_verify1.software_feature_service',run_name='__main__')";
const NAMESPACE: &[u8] = b"\"\"\"Isolated native frozen-feature package namespace.\"\"\"\n";
const REQUIRED: [&str; 7] = ["software_feature_service.py", "software_backend.py", "torch_backend.py", "model_backend.py", "model_protocol.py", "software_tasks.py", "__init__.py"];

#[derive(Clone, Copy)]
pub enum FrozenFeatureDeviceV1 { Cpu, Cuda }
impl FrozenFeatureDeviceV1 {
    fn argument(self) -> &'static str { match self { Self::Cpu => "cpu", Self::Cuda => "cuda" } }
}

pub struct FrozenSoftwareFeatureProcessConfigV1 {
    pub python: PathBuf, pub project_root: PathBuf,
    pub assets: PathBuf, pub assets_digest: Digest32,
    pub basis: PathBuf, pub basis_digest: Digest32,
    pub source_pins: BTreeMap<PathBuf, Digest32>,
    pub device: FrozenFeatureDeviceV1, pub maximum_elapsed: Duration,
}
pub struct FrozenSoftwareFeatureProcessV1 {
    config: FrozenSoftwareFeatureProcessConfigV1,
    basis: FrozenSoftwareFeatureBasisV1,
    source_manifest: Vec<u8>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Terminal {
    schema: String, request_sha256: String, basis_sha256: String, assets_sha256: String,
    implementation_manifest_sha256: String, bootstrap_sha256: String,
    device: String, maximum_elapsed_nanos: u128,
    stdout_sha256: String, stderr_sha256: String,
    pid: u32, exit_code: Option<i32>, signal: Option<i32>,
    preparation_elapsed_nanos: u128, process_elapsed_nanos: u128,
    refusal: Option<String>,
}

struct RunningChild { child: Child, reaped: bool }
impl Drop for RunningChild {
    fn drop(&mut self) {
        if !self.reaped { let _ = self.child.kill(); let _ = self.child.wait(); }
    }
}

impl FrozenSoftwareFeatureProcessV1 {
    pub fn new(config: FrozenSoftwareFeatureProcessConfigV1) -> Result<Self> {
        if !config.basis.is_absolute() { return Err("absolute original basis path required".into()); }
        let bytes = read_pinned(&config.basis,config.basis_digest,64*1024)?;
        let value = Self::configured(config, &bytes)?;
        value.current_files()?;
        Ok(value)
    }

    /// Construct a recovery reader from the original private attempt. Mutable
    /// checkout/assets paths are not opened, and no process is launched.
    pub fn open_original(config: FrozenSoftwareFeatureProcessConfigV1, attempt: &Path) -> Result<Self> {
        if !attempt.is_absolute() { return Err("absolute original feature attempt required".into()); }
        let bytes = read_pinned(&attempt.join("basis.json"),config.basis_digest,64*1024)?;
        Self::configured(config, &bytes)
    }

    fn configured(config: FrozenSoftwareFeatureProcessConfigV1, bytes: &[u8]) -> Result<Self> {
        if [&config.python,&config.project_root,&config.assets,&config.basis].iter().any(|path| !path.is_absolute())
            || !(Duration::from_secs(1)..=Duration::from_secs(600)).contains(&config.maximum_elapsed)
            || !(7..=64).contains(&config.source_pins.len()) {
            return Err("absolute bounded host-owned feature configuration required".into());
        }
        let package = Path::new("experiments/verification_cell_verify1");
        if REQUIRED.iter().any(|name| !config.source_pins.contains_key(&package.join(name))) {
            return Err("complete frozen feature implementation closure required".into());
        }
        let mut manifest = BTreeMap::new();
        for (path,digest) in &config.source_pins {
            if path.is_absolute() || path.components().any(|part| !matches!(part,Component::Normal(_)))
                || path.extension().and_then(|name| name.to_str()) != Some("py") || digest.is_zero() {
                return Err("normal relative immutable Python source pins required".into());
            }
            manifest.insert(path.to_str().ok_or("UTF8 Python source path required")?.to_owned(),digest.to_string());
        }
        let basis = FrozenSoftwareFeatureBasisV1::from_original_bytes(bytes,config.basis_digest)?;
        let value = Self { config,basis,source_manifest:public_canonical_bytes(&serde_json::to_value(manifest)?)? };
        Ok(value)
    }

    pub fn basis(&self) -> &FrozenSoftwareFeatureBasisV1 { &self.basis }
    pub(crate) fn implementation_pins(&self) -> &BTreeMap<PathBuf,Digest32> { &self.config.source_pins }
    fn current_files(&self) -> Result<BTreeMap<PathBuf, Vec<u8>>> {
        read_pinned(&self.config.assets,self.config.assets_digest,1024*1024)?;
        read_pinned(&self.config.basis,self.config.basis_digest,64*1024)?;
        self.config.source_pins.iter().map(|(path,digest)|Ok((path.clone(),read_pinned(&self.config.project_root.join(path),*digest,512*1024)?))).collect()
    }

    /// A genuine new feature request. This method grants no training/effect
    /// authority and does not read or accept old learned predictor parameters.
    pub fn execute_once(&self, request: SoftwareInferenceRequestV1, attempt: &Path) -> Result<FrozenSoftwareFeaturesV1> {
        if !attempt.is_absolute() { return Err("absolute new original feature attempt required".into()); }
        let preparation = Instant::now();
        let request_bytes = request.canonical_bytes()?;
        let sources = self.current_files()?;
        let assets = read_pinned(&self.config.assets,self.config.assets_digest,1024*1024)?;
        std::fs::create_dir(attempt)?;
        std::fs::set_permissions(attempt,std::fs::Permissions::from_mode(0o700))?;
        File::open(attempt.parent().ok_or("original attempt parent absent")?)?.sync_all()?;
        let mut input = request_bytes.clone(); input.push(b'\n');
        write_new(&attempt.join("request.json"),&input)?;
        write_new(&attempt.join("basis.json"),self.basis.original_bytes())?;
        write_new(&attempt.join("assets.json"),&assets)?;
        write_new(&attempt.join("source-manifest.json"),&self.source_manifest)?;
        write_new(&attempt.join("bootstrap.py"),BOOTSTRAP.as_bytes())?;
        let package = attempt.join("package");
        std::fs::create_dir(&package)?;
        for (relative,bytes) in sources {
            let path = package.join(relative);
            std::fs::create_dir_all(path.parent().ok_or("Python source parent absent")?)?;
            write_new(&path,&bytes)?;
        }
        let namespace = package.join("experiments/__init__.py");
        if !namespace.exists() { write_new(&namespace,NAMESPACE)?; }
        for relative in self.config.source_pins.keys() {
            let mut directory = package.join(relative).parent().ok_or("source directory absent")?.to_path_buf();
            while directory.starts_with(&package) {
                std::fs::set_permissions(&directory,std::fs::Permissions::from_mode(0o700))?;
                File::open(&directory)?.sync_all()?;
                if !directory.pop() { break; }
            }
        }
        File::open(attempt)?.sync_all()?;
        let stdout = private_new(&attempt.join("stdout.json"))?;
        let stderr = private_new(&attempt.join("stderr.log"))?;
        let preparation_elapsed_nanos = preparation.elapsed().as_nanos();
        let started = Instant::now();
        let child = Command::new(&self.config.python).args(["-I","-B","-c",BOOTSTRAP])
            .arg(&package).arg("--directory").arg(attempt.join("source-journal"))
            .arg("--session-id").arg(format!("native-feature:{}",Digest32::of_bytes(&request_bytes)))
            .arg("--assets").arg(attempt.join("assets.json")).arg("--assets-sha").arg(self.config.assets_digest.to_string())
            .arg("--basis").arg(attempt.join("basis.json")).arg("--basis-sha").arg(self.config.basis_digest.to_string())
            .arg("--device").arg(self.config.device.argument()).current_dir(&package).env_remove("PYTHONPATH")
            .stdin(Stdio::from(File::open(attempt.join("request.json"))?))
            .stdout(Stdio::from(stdout.try_clone()?)).stderr(Stdio::from(stderr.try_clone()?)).spawn()?;
        let mut running = RunningChild { child,reaped:false };
        let pid = running.child.id();
        let mut refusal = None;
        let status = loop {
            if started.elapsed() >= self.config.maximum_elapsed || stdout.metadata()?.len() > 256*1024 || stderr.metadata()?.len() > 64*1024 {
                refusal = Some("original deadline or output budget exhausted".to_owned());
                running.child.kill()?;
                break running.child.wait()?;
            }
            if let Some(status) = running.child.try_wait()? { break status; }
            std::thread::sleep(Duration::from_millis(10));
        };
        running.reaped = true;
        stdout.sync_all()?; stderr.sync_all()?;
        let process_elapsed_nanos = started.elapsed().as_nanos();
        if process_elapsed_nanos >= self.config.maximum_elapsed.as_nanos() || stdout.metadata()?.len() > 256*1024 || stderr.metadata()?.len() > 64*1024 {
            refusal = Some("original deadline or output budget exhausted".into());
        }
        let terminal = Terminal {
            schema:"hepta.agentd.frozen-feature-process-terminal.v1".into(),request_sha256:Digest32::of_bytes(&request_bytes).to_string(),
            basis_sha256:self.config.basis_digest.to_string(),assets_sha256:self.config.assets_digest.to_string(),
            implementation_manifest_sha256:Digest32::of_bytes(&self.source_manifest).to_string(),bootstrap_sha256:Digest32::of_bytes(BOOTSTRAP.as_bytes()).to_string(),
            device:self.config.device.argument().into(),maximum_elapsed_nanos:self.config.maximum_elapsed.as_nanos(),
            stdout_sha256:recovery::file_digest(&attempt.join("stdout.json"))?.to_string(),stderr_sha256:recovery::file_digest(&attempt.join("stderr.log"))?.to_string(),
            pid,exit_code:status.code(),signal:status.signal(),preparation_elapsed_nanos,process_elapsed_nanos,refusal,
        };
        write_new(&attempt.join("terminal.json"),&serde_json::to_vec(&terminal)?)?;
        File::open(attempt)?.sync_all()?;
        self.recover_completed(request,attempt)
    }
}
