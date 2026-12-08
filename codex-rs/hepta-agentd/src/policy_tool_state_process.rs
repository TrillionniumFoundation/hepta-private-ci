//! The exact public tool-state registration on the existing synchronous worker.
//! Transport completion is not a parsed checkpoint, Dataset or ModelUpdate grant.
use crate::EventMemoryProcessConfigV1;
use crate::SemanticPredictionResultV1 as Result;
use crate::event_memory_process::{CapturedEventMemoryUpdateV1, PreparedEventMemoryWorkerV1};
use crate::learning_process_profile::LearningProcessProfileV1;
use std::path::Path;

pub(crate) struct PolicyToolStateProcessConfigV1 { common: EventMemoryProcessConfigV1 }
impl PolicyToolStateProcessConfigV1 {
    pub(crate) fn new(common: EventMemoryProcessConfigV1) -> Result<Self> {
        common.validate_profile(LearningProcessProfileV1::ToolState)?;
        Ok(Self { common })
    }
    pub(crate) fn common(&self) -> &EventMemoryProcessConfigV1 { &self.common }
}

pub(crate) struct PreparedPolicyToolStateWorkerV1<'a> { worker: PreparedEventMemoryWorkerV1<'a> }
pub(crate) struct CapturedPolicyToolStateUpdateV1 { capture: CapturedEventMemoryUpdateV1 }

impl<'a> PreparedPolicyToolStateWorkerV1<'a> {
    /// Before acquiring a live Memory/Artifact/ModelUpdate scope. The fixed
    /// bootstrap waits for input; no public source body has reached it yet.
    pub(crate) fn prepare(config: &'a PolicyToolStateProcessConfigV1, directory: &Path) -> Result<Self> {
        Ok(Self { worker: PreparedEventMemoryWorkerV1::prepare_profile(&config.common, directory, LearningProcessProfileV1::ToolState)? })
    }
    pub(crate) fn submit(self, request: &[u8], current: impl Fn() -> Result<()>) -> Result<CapturedPolicyToolStateUpdateV1> {
        Ok(CapturedPolicyToolStateUpdateV1 { capture:self.worker.submit(request, current)? })
    }
}

impl CapturedPolicyToolStateUpdateV1 {
    pub(crate) fn original(&self) -> &CapturedEventMemoryUpdateV1 { &self.capture }
    /// Original terminal/readback only; this contains no retry or process spawn.
    pub(crate) fn recover(config: &PolicyToolStateProcessConfigV1, directory: &Path, expected_request: &[u8]) -> Result<Self> {
        Ok(Self { capture:CapturedEventMemoryUpdateV1::recover_profile(&config.common, directory, expected_request, LearningProcessProfileV1::ToolState)? })
    }
}
