//! Keep the existing runtime owner and the original process File alive across
//! bounded native control replies. These private values expose no owner access.

use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_types::Digest32;

use super::GenerationCommand;
use crate::AgentdError;
use crate::AgentdState;
use crate::neuron_generation_service::GenerationRuntimeOwner;

#[derive(Default)]
struct ProcessWriterLifetime {
    writer: Mutex<Option<Arc<File>>>,
}

pub(super) struct GenerationOwnerLifetime {
    owner: Mutex<Box<dyn GenerationRuntimeOwner>>,
    // Drop the original journal/control owner before its process File slot.
    writer: Arc<ProcessWriterLifetime>,
}

impl GenerationOwnerLifetime {
    pub(super) fn new(owner: Box<dyn GenerationRuntimeOwner>) -> Self {
        Self {
            owner: Mutex::new(owner),
            writer: Arc::new(ProcessWriterLifetime::default()),
        }
    }

    pub(super) fn bind_process_writer(&self, writer: Arc<File>) -> Result<(), AgentdError> {
        let mut original = self.writer.writer.lock().map_err(|_| poisoned())?;
        if original
            .as_ref()
            .is_some_and(|previous| !Arc::ptr_eq(previous, &writer))
        {
            return Err(AgentdError::GenerationFenced(
                "generation bootstrap process writer changed".into(),
            ));
        }
        *original = Some(writer);
        Ok(())
    }

    #[cfg(target_os = "linux")]
    pub(super) fn writer_resource(&self) -> Arc<dyn Send + Sync> {
        let writer = Arc::clone(&self.writer);
        writer
    }
}

pub(super) struct RetainedGenerationOwner {
    original: Arc<GenerationOwnerLifetime>,
}

impl RetainedGenerationOwner {
    pub(super) fn new(original: Arc<GenerationOwnerLifetime>) -> Self {
        Self { original }
    }
}

impl GenerationRuntimeOwner for RetainedGenerationOwner {
    fn process(
        &mut self,
        command: GenerationCommand,
        state: &AgentdState,
    ) -> Result<(), AgentdError> {
        self.original
            .owner
            .lock()
            .map_err(|_| poisoned())?
            .process(command, state)
    }

    fn observation(&self) -> Result<(bool, bool), AgentdError> {
        self.original
            .owner
            .lock()
            .map_err(|_| poisoned())?
            .observation()
    }

    fn continuity_checkpoint(&self) -> Result<Digest32, AgentdError> {
        self.original
            .owner
            .lock()
            .map_err(|_| poisoned())?
            .continuity_checkpoint()
    }

    fn drain(&mut self, state: &AgentdState) -> Result<bool, AgentdError> {
        self.original
            .owner
            .lock()
            .map_err(|_| poisoned())?
            .drain(state)
    }
}

fn poisoned() -> AgentdError {
    AgentdError::GenerationFenced("generation runtime owner lock poisoned".into())
}
