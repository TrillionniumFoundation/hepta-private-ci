//! Run the source-pinned prepare phase once; no actor is invoked here. A lost
//! reply is recovered from the same create-only attempt, never redrawn.

use super::prepared::PreparedProspectiveBehaviorV1;
use super::prepared::recover;
use super::wire::ProspectiveBehaviorRequestV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::cell_semantic_process::private_new;
use crate::cell_semantic_process::read_bounded;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_process::write_new;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fs::File;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

pub struct ProspectiveBehaviorProcessConfigV1 {
    pub python: PathBuf,
    pub project_root: PathBuf,
    pub source_pins: BTreeMap<PathBuf, Digest32>,
    pub workload: PathBuf,
    pub workload_digest: Digest32,
    pub maximum_elapsed: Duration,
}

pub struct ProspectiveBehaviorProcessV1 {
    pub(super) config: ProspectiveBehaviorProcessConfigV1,
    pub(super) clock: Arc<dyn AuthorityClock>,
}

enum PreparationSource<'a> {
    Unprivileged,
    Native(&'a [u8]),
}

impl ProspectiveBehaviorProcessV1 {
    pub fn new(
        config: ProspectiveBehaviorProcessConfigV1,
        clock: Arc<dyn AuthorityClock>,
    ) -> SemanticPredictionResultV1<Self> {
        if [&config.python, &config.project_root, &config.workload]
            .iter()
            .any(|p| !p.is_absolute())
            || !(Duration::from_secs(1)..=Duration::from_secs(30)).contains(&config.maximum_elapsed)
            || !(12..=128).contains(&config.source_pins.len())
        {
            return Err("explicit bounded original prospective producer paths required".into());
        }
        let host = Self { config, clock };
        host.sources()?;
        read_pinned(
            &host.config.workload,
            host.config.workload_digest,
            1024 * 1024,
        )?;
        Ok(host)
    }

    fn sources(&self) -> SemanticPredictionResultV1<BTreeMap<PathBuf, Vec<u8>>> {
        let package = Path::new("experiments/verification_cell_verify1");
        for name in [
            "__init__.py",
            "software_behavior.py",
            "software_action.py",
            "software_alpha.py",
            "software_tasks.py",
            "software_service.py",
            "software_backend.py",
            "torch_backend.py",
            "model_protocol.py",
            "model_heads.py",
            "model_backend.py",
            "software_readouts.py",
        ] {
            if !self.config.source_pins.contains_key(&package.join(name)) {
                return Err("complete transitive prospective source pins required".into());
            }
        }
        let mut sources = BTreeMap::new();
        let mut size = 0;
        for (name, digest) in &self.config.source_pins {
            if name.parent() != Some(package)
                || name.extension().and_then(|s| s.to_str()) != Some("py")
                || name
                    .components()
                    .any(|p| !matches!(p, Component::Normal(_)))
            {
                return Err("prospective source must be a direct Python package member".into());
            }
            let raw = read_pinned(&self.config.project_root.join(name), *digest, 512 * 1024)?;
            size += raw.len();
            if size > 8 * 1024 * 1024 {
                return Err("prospective source byte budget exceeded".into());
            }
            sources.insert(name.clone(), raw);
        }
        let mut actual = BTreeSet::new();
        for entry in std::fs::read_dir(self.config.project_root.join(package))? {
            let entry = entry?;
            if entry.path().extension().and_then(|s| s.to_str()) == Some("py") {
                actual.insert(package.join(entry.file_name()));
            }
        }
        if actual != sources.keys().cloned().collect() {
            return Err("prospective package roster changed before freezing".into());
        }
        Ok(sources)
    }

    /// These policy descriptions are unprivileged. Only the separate native
    /// controller may bind them to current model owners and authorize effects.
    pub fn prepare_in_new_directory(
        &self,
        request: ProspectiveBehaviorRequestV1,
        directory: &Path,
    ) -> SemanticPredictionResultV1<PreparedProspectiveBehaviorV1> {
        self.prepare(request, directory, PreparationSource::Unprivileged)
    }
    pub(super) fn prepare_native(
        &self,
        request: ProspectiveBehaviorRequestV1,
        directory: &Path,
        source: &[u8],
    ) -> SemanticPredictionResultV1<PreparedProspectiveBehaviorV1> {
        self.prepare(request, directory, PreparationSource::Native(source))
    }
    fn prepare(
        &self,
        request: ProspectiveBehaviorRequestV1,
        directory: &Path,
        native: PreparationSource<'_>,
    ) -> SemanticPredictionResultV1<PreparedProspectiveBehaviorV1> {
        if !directory.is_absolute() {
            return Err("absolute create-only prospective directory required".into());
        }
        let sources = self.sources()?;
        let workload = read_pinned(
            &self.config.workload,
            self.config.workload_digest,
            1024 * 1024,
        )?;
        let public = registered_public(&workload, &request.workload_episode_id)?;
        request.validate(&public)?;
        let input = request.bytes()?;
        std::fs::create_dir(directory)?;
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(directory, std::fs::Permissions::from_mode(0o700))?;
        }
        File::open(directory.parent().ok_or("prospective directory parent")?)?.sync_all()?;
        write_new(&directory.join("request.json"), &input)?;
        if let PreparationSource::Native(source) = native {
            write_new(&directory.join("native-predecision.json"), source)?;
        }
        write_new(&directory.join("workload.json"), &workload)?;
        let package = directory.join("package");
        std::fs::create_dir(&package)?;
        for (name, raw) in sources {
            let path = package.join(name);
            std::fs::create_dir_all(path.parent().ok_or("source parent")?)?;
            write_new(&path, &raw)?;
        }
        write_new(
            &package.join("experiments/__init__.py"),
            b"\"\"\"Isolated original prospective producer.\"\"\"\n",
        )?;
        for path in [
            package.join("experiments/verification_cell_verify1"),
            package.join("experiments"),
            package.clone(),
        ] {
            File::open(path)?.sync_all()?;
        }
        let mut command = Command::new(&self.config.python);
        command
            .args([
                "-B",
                "-m",
                "experiments.verification_cell_verify1.software_behavior",
                "prepare",
                "--workload",
            ])
            .arg(directory.join("workload.json"))
            .arg("--workload-sha")
            .arg(self.config.workload_digest.to_string())
            .arg("--directory")
            .arg(directory.join("draw"))
            .current_dir(&package)
            .env_remove("PYTHONPATH")
            .stdin(Stdio::from(File::open(directory.join("request.json"))?))
            .stdout(Stdio::from(private_new(&directory.join("stdout.json"))?))
            .stderr(Stdio::from(private_new(&directory.join("stderr.log"))?));
        File::open(directory)?.sync_all()?;
        let started_ms = self.clock.now_unix_ms()?;
        let started = Instant::now();
        let mut child = command.spawn()?;
        let mut interrupted = false;
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            if started.elapsed() > self.config.maximum_elapsed
                || std::fs::metadata(directory.join("stdout.json"))?.len() > 65536
                || std::fs::metadata(directory.join("stderr.log"))?.len() > 65536
            {
                interrupted = true;
                child.kill()?;
                break child.wait()?;
            }
            std::thread::sleep(Duration::from_millis(10));
        };
        let completed_ms = self.clock.now_unix_ms()?;
        let stdout = read_bounded(&directory.join("stdout.json"), 65536)?;
        let stderr = read_bounded(&directory.join("stderr.log"), 65536)?;
        let terminal = serde_json::json!({"schema":"hepta.agentd.prospective-prepare-terminal.v1","request_sha256":Digest32::of_bytes(&input).to_string(),
            "stdout_sha256":Digest32::of_bytes(&stdout).to_string(),"stderr_sha256":Digest32::of_bytes(&stderr).to_string(),
            "exit_code":status.code(),"interrupted":interrupted,"started_unix_ms":started_ms,"completed_unix_ms":completed_ms,
            "elapsed_nanos":started.elapsed().as_nanos(),"redraw_authorized":false,"effect_authority":false});
        write_new(
            &directory.join("terminal.json"),
            &serde_json::to_vec(&terminal)?,
        )?;
        File::open(directory)?.sync_all()?;
        recover(
            directory,
            request,
            public,
            self.config.workload_digest,
            &self.config.source_pins,
        )
    }

    /// Recover exactly this completed attempt without importing caller-authored
    /// entropy or ever starting another child. Still conveys no native rights.
    pub fn recover_completed(
        &self,
        directory: &Path,
    ) -> SemanticPredictionResultV1<PreparedProspectiveBehaviorV1> {
        let request = serde_json::from_slice::<ProspectiveBehaviorRequestV1>(&read_bounded(
            &directory.join("request.json"),
            65536,
        )?)?;
        let workload = read_pinned(
            &directory.join("workload.json"),
            self.config.workload_digest,
            1024 * 1024,
        )?;
        for (name, digest) in &self.config.source_pins {
            read_pinned(&directory.join("package").join(name), *digest, 512 * 1024)?;
        }
        let public = registered_public(&workload, &request.workload_episode_id)?;
        recover(
            directory,
            request,
            public,
            self.config.workload_digest,
            &self.config.source_pins,
        )
    }
}

fn registered_public(
    workload: &[u8],
    episode: &str,
) -> SemanticPredictionResultV1<SoftwareInferenceRequestV1> {
    let value: serde_json::Value = serde_json::from_slice(workload)?;
    if value["schema"] != "hepta.registered-software-workload.v1" {
        return Err("original registered workload schema required".into());
    }
    let episodes = value["episodes"]
        .as_array()
        .ok_or("registered episodes absent")?;
    if !(1..=64).contains(&episodes.len()) {
        return Err("registered workload bound".into());
    }
    let rows = episodes
        .iter()
        .filter(|v| v["episode_id"] == episode)
        .collect::<Vec<_>>();
    if rows.len() != 1 {
        return Err("one exact registered episode required".into());
    }
    let public: SoftwareInferenceRequestV1 =
        serde_json::from_value(rows[0]["public_request"].clone())?;
    public.canonical_bytes()?;
    Ok(public)
}
