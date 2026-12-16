use super::*;

use pretty_assertions::assert_eq;

#[test]
fn native_integrity_failure_keeps_a_distinct_sanitized_tool_code() {
    let FunctionCallError::RespondToModel(value) =
        store_error(CognitiveStoreError::NativeBoundary(
            "native result mismatch at /private/artifact".to_string(),
        ))
    else {
        panic!("native boundary failure must have a model-visible typed result");
    };
    assert_eq!(
        serde_json::from_str::<Value>(&value).expect("typed JSON"),
        json!({
            "error": {
                "code": "hepta_cognitive_native_boundary",
                "message": "cognitive native execution failed integrity validation"
            }
        })
    );
    assert!(!value.contains("/private/artifact"));
    assert!(!value.contains("hepta_cognitive_corrupt"));
    assert!(!value.contains("hepta_cognitive_unavailable"));
}

#[test]
fn production_mutation_preserves_the_native_boundary_class() {
    let FunctionCallError::RespondToModel(value) =
        mutation_error(ProductionCognitiveMutationError::Store(
            CognitiveStoreError::NativeBoundary("native invocation rejected".to_string()),
        ))
    else {
        panic!("production mutation must preserve a typed boundary error");
    };
    let value: Value = serde_json::from_str(&value).expect("typed JSON");
    assert_eq!(value["error"]["code"], "hepta_cognitive_native_boundary");
}
