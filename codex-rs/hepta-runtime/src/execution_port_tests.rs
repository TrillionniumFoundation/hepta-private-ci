use pretty_assertions::assert_eq;

use super::*;

#[test]
fn production_default_always_denies_execution() {
    let port = RuntimeExecutionPortV1::new();
    assert_eq!(port.cutover, RuntimeCutoverStageV1::ShadowOnly);
    let classes = [
        ExecutionClass::ReadOnlyInspection,
        ExecutionClass::FileRead,
        ExecutionClass::NonDestructiveBuild,
        ExecutionClass::RestrictedFileWrite,
        ExecutionClass::DurableProcess,
        ExecutionClass::PrivilegedAction,
        ExecutionClass::CrossHostDevice,
    ];
    for class in classes {
        assert!(!port.cutover.permits(class));
    }
}

#[test]
fn staged_capability_never_skips_prerequisites() {
    assert!(RuntimeCutoverStageV1::FileRead.permits(ExecutionClass::FileRead));
    assert!(RuntimeCutoverStageV1::FileRead.permits(ExecutionClass::ReadOnlyInspection));
    assert!(!RuntimeCutoverStageV1::FileRead.permits(ExecutionClass::DurableProcess));
    assert!(!RuntimeCutoverStageV1::PrivilegedAction.permits(ExecutionClass::CrossHostDevice));
}
