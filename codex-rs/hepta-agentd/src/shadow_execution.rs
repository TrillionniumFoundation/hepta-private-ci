//! Codex compatibility bridge into the native, non-authorizing proposal gate.

use codex_execution_core::ExecutionBinding;
use codex_execution_core::ExecutionClass;
use codex_execution_core::ExecutionError;

use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::canonical_codex_intent_v1;

pub use crate::native_shadow_execution::ShadowExecutionCandidateV1;
pub use crate::native_shadow_execution::propose_native_shadow_execution_v1;

/// Compatibility bridge only: Codex-specific bindings are translated at this
/// edge, and the native validation path is shared. This does not remove other
/// Codex dependencies or activate an independent Agent Loop.
pub fn propose_shadow_execution_v1(
    binding: ExecutionBinding,
    operation: &CodexOperationIntent,
    class: ExecutionClass,
) -> Result<ShadowExecutionCandidateV1, ExecutionError> {
    let intent = canonical_codex_intent_v1(binding, operation, class)?;
    propose_native_shadow_execution_v1(intent)
}

#[cfg(test)]
#[path = "shadow_execution_tests.rs"]
mod tests;
