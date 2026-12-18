use crate::ContextCompilerV2Error;

use super::ContextCompilerV2ErrorExt;
use super::ContextCompilerV2RetryClass;

#[test]
fn stable_codes_and_retry_classes_are_explicit() {
    let stale = ContextCompilerV2Error::StaleAdmissionSnapshot;
    assert_eq!(stale.stable_code(), "CTX_V2_ADMISSION_SNAPSHOT_STALE");
    assert_eq!(
        stale.retry_class(),
        ContextCompilerV2RetryClass::RefreshAuthority
    );

    let encoding = ContextCompilerV2Error::DeliveryEvidenceEncodingFailed;
    assert_eq!(
        encoding.stable_code(),
        "CTX_V2_DELIVERY_EVIDENCE_ENCODING_FAILED"
    );
    assert_eq!(encoding.retry_class(), ContextCompilerV2RetryClass::Never);

    let terminal = ContextCompilerV2Error::MissingTerminalObservation;
    assert_eq!(terminal.stable_code(), "CTX_V2_PROVIDER_TERMINAL_MISSING");
    assert_eq!(
        terminal.retry_class(),
        ContextCompilerV2RetryClass::ReconcileProvider
    );
}
