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

#[test]
fn opaque_tokenizer_and_native_failures_keep_payload_independent_codes_and_no_retry() {
    let tokenizer_code = ContextCompilerV2Error::Tokenizer(String::new()).stable_code();
    let native_code = ContextCompilerV2Error::NativeBoundary(String::new()).stable_code();
    assert_ne!(tokenizer_code, native_code);
    assert_ne!(
        tokenizer_code,
        ContextCompilerV2Error::TokenizerProfileMismatch.stable_code()
    );
    for detail in [
        String::new(),
        "diagnostic payload".repeat(1024),
        "nonpublic marker \0\nother boundary detail".to_owned(),
    ] {
        let tokenizer = ContextCompilerV2Error::Tokenizer(detail.clone());
        let native = ContextCompilerV2Error::NativeBoundary(detail);
        assert_eq!(tokenizer.stable_code(), tokenizer_code);
        assert_eq!(native.stable_code(), native_code);
        assert_eq!(tokenizer.retry_class(), ContextCompilerV2RetryClass::Never);
        assert_eq!(native.retry_class(), ContextCompilerV2RetryClass::Never);
    }
}
