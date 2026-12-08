//! Closed registrations for the existing bounded synchronous public worker.
//! A request cannot supply an entrypoint, package path, or transport semantics.
use crate::EventMemoryProcessConfigV1;
use crate::SemanticPredictionResultV1 as Result;
use crate::source_memory_raw::RawObject;
use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(crate) enum LearningProcessProfileV1 { EventCounts, ToolState }

const TOOL_BOOTSTRAP: &str = "import sys,runpy,signal;root=sys.argv[1];signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.setitimer(signal.ITIMER_REAL,int(sys.argv[2])/1e9);head=sys.stdin.buffer.readline(66);assert len(head)==65 and head[-1:]==b'\\n' and all(c in b'0123456789abcdef' for c in head[:-1]);sys.path.insert(0,root);sys.argv=['public-stage-window','--request-sha256',head[:-1].decode('ascii')];runpy.run_module('experiments.stateful_tool_loop_v2.stage_child',run_name='__main__')";

impl LearningProcessProfileV1 {
    pub(crate) fn package(self) -> &'static str {
        match self { Self::EventCounts => "experiments/verification_cell_verify1", Self::ToolState => "experiments/stateful_tool_loop_v2" }
    }
    pub(crate) fn required_files(self) -> &'static [&'static str] {
        match self {
            Self::EventCounts => &["__init__.py", "event_memory_live_import.py", "source_memory_service_artifact.py", "event_memory_dev_io.py",
                "event_scoped_memory.py", "source_key_memory.py", "source_memory_domain/__init__.py", "model_protocol.py"],
            Self::ToolState => &["__init__.py", "common.py", "exposure.py", "belief.py", "planner.py", "child_identity.py", "child.py",
                "stage_belief.py", "stage_identity.py", "stage_child.py"],
        }
    }
    pub(crate) fn namespace(self) -> Option<&'static [u8]> {
        match self { Self::EventCounts => Some(b"\"\"\"Private event-count update package.\"\"\"\n"), Self::ToolState => None }
    }
    pub(crate) fn bootstrap(self) -> &'static str {
        match self { Self::EventCounts => crate::event_memory_process::BOOTSTRAP, Self::ToolState => TOOL_BOOTSTRAP }
    }
    pub(crate) fn schemas(self) -> [&'static str; 3] {
        match self {
            Self::EventCounts => ["hepta.event-memory-process-preparation.v1", "hepta.event-memory-process-terminal.v1", "hepta.event-memory-process-abandoned.v1"],
            Self::ToolState => ["hepta.tool-state-process-preparation.v1", "hepta.tool-state-process-terminal.v1", "hepta.tool-state-process-abandoned.v1"],
        }
    }
    pub(crate) fn io_limit(self) -> usize { match self { Self::EventCounts => 4*1024*1024, Self::ToolState => 6*1024*1024 } }

    pub(crate) fn validate_request(self, config: &EventMemoryProcessConfigV1, bytes: &[u8]) -> Result<()> {
        if bytes.is_empty() || self == Self::ToolState && bytes.len() > self.io_limit() { return Err("bounded complete registered worker input required".into()); }
        let input: RawObject = match self {
            Self::EventCounts => RawObject::parse(bytes)?,
            Self::ToolState => serde_json::from_slice(bytes)?,
        };
        let (sources, runtime) = match self {
            Self::EventCounts => {
                input.fields("schema transaction_id mode legacy_checkpoint_sha256 expected_source_identity prior_checkpoint sources operations")?;
                let identity = input.object("expected_source_identity")?;
                identity.fields("sources runtime")?;
                if input.text("schema")? != "hepta.event-memory-live-import-request.v1" { return Err("exact event-count request profile required".into()); }
                (identity.hash("sources")?, identity.hash("runtime")?)
            }
            Self::ToolState => {
                input.fields("schema operation_id mode expected_identity prior_artifact prior_artifact_sha256 sources stage_windows")?;
                let identity = input.object("expected_identity")?;
                identity.fields("schema project_module_sha256 runtime scope derivation_profile")?;
                if input.text("schema")? != "hepta.public-stage-window-child-request.v1"
                    || identity.text("schema")? != "hepta.public-stage-window-child-identity.v1"
                    || identity.text("derivation_profile")? != "hepta.exact-probe-and-bound-stage-learning.v1"
                    || identity.text("scope")? != "declared public probe/stage derivation only; external owner must bind historical windows and current rights"
                    || !["migrate", "continue", "restore"].contains(&input.text("mode")?.as_str()) {
                    return Err("exact registered tool-state request and derivation profile required".into());
                }
                (identity.hash("project_module_sha256")?, identity.hash("runtime")?)
            }
        };
        if sources != Digest32::of_bytes(&config.manifest_bytes()?) || runtime != config.runtime_sha256 {
            return Err("actual input differs from its pinned implementation/runtime".into());
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "learning_process_profile_tests.rs"]
mod tests;
