//! Original process readback only. This module contains no process launch.
use crate::EventMemoryProcessConfigV1;
use crate::cell_semantic_process::read_bounded;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_wire::SemanticPredictionResultV1 as Result;
use crate::event_memory_process::CapturedEventMemoryUpdateV1;
use crate::event_memory_process::EventMemoryProcessTerminalV1;
use crate::learning_process_profile::LearningProcessProfileV1;
use crate::source_memory_raw::RawObject;
use codex_hepta_types::Digest32;
use std::path::Path;

impl CapturedEventMemoryUpdateV1 {
    /// Historical readback confers neither current permission nor adoption.
    /// Missing or abandoned records are not submitted again.
    pub(crate) fn recover(
        config: &EventMemoryProcessConfigV1,
        directory: &Path,
        expected_request: &[u8],
    ) -> Result<Self> {
        Self::recover_profile(config, directory, expected_request, LearningProcessProfileV1::EventCounts)
    }

    pub(crate) fn recover_profile(config: &EventMemoryProcessConfigV1, directory: &Path, expected_request: &[u8], profile: LearningProcessProfileV1) -> Result<Self> {
        config.check_original_package_profile(directory, profile)?;
        let request = read_bounded(&directory.join("REQUEST.json"), u64::try_from(profile.io_limit())?)?;
        if request != expected_request {
            return Err("original process request differs".into());
        }
        let terminal = read_bounded(&directory.join("TERMINAL.json"), 8192)?;
        let record: EventMemoryProcessTerminalV1 = serde_json::from_slice(&terminal)?;
        let preparation = read_pinned(
            &directory.join("PREPARATION.json"),
            crate::cell_semantic_wire::require_digest(&record.preparation_sha256)?,
            4096,
        )?;
        let started = RawObject::parse(&read_bounded(&directory.join("STARTED.json"), 1024)?)?;
        started.fields("child_pid preparation_sha256 input_bytes_sent")?;
        if started.count("child_pid")? != u64::from(record.child_pid)
            || started.digest("preparation_sha256")? != Digest32::of_bytes(&preparation)
            || started.count("input_bytes_sent")? != 0
        {
            return Err("original process start differs from terminal execution".into());
        }
        let result = Self {
            request,
            stdout: read_pinned(
                &directory.join("stdout.json"),
                crate::cell_semantic_wire::require_digest(&record.stdout_sha256)?,
                u64::try_from(profile.io_limit())?,
            )?,
            stderr: read_pinned(
                &directory.join("stderr.log"),
                crate::cell_semantic_wire::require_digest(&record.stderr_sha256)?,
                64 * 1024,
            )?,
            terminal,
            preparation,
        };
        result.check_transport_profile(config, profile)?;
        Ok(result)
    }

    pub(super) fn check_transport(
        &self,
        config: &EventMemoryProcessConfigV1,
    ) -> Result<EventMemoryProcessTerminalV1> {
        self.check_transport_profile(config, LearningProcessProfileV1::EventCounts)
    }

    pub(crate) fn check_transport_profile(&self, config: &EventMemoryProcessConfigV1, profile: LearningProcessProfileV1) -> Result<EventMemoryProcessTerminalV1> {
        config.validate_profile(profile)?;
        if self.terminal.len() > 8192
            || self.preparation.len() > 4096
            || self.request.len() > profile.io_limit()
            || self.stdout.len() > profile.io_limit()
            || self.stderr.len() > 64 * 1024
        {
            return Err("bounded complete process records required".into());
        }
        let preparation = RawObject::parse(&self.preparation)?;
        preparation.fields("schema source_sha256 runtime_sha256 python_sha256 bootstrap_sha256 maximum_elapsed_nanos private_source_staging_nanos input_authority")?;
        if preparation.text("schema")? != profile.schemas()[0]
            || preparation.digest("source_sha256")? != Digest32::of_bytes(&config.manifest_bytes()?)
            || preparation.digest("runtime_sha256")? != config.runtime_sha256
            || preparation.digest("python_sha256")? != config.python_sha256
            || preparation.digest("bootstrap_sha256")? != Digest32::of_bytes(profile.bootstrap().as_bytes())
            || u128::from(preparation.count("maximum_elapsed_nanos")?)
                != config.maximum_elapsed.as_nanos()
            || preparation.count("private_source_staging_nanos")? == 0
            || preparation.text("input_authority")? != "no input received; no native authority"
        {
            return Err("original preparation differs from exact host configuration".into());
        }
        let record: EventMemoryProcessTerminalV1 = serde_json::from_slice(&self.terminal)?;
        if record.schema != profile.schemas()[1]
            || record.child_pid == 0
            || record.process_elapsed_nanos == 0
            || record.preparation_sha256 != Digest32::of_bytes(&self.preparation).to_string()
            || record.request_sha256 != Digest32::of_bytes(&self.request).to_string()
            || record.request_bytes != self.request.len() as u64
            || record.input_bytes_sent > self.request.len() as u64 + 65
            || record.stdout_sha256 != Digest32::of_bytes(&self.stdout).to_string()
            || record.stderr_sha256 != Digest32::of_bytes(&self.stderr).to_string()
            || record.timing_boundary
                != "after acknowledged child exit and output hashes; before terminal serialization and readback"
        {
            return Err("original process terminal does not bind complete actual bytes".into());
        }
        Ok(record)
    }
}
