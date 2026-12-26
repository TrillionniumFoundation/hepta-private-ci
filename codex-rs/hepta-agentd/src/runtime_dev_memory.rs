//! Compose the explicit private owner before the ordinary read-side runtime.
use std::path::Path;
#[cfg(unix)]
use std::sync::Arc;

use codex_hepta_memory::CognitiveRuntime;

use crate::AgentdError;
use crate::AgentdState;

pub(super) async fn open(
    state: &AgentdState,
    descriptor: Option<&Path>,
) -> Result<Option<CognitiveRuntime>, AgentdError> {
    let Some(descriptor) = descriptor else {
        return Ok(None);
    };
    #[cfg(unix)]
    {
        let host = Arc::new(
            crate::dev_native_record_host::DevNativeRecordHostV1::open(state, descriptor)
                .await
                .map_err(|_| AgentdError::Protocol(
                    "dev Memory owner bootstrap did not confirm; operator reconciliation is required".to_string(),
                ))?,
        );
        let runtime = host.cognitive_runtime();
        state.dev_native_record_host.set(host).map_err(|_| {
            AgentdError::Protocol("dev native record host already attached".to_string())
        })?;
        Ok(Some(runtime))
    }
    #[cfg(not(unix))]
    {
        let _ = (state, descriptor);
        Err(AgentdError::Invalid(
            "dev Memory owner requires Unix peer credentials".to_string(),
        ))
    }
}
