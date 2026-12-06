use super::*;

#[test]
fn ungoverned_typed_split_is_denied_before_runtime_final_use_binding() {
    assert!(matches!(
        reject_ungoverned_split_operation_v1(TopologyOperationV2::Split),
        Err(RuntimeTopologyExecutionError::ControlCutoverUnbound)
    ));
    // Ordinary non-Split lifecycle candidates keep their existing
    // independently signed Final-use and migration validation paths.
    assert!(reject_ungoverned_split_operation_v1(TopologyOperationV2::Replace).is_ok());
    assert!(reject_ungoverned_split_operation_v1(TopologyOperationV2::Rewire).is_ok());
}
