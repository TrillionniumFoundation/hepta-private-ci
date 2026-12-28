//! Explicit complete finite payoffs for the existing Native generation loops.
//! This is a numerical input, not a Cell receipt, permission or learned-state proof.

use codex_hepta_ndu::GenerationContinuationPayoffsV1;
use codex_hepta_ndu::GenerationContinuationReceiptV1;
use codex_hepta_ndu::GenerationContinuationScopeV1;
use codex_hepta_ndu::GenerationExecutionConfigV1;
use codex_hepta_ndu::GenerationExecutionSessionV1;
use codex_hepta_ndu::GenerationUtilityV1;
use codex_hepta_ndu::start_generation_continuation_v1;
use serde_json::Value;
use serde_json::json;

use super::NativeGenerationProfileV1;
use super::Result;

/// The host supplies the independently selected scope and ALL existing g/c
/// slots before the first action. The original profile retains its state graph,
/// probabilities, costs, horizon and Emit semantics. A current-action head is
/// not a producer for this table, and a JSON field mask is not a sufficient-state proof.
#[derive(Clone, Debug)]
pub struct NativeGenerationContinuationV1 {
    pub expected_scope: GenerationContinuationScopeV1,
    pub payoffs: GenerationContinuationPayoffsV1,
}

impl NativeGenerationContinuationV1 {
    pub(super) fn start(
        self,
        config: GenerationExecutionConfigV1,
        profile: &NativeGenerationProfileV1,
    ) -> Result<(
        GenerationExecutionSessionV1,
        GenerationContinuationReceiptV1,
    )> {
        if self.expected_scope.physical_profile_digest != profile.digest()
            || config.validator_digest != profile.digest()
        {
            return Err("Native continuation names a different fixed physical profile".into());
        }
        // This original constructor validates the complete scope/table, mutates
        // only primitive g/c, and calls the original finite solver exactly once.
        Ok(start_generation_continuation_v1(
            config,
            profile.model(),
            self.expected_scope,
            self.payoffs,
        )?)
    }
}

/// Exact binding of the realized model returned by the original constructor.
/// The caller does not supply this model digest. It covers every payoff slot,
/// including slots not visited on the subsequently observed path.
pub(super) fn receipt_binding(receipt: GenerationContinuationReceiptV1) -> Value {
    let scope = receipt.scope();
    let initial = receipt.initial();
    let utility = match scope.utility {
        GenerationUtilityV1::ExpectedValue => json!({ "kind": "expected_value" }),
        GenerationUtilityV1::Entropic { risk_aversion } => json!({
            "kind": "entropic", "risk_aversion_f64_bits": risk_aversion.to_bits().to_string(),
        }),
    };
    let scope = json!({
        "objective_digest": scope.objective_digest.to_string(),
        "utility_unit_digest": scope.utility_unit_digest.to_string(),
        "physical_profile_digest": scope.physical_profile_digest.to_string(),
        "value_model_digest": scope.value_model_digest.to_string(),
        "task_digest": scope.task_digest.to_string(),
        "observation_digest": scope.observation_digest.to_string(),
        "utility": utility,
    });
    json!({
        "schema": "hepta.native-generation.complete-continuation.v1",
        "scope": scope,
        "admitted_model_digest": receipt.admitted_model_digest().to_string(),
        "initial": {
            "session_id": initial.session_id, "version": initial.version,
            "state": initial.state, "remaining_refinements": initial.remaining_refinements,
            "remaining_units": initial.remaining_units,
            "observation_digest": initial.observation_digest.to_string(),
        },
        "terminal_values": receipt.terminal_values(),
        "refinement_charges": receipt.refinement_charges(),
    })
}
