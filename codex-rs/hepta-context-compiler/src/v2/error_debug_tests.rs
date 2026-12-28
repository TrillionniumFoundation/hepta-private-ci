use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::ContextAdmissionBindingV2;
use crate::ContextAdmissionRecordV2;
use crate::ContextAdmissionSnapshotV2;
use crate::ContextAdmissionVerifierV2;
use crate::ContextCompilerV2Error;
use crate::ContextRoleV2;
use crate::verify_admission_snapshot_v2;
use crate::verify_admission_v2;

struct FixtureVerifier;

impl ContextAdmissionVerifierV2 for FixtureVerifier {
    fn verifier_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"error-format-fixture-verifier")
    }

    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        record.record_digest == record.compute_digest()
    }

    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        snapshot.snapshot_digest == snapshot.compute_digest()
    }
}

#[test]
fn secret_admission_error_redacts_diagnostics_and_retains_typed_payload() {
    let item_id = match StableId::new("item:private-diagnostic-fixture") {
        Ok(value) => value,
        Err(error) => panic!("bounded fixture identity: {error:?}"),
    };
    let scope_digest = Digest32::of_bytes(b"error-format-fixture-scope");
    let authority_domain_digest = Digest32::of_bytes(b"error-format-fixture-authority");
    let observed_unix_ms = 10;
    let revocation_epoch = 1;
    let raw_snapshot = match ContextAdmissionSnapshotV2::new(
        match StableId::new("snapshot:error-format") {
            Ok(value) => value,
            Err(error) => panic!("snapshot identity: {error:?}"),
        },
        scope_digest,
        authority_domain_digest,
        observed_unix_ms,
        revocation_epoch,
        Vec::new(),
        /*revocation_set_complete*/ true,
        /*predecessor_snapshot_digest*/ None,
    ) {
        Ok(value) => value,
        Err(error) => panic!("valid fixture snapshot: {error:?}"),
    };
    let snapshot = match verify_admission_snapshot_v2(raw_snapshot, &FixtureVerifier) {
        Ok(value) => value,
        Err(error) => panic!("verified fixture cut: {error:?}"),
    };
    let issued_unix_ms = 1;
    let expires_unix_ms = 100;
    let record = match ContextAdmissionRecordV2::new(
        match StableId::new("admission:error-format") {
            Ok(value) => value,
            Err(error) => panic!("admission identity: {error:?}"),
        },
        ContextAdmissionBindingV2 {
            item_id: item_id.clone(),
            role: ContextRoleV2::UntrustedEvidence,
            content_digest: Digest32::of_bytes(b"rejected fixture content"),
            source_digest: Digest32::of_bytes(b"error-format-fixture-source"),
            generation_vector_digest: Digest32::of_bytes(b"error-format-fixture-generation"),
            scope_digest,
            authority_domain_digest,
            contains_secret: true,
        },
        issued_unix_ms,
        expires_unix_ms,
    ) {
        Ok(value) => value,
        Err(error) => panic!("structurally valid secret fixture: {error:?}"),
    };
    let error = match verify_admission_v2(record, &snapshot, &FixtureVerifier) {
        Err(error) => error,
        Ok(_) => panic!("the original secret admission must remain rejected"),
    };

    assert_eq!(
        [
            format!("{error}"),
            format!("{error:#}"),
            format!("{error:?}"),
            format!("{error:#?}"),
            format!("{:?}", Some(&error)),
        ],
        [
            "SecretRejected([REDACTED])",
            "SecretRejected([REDACTED])",
            "SecretRejected([REDACTED])",
            "SecretRejected([REDACTED])",
            "Some(SecretRejected([REDACTED]))",
        ]
    );
    assert_eq!(
        error.clone(),
        ContextCompilerV2Error::SecretRejected(item_id.to_string())
    );
    let ContextCompilerV2Error::SecretRejected(retained_item_id) = error else {
        panic!("the original typed secret rejection must be preserved");
    };
    assert!(
        retained_item_id == item_id.as_str(),
        "typed secret-rejection payload changed"
    );
}

#[test]
fn non_secret_error_debug_and_display_keep_existing_shapes() {
    let cases = [
        (
            ContextCompilerV2Error::InvalidTokenBudget,
            "InvalidTokenBudget",
            "InvalidTokenBudget",
        ),
        (
            ContextCompilerV2Error::EmptyDigest("content"),
            "EmptyDigest(\"content\")",
            "EmptyDigest(\n    \"content\",\n)",
        ),
        (
            ContextCompilerV2Error::DuplicateCandidate("item:fixture".to_owned()),
            "DuplicateCandidate(\"item:fixture\")",
            "DuplicateCandidate(\n    \"item:fixture\",\n)",
        ),
        (
            ContextCompilerV2Error::InsufficientMandatoryBudget {
                required_tokens: 100,
                token_budget: 40,
            },
            "InsufficientMandatoryBudget { required_tokens: 100, token_budget: 40 }",
            "InsufficientMandatoryBudget {\n    required_tokens: 100,\n    token_budget: 40,\n}",
        ),
        (
            ContextCompilerV2Error::SerializedTokenBudgetExceeded {
                serialized_tokens: 120,
                token_budget: 80,
            },
            "SerializedTokenBudgetExceeded { serialized_tokens: 120, token_budget: 80 }",
            "SerializedTokenBudgetExceeded {\n    serialized_tokens: 120,\n    token_budget: 80,\n}",
        ),
    ];
    for (error, compact, pretty) in cases {
        assert_eq!(
            [
                format!("{error:?}"),
                format!("{error}"),
                format!("{error:#?}")
            ],
            [compact, compact, pretty],
        );
    }
}
