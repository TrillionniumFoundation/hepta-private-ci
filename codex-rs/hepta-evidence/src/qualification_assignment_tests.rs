use codex_hepta_types::Generation;
use serde_json::json;
use tempfile::TempDir;

use crate::EvidenceClaimClassV1;
use crate::EvidenceDispositionV1;
use crate::EvidenceIssuerRoleV1;
use crate::HeptaEvidenceStore;
use crate::VerifyChainRequestV1;

use super::append;
use super::candidate;
use super::config;
use super::evidence;
use super::issuer;
use super::issuer_with_key;
use super::now_ms;
use super::trust_binding;

#[tokio::test]
async fn failed_role_candidate_cannot_release_ancestor_principal() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (generator, generator_key) = issuer("principal:shared", /*seed*/ 61);
    let (mut first, first_key) = issuer("principal:shared", /*seed*/ 62);
    let (mut second, second_key) = issuer("principal:shared", /*seed*/ 63);
    first.key_epoch = Generation::new(/*value*/ 2).expect("second epoch");
    second.key_epoch = Generation::new(/*value*/ 3).expect("third epoch");

    for (id, registration, key, role) in [
        (
            "evidence:assignment-generator",
            &generator,
            &generator_key,
            EvidenceIssuerRoleV1::Generator,
        ),
        (
            "evidence:assignment-evaluator-first",
            &first,
            &first_key,
            EvidenceIssuerRoleV1::Evaluator,
        ),
        (
            "evidence:assignment-evaluator-second",
            &second,
            &second_key,
            EvidenceIssuerRoleV1::Evaluator,
        ),
    ] {
        let envelope = evidence(
            id,
            candidate.clone(),
            EvidenceClaimClassV1::MandatoryTests,
            role,
            observed,
            /*expires*/ None,
            json!({"passed": true}),
        );
        append(&store, registration, key, &envelope, /*sequence*/ 1)
            .await
            .expect("append authenticated evidence");
    }

    // Both evaluator candidates conflict with the generator's principal.
    // Rejecting the first must not release that ancestor's occupied identity.
    let references = store
        .qualification()
        .query_claim(&candidate, EvidenceClaimClassV1::MandatoryTests)
        .await
        .expect("all three references");
    let disposition = store
        .qualification()
        .verify_chain(
            &VerifyChainRequestV1 {
                candidate,
                claim_class: EvidenceClaimClassV1::MandatoryTests,
                required_roles: vec![
                    EvidenceIssuerRoleV1::Generator,
                    EvidenceIssuerRoleV1::Evaluator,
                ],
                now_unix_ms: observed,
            },
            &[
                trust_binding(&generator, EvidenceIssuerRoleV1::Generator),
                trust_binding(&first, EvidenceIssuerRoleV1::Evaluator),
                trust_binding(&second, EvidenceIssuerRoleV1::Evaluator),
            ],
        )
        .await
        .expect("verify authenticated roles");
    assert!(matches!(
        disposition,
        EvidenceDispositionV1::Conflicting { evidence, reason }
            if evidence == references
                && reason == "required independent roles cannot be assigned to distinct authenticated principals and signing identities"
    ));
}

#[tokio::test]
async fn role_assignment_backtracks_after_signing_identity_conflict() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (first, shared_key) = issuer("principal:a-generator", /*seed*/ 64);
    let (second, second_key) = issuer("principal:b-generator", /*seed*/ 65);
    let evaluator = issuer_with_key("principal:c-evaluator", &shared_key);

    // Append in the reverse generator order. Assignment still visits the
    // lexicographically first principal, whose key conflicts with the evaluator.
    for (id, registration, key, role) in [
        (
            "evidence:assignment-generator-second",
            &second,
            &second_key,
            EvidenceIssuerRoleV1::Generator,
        ),
        (
            "evidence:assignment-generator-first",
            &first,
            &shared_key,
            EvidenceIssuerRoleV1::Generator,
        ),
        (
            "evidence:assignment-evaluator",
            &evaluator,
            &shared_key,
            EvidenceIssuerRoleV1::Evaluator,
        ),
    ] {
        let envelope = evidence(
            id,
            candidate.clone(),
            EvidenceClaimClassV1::MandatoryTests,
            role,
            observed,
            /*expires*/ None,
            json!({"passed": true}),
        );
        append(&store, registration, key, &envelope, /*sequence*/ 1)
            .await
            .expect("append authenticated evidence");
    }

    let references = store
        .qualification()
        .query_claim(&candidate, EvidenceClaimClassV1::MandatoryTests)
        .await
        .expect("all three references");
    let disposition = store
        .qualification()
        .verify_chain(
            &VerifyChainRequestV1 {
                candidate,
                claim_class: EvidenceClaimClassV1::MandatoryTests,
                required_roles: vec![
                    EvidenceIssuerRoleV1::Generator,
                    EvidenceIssuerRoleV1::Evaluator,
                ],
                now_unix_ms: observed,
            },
            &[
                trust_binding(&first, EvidenceIssuerRoleV1::Generator),
                trust_binding(&second, EvidenceIssuerRoleV1::Generator),
                trust_binding(&evaluator, EvidenceIssuerRoleV1::Evaluator),
            ],
        )
        .await
        .expect("verify authenticated roles");
    assert!(matches!(
        disposition,
        EvidenceDispositionV1::Supported { evidence } if evidence == references
    ));
}
