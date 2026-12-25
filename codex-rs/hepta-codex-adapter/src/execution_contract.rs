//! Existing Codex adapter paths for the shared execution contracts.

pub use codex_hepta_types::CellExecutionIntentV1;
pub use codex_hepta_types::CodexTurnBindingV1;
pub use codex_hepta_types::ExecutionContractError;
pub use codex_hepta_types::ExecutionContractErrorV2;
pub use codex_hepta_types::ExecutionIntentKindV1;
pub use codex_hepta_types::ExecutionReceiptV1;
pub use codex_hepta_types::ExecutionStatusV1;
pub use codex_hepta_types::FinalPayloadDigestV1;
pub use codex_hepta_types::GenerationFenceWitnessV1;
pub use codex_hepta_types::NativeExecutionAdapter;
pub use codex_hepta_types::NativeExecutionAdapterV2;
pub use codex_hepta_types::RecoveryDispositionV1;
pub use codex_hepta_types::RuntimeExecutionError;
pub use codex_hepta_types::RuntimeExecutionErrorV2;
pub use codex_hepta_types::RuntimeReceiptV1;
pub use codex_hepta_types::RuntimeReceiptV2;
pub use codex_hepta_types::RuntimeToolIntentV1;
pub use codex_hepta_types::ToolOutcomeV1;

/// Validate the V2 native intent before dispatch and the backend's V2 receipt after it.
/// This checks structural bindings, not physical-host attestation or Final-use authority.
pub async fn execute_native_tool_intent<A: NativeExecutionAdapterV2>(
    adapter: &A,
    now_ms: u64,
    intent: RuntimeToolIntentV1,
) -> Result<RuntimeReceiptV2, RuntimeExecutionErrorV2> {
    intent
        .validate_v2()
        .map_err(RuntimeExecutionErrorV2::InvalidIntent)?;
    if now_ms >= intent.cell.deadline_ms {
        return Err(RuntimeExecutionErrorV2::InvalidIntent(
            ExecutionContractErrorV2::ExpiredDeadline,
        ));
    }

    let receipt = adapter.execute(intent.clone()).await?;
    receipt
        .validate_against_v2(&intent)
        .map_err(RuntimeExecutionErrorV2::InvalidReceipt)?;
    Ok(receipt)
}

#[cfg(test)]
#[path = "execution_contract_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "execution_contract_v2_tests.rs"]
mod native_v2_regressions;
