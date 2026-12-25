use super::*;

#[test]
fn source_and_current_diagnostic_codes_remain_distinct() {
    let error = ContextCompilerV2Error::SecretRejected("secret".to_owned());
    assert_eq!(
        Source16dContextCompilerV2ErrorExt::stable_code(&error),
        "ctx_v2_secret_rejected"
    );
    assert_eq!(
        crate::ContextCompilerV2ErrorExt::stable_code(&error),
        "CTX_V2_SECRET_REJECTED"
    );
    assert_eq!(
        crate::ContextCompilerV2ErrorExt::retry_class(&error),
        crate::ContextCompilerV2RetryClass::Never
    );
    assert_eq!(
        source16d_context_error_code_v2(&ContextCompilerV2Error::DeliveryEvidenceEncodingFailed),
        "ctx_v2_delivery_evidence_encoding_failed"
    );
}
