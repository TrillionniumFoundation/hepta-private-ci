//! A prestarted, synchronous event-count worker. No live entry reaches the child.
//! Staging and spawn happen before source locks; submit never spawns background work.
use crate::EventMemoryProcessConfigV1;
use crate::cell_semantic_process::private_new;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::SemanticPredictionResultV1 as Result;
use crate::learning_process_profile::LearningProcessProfileV1;
use codex_hepta_types::Digest32;
use rustix::fs::OFlags;
use rustix::fs::fcntl_getfl;
use rustix::fs::fcntl_setfl;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::ChildStdin;
use std::process::Command;
use std::process::Stdio;
use std::time::Instant;

pub(super) const BOOTSTRAP: &str = "import sys,runpy,signal;root=sys.argv[1];signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.setitimer(signal.ITIMER_REAL,int(sys.argv[2])/1e9);head=sys.stdin.buffer.readline(66);assert len(head)==65 and head[-1:]==b'\\n' and all(c in b'0123456789abcdef' for c in head[:-1]);sys.path.insert(0,root);sys.argv=['event-memory-live-import','--request-sha256',head[:-1].decode('ascii')];runpy.run_module('experiments.verification_cell_verify1.event_memory_live_import',run_name='__main__')";

#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct EventMemoryProcessTerminalV1 {
    pub(crate) schema: String,
    pub(crate) preparation_sha256: String,
    pub(crate) request_sha256: String,
    pub(crate) request_bytes: u64,
    pub(crate) input_bytes_sent: u64,
    pub(crate) child_pid: u32,
    pub(crate) stdout_sha256: String,
    pub(crate) stderr_sha256: String,
    pub(crate) exit_code: Option<i32>,
    pub(crate) signal: Option<i32>,
    pub(crate) refusal: Option<String>,
    pub(crate) process_elapsed_nanos: u128,
    pub(crate) timing_boundary: String,
}

/// Original process bytes, not Dataset/ModelUpdate/Artifact authority.
pub(crate) struct CapturedEventMemoryUpdateV1 {
    pub(crate) request: Vec<u8>,
    pub(crate) stdout: Vec<u8>,
    pub(crate) stderr: Vec<u8>,
    pub(crate) terminal: Vec<u8>,
    pub(crate) preparation: Vec<u8>,
}

pub(crate) struct PreparedEventMemoryWorkerV1<'a> {
    config: &'a EventMemoryProcessConfigV1,
    profile: LearningProcessProfileV1,
    directory: PathBuf,
    child: Option<Child>,
    stdin: Option<ChildStdin>,
    stdout: File,
    stderr: File,
    started: Instant,
    preparation: Vec<u8>,
}

impl<'a> PreparedEventMemoryWorkerV1<'a> {
    /// This must run before acquiring a live source or ModelUpdate scope.
    pub(crate) fn prepare(
        config: &'a EventMemoryProcessConfigV1,
        directory: &Path,
    ) -> Result<Self> {
        Self::prepare_profile(config, directory, LearningProcessProfileV1::EventCounts)
    }

    pub(crate) fn prepare_profile(config: &'a EventMemoryProcessConfigV1, directory: &Path, profile: LearningProcessProfileV1) -> Result<Self> {
        let preparing = Instant::now();
        config.stage_new_profile(directory, profile)?;
        let preparation = serde_json::to_vec(&serde_json::json!({
            "schema":profile.schemas()[0],
            "source_sha256":Digest32::of_bytes(&config.manifest_bytes()?).to_string(),
            "runtime_sha256":config.runtime_sha256.to_string(),
            "python_sha256":config.python_sha256.to_string(),
            "bootstrap_sha256":Digest32::of_bytes(profile.bootstrap().as_bytes()).to_string(),
            "maximum_elapsed_nanos":config.maximum_elapsed.as_nanos(),
            "private_source_staging_nanos":preparing.elapsed().as_nanos(),
            "input_authority":"no input received; no native authority",
        }))?;
        write_new(&directory.join("PREPARATION.json"), &preparation)?;
        let stdout = private_new(&directory.join("stdout.json"))?;
        let stderr = private_new(&directory.join("stderr.log"))?;
        let started = Instant::now();
        let mut command = Command::new(&config.python);
        command.args(["-I", "-B"]);
        if profile == LearningProcessProfileV1::ToolState { command.arg("-S"); }
        let child = command.args(["-c", profile.bootstrap()])
            .arg(directory.join("package"))
            .arg(config.maximum_elapsed.as_nanos().to_string())
            .current_dir(directory)
            .env_remove("PYTHONPATH")
            .env("OMP_NUM_THREADS", "1")
            .env("OPENBLAS_NUM_THREADS", "1")
            .env("MKL_NUM_THREADS", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::from(stdout.try_clone()?))
            .stderr(Stdio::from(stderr.try_clone()?))
            .spawn()?;
        let mut worker = Self {
            config,
            profile,
            directory: directory.to_path_buf(),
            child: Some(child),
            stdin: None,
            stdout,
            stderr,
            started,
            preparation,
        };
        worker.stdin = worker.child.as_mut().and_then(|child| child.stdin.take());
        let input = worker.stdin.as_ref().ok_or("child stdin missing")?;
        fcntl_setfl(input, fcntl_getfl(input)? | OFlags::NONBLOCK)?;
        write_new(
            &directory.join("STARTED.json"),
            &serde_json::to_vec(&serde_json::json!({
                "child_pid":worker.child.as_ref().ok_or("child missing")?.id(),
                "preparation_sha256":Digest32::of_bytes(&worker.preparation).to_string(),
                "input_bytes_sent":0
            }))?,
        )?;
        File::open(directory)?.sync_all()?;
        Ok(worker)
    }
}

#[path = "event_memory_process_submit.rs"]
mod submit;

impl Drop for PreparedEventMemoryWorkerV1<'_> {
    fn drop(&mut self) {
        if let Some(mut child) = self.child.take() {
            let kill = child.kill().map_err(|e| e.to_string());
            self.stdin.take();
            let waited = child.wait();
            // This receipt does not pretend that an interrupted submitted update did no work.
            let record = serde_json::json!({"schema":self.profile.schemas()[2],
                "pid":child.id(),"kill":kill,"wait":waited.map(|s|s.to_string()).map_err(|e|e.to_string()),
                "outcome":"UNKNOWN; no automatic replay"});
            if let Ok(bytes) = serde_json::to_vec(&record) {
                let _ = write_new(&self.directory.join("ABANDONED.json"), &bytes);
            }
        }
    }
}

#[cfg(test)]
#[path = "event_memory_process_tests.rs"]
mod tests;
