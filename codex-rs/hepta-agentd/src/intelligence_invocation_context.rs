//! One invocation's existing cutoff and original registered writer custody.
//! This object observes the admitted RunStart; it grants no owner authority.

use std::fs::File;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_learning_ledger::RunStartRecordV1;
#[cfg(any(unix, test))]
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIntelligenceProductError;
use crate::intelligence_run_start::RunStartProvenance;
use crate::intelligence_run_start::wall_clock_micros;

/// Created inside the canonical runner's bounded provider worker. Callers can
/// inspect the original cutoff, but cannot mint or extend an invocation window.
#[derive(Clone)]
pub struct AgentdIntelligenceInvocationContextV1 {
    original: RunStartProvenance,
    entered_wall_micros: u64,
    deadline: Instant,
    writer: Option<Arc<File>>,
    #[cfg(unix)]
    writer_identity: Option<(u64, u64, u32, u32)>,
}

impl AgentdIntelligenceInvocationContextV1 {
    pub(crate) fn from_window(
        record: RunStartRecordV1,
        original: RunStartProvenance,
        entered_wall_micros: u64,
        deadline: Instant,
        writer: Option<Arc<File>>,
    ) -> Result<Self, AgentdError> {
        if RunStartProvenance::from_record(&record).map_err(invalid)? != original {
            return Err(AgentdError::Invalid(
                "invocation context differs from RunStart".into(),
            ));
        }
        #[cfg(unix)]
        let writer_identity = writer
            .as_ref()
            .map(|file| {
                use std::os::unix::fs::MetadataExt;
                let meta = file.metadata()?;
                if !meta.is_file() || meta.nlink() != 1 {
                    return Err(std::io::Error::other(
                        "original registered writer is not a live file",
                    ));
                }
                Ok((meta.dev(), meta.ino(), meta.uid(), meta.mode()))
            })
            .transpose()?;
        let value = Self {
            original,
            entered_wall_micros,
            deadline,
            writer,
            #[cfg(unix)]
            writer_identity,
        };
        value.require_live()?;
        Ok(value)
    }

    /// This is the runner's retained Instant, not a new duration after a wait.
    pub fn deadline(&self) -> Instant {
        self.deadline
    }

    pub fn require_live(&self) -> Result<(), AgentdError> {
        let now = wall_clock_micros().map_err(invalid)?;
        if now < self.entered_wall_micros {
            return Err(invalid(AgentdIntelligenceProductError::Clock));
        }
        self.original.require_live_at(now).map_err(invalid)?;
        if Instant::now() >= self.deadline {
            return Err(invalid(AgentdIntelligenceProductError::TimedOut));
        }
        if let Some(file) = &self.writer {
            let meta = file.metadata()?;
            if !meta.is_file() {
                return Err(AgentdError::Invalid(
                    "registered writer kind changed".into(),
                ));
            }
            #[cfg(unix)]
            {
                use std::os::unix::fs::MetadataExt;
                if meta.nlink() != 1
                    || Some((meta.dev(), meta.ino(), meta.uid(), meta.mode()))
                        != self.writer_identity
                {
                    return Err(AgentdError::Invalid(
                        "registered writer identity changed".into(),
                    ));
                }
            }
        }
        Ok(())
    }

    pub fn require_record(&self, record: &RunStartRecordV1) -> Result<(), AgentdError> {
        self.require_live()?;
        if RunStartProvenance::from_record(record).map_err(invalid)? != self.original {
            return Err(AgentdError::Invalid(
                "invocation received another RunStart".into(),
            ));
        }
        Ok(())
    }

    pub(crate) fn require_writer(&self) -> Result<&Arc<File>, AgentdError> {
        self.require_live()?;
        self.writer.as_ref().ok_or_else(|| {
            AgentdError::Invalid("semantic provider requires the original registered File".into())
        })
    }

    pub(crate) fn writer_custody(&self) -> Option<Arc<File>> {
        self.writer.as_ref().map(Arc::clone)
    }

    #[cfg(any(unix, test))]
    pub(crate) fn record_binding(&self) -> Digest32 {
        self.original.binding_digest()
    }
}

fn invalid(error: AgentdIntelligenceProductError) -> AgentdError {
    AgentdError::Protocol(format!("canonical intelligence invocation failed: {error}"))
}

#[cfg(test)]
#[path = "intelligence_invocation_context_tests.rs"]
mod tests;
