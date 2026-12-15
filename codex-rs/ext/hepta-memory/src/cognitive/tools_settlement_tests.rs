use codex_extension_api::FunctionCallError;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::ProductionCognitiveMutationError;
use serde_json::Value;
use serde_json::json;

use super::mutation_error;

#[test]
fn uncertain_transaction_settlement_requires_owner_recovery_without_leaking_details() {
    for operation in ["begin", "commit", "rollback"] {
        let FunctionCallError::RespondToModel(encoded) = mutation_error(
            ProductionCognitiveMutationError::TransactionSettlementUnknown {
                operation,
                source: CognitiveStoreError::Unavailable(format!(
                    "private {operation} diagnostic: /private/cognitive.sqlite; credential=secret"
                )),
            },
        ) else {
            panic!("uncertain settlement must return a model-visible error");
        };
        let actual: Value = serde_json::from_str(&encoded).expect("typed error JSON");
        assert_eq!(
            actual,
            json!({
                "error": {
                    "code": "hepta_cognitive_transaction_settlement_unknown",
                    "message": "cognitive mutation settlement is unknown; do not retry until original owner recovery confirms settlement"
                }
            })
        );
    }
}
