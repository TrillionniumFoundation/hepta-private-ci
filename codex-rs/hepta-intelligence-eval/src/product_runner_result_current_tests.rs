//! Current cohort and provenance remain explicit in retained result bytes.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn current_result_keeps_complete_cohort_fields_and_refuses_changed_binding()
-> Result<(), ResultCodecErrorV1> {
    let original = evaluated_fixture(fixture());
    let bytes = encode(&original, limits())?;
    let recovered = decode(&bytes, limits())?;
    assert_eq!(
        recovered.product_plan.final_cohort_digest,
        original.product_plan.final_cohort_digest
    );
    assert_eq!(
        recovered.product_plan.cohort_receipt_seal,
        original.product_plan.cohort_receipt_seal
    );
    for cohort_seal in [false, true] {
        let mut changed = original.clone();
        if cohort_seal {
            changed.product_plan.cohort_receipt_seal = digest("changed-current-cohort-seal");
        } else {
            changed.product_plan.final_cohort_digest = digest("changed-current-cohort");
        }
        assert!(matches!(
            encode(&changed, limits()),
            Err(ResultCodecErrorV1::Integrity("product temporal receipt"))
        ));
    }
    Ok(())
}

#[test]
fn current_result_does_not_reinterpret_the_old_no_cohort_domain() -> Result<(), ResultCodecErrorV1>
{
    let bytes = encode(&evaluated_fixture(fixture()), limits())?;
    let mut old_domain = b"hepta.intelligence-eval.product-temporal-result.v1\0".to_vec();
    old_domain.extend_from_slice(&bytes[DOMAIN.len()..]);
    assert_eq!(
        decode(&old_domain, limits()),
        Err(ResultCodecErrorV1::Encoding)
    );
    Ok(())
}

#[test]
fn current_result_never_discards_execution_or_paired_provenance() {
    let original = evaluated_fixture(fixture());
    let mut authenticated = original.clone();
    authenticated.execution_evaluator =
        Some(codex_hepta_learning_ledger::AuthenticatedPrincipalV1 {
            principal_id: id("negative-test-evaluator"),
            credential_chain_digest: digest("negative-test-chain"),
            signing_key_digest: digest("negative-test-signing-key"),
            scope_digest: digest("negative-test-scope"),
            authority_epoch: 1,
            authenticated_at: 1,
            expires_at: 2,
        });
    assert_eq!(
        encode(&authenticated, limits()),
        Err(ResultCodecErrorV1::Integrity("retained result profile"))
    );
    let mut paired = original;
    paired.paired_input_digest = Some(digest("negative-test-paired-input"));
    assert_eq!(
        encode(&paired, limits()),
        Err(ResultCodecErrorV1::Integrity("retained result profile"))
    );
}
