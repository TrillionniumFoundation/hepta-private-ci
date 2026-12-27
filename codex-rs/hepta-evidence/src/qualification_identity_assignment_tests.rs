//! Pure identity-assignment invariants, without an evidence store or admission.
//!
//! Synthetic rows exercise only the role/principal/signing-identity projection
//! consumed by the matcher. They are not authenticated qualification receipts.

use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use serde_json::Value;

use super::EvidenceCandidateV1;
use super::EvidenceClaimClassV1;
use super::EvidenceId;
use super::EvidenceIssuerRoleV1;
use super::EvidenceReceiptKindV1;
use super::QualificationEvidenceEnvelopeV1;
use super::StoredQualificationEvidence;
use super::roles_have_distinct_authenticated_identities;

type SyntheticIdentity = (&'static str, &'static str);

const ROLES: [EvidenceIssuerRoleV1; 3] = [
    EvidenceIssuerRoleV1::Generator,
    EvidenceIssuerRoleV1::Evaluator,
    EvidenceIssuerRoleV1::Reviewer,
];

const ROLE_ORDERS: [[usize; 3]; 6] = [
    [0, 1, 2],
    [0, 2, 1],
    [1, 0, 2],
    [1, 2, 0],
    [2, 0, 1],
    [2, 1, 0],
];

fn synthetic_rows(candidates: &[Vec<SyntheticIdentity>; 3]) -> Vec<StoredQualificationEvidence> {
    let mut rows = Vec::new();
    for (role, identities) in ROLES.iter().zip(candidates) {
        for &(principal, signing_identity) in identities {
            let ordinal = rows.len() + 1;
            rows.push(StoredQualificationEvidence {
                seq: i64::try_from(ordinal).expect("bounded synthetic sequence"),
                envelope: QualificationEvidenceEnvelopeV1 {
                    schema_version: 1,
                    evidence_id: EvidenceId::parse(format!("evidence:identity:{ordinal}"))
                        .expect("synthetic evidence identifier"),
                    candidate: EvidenceCandidateV1 {
                        candidate_id: "candidate:identity-assignment".to_string(),
                        source_commit: "a".repeat(40),
                        source_tree: "b".repeat(40),
                    },
                    claim_class: EvidenceClaimClassV1::MandatoryTests,
                    receipt_kind: EvidenceReceiptKindV1::Evidence,
                    issuer_role: *role,
                    payload: Value::Null,
                    predecessor_evidence_id: None,
                    target_evidence_id: None,
                    observed_unix_ms: 1,
                    expires_unix_ms: None,
                    asset_digests: Vec::new(),
                },
                issuer_principal_id: principal.to_string(),
                issuer_key_epoch: 1,
                issuer_signing_identity_sha256: Sha256Digest::for_bytes(
                    signing_identity.as_bytes(),
                ),
                auth_message_id: format!("synthetic-identity:{ordinal}"),
                auth_sequence: u64::try_from(ordinal).expect("bounded synthetic sequence"),
                auth_expires_at_ms: 2,
                payload_sha256: Sha256Digest::for_bytes(b"synthetic identity row"),
                envelope_sha256: Sha256Digest::for_bytes(b"synthetic identity row"),
            });
        }
    }
    rows
}

fn cartesian_oracle(candidates: &[Vec<SyntheticIdentity>; 3]) -> bool {
    candidates[0].iter().any(|first| {
        candidates[1].iter().any(|second| {
            candidates[2].iter().any(|third| {
                first.0 != second.0
                    && first.0 != third.0
                    && second.0 != third.0
                    && first.1 != second.1
                    && first.1 != third.1
                    && second.1 != third.1
            })
        })
    })
}

#[test]
fn synthetic_three_role_assignments_match_cartesian_oracle() {
    const IDENTITIES: [SyntheticIdentity; 4] = [
        ("principal:a", "key:a"),
        ("principal:a", "key:b"),
        ("principal:b", "key:c"),
        ("principal:c", "key:d"),
    ];
    const SUBSET_COUNT: usize = 1 << IDENTITIES.len();

    // Every subset for each of three distinct roles: 16^3 = 4,096 bounded
    // collections. The oracle enumerates triples without mutable reservations.
    for generator in 0..SUBSET_COUNT {
        for evaluator in 0..SUBSET_COUNT {
            for reviewer in 0..SUBSET_COUNT {
                let masks = [generator, evaluator, reviewer];
                let candidates = masks.map(|mask| {
                    let mut identities = Vec::new();
                    for (index, identity) in IDENTITIES.iter().enumerate() {
                        if mask & (1 << index) != 0 {
                            identities.push(*identity);
                        }
                    }
                    identities
                });
                let rows = synthetic_rows(&candidates);
                assert_eq!(
                    roles_have_distinct_authenticated_identities(&ROLES, &rows)
                        .expect("bounded synthetic assignment"),
                    cartesian_oracle(&candidates),
                    "candidate masks {masks:?}",
                );
            }
        }
    }
}

#[test]
fn legal_assignments_are_independent_of_role_and_candidate_order_or_duplicates() {
    let candidates = [
        vec![("principal:a", "key:a"), ("principal:b", "key:b")],
        vec![("principal:a", "key:a")],
        vec![("principal:c", "key:c")],
    ];
    let mut reversed = candidates.clone();
    for identities in &mut reversed {
        identities.reverse();
    }
    let mut repeated = candidates.clone();
    for identities in &mut repeated {
        identities.extend_from_within(..);
    }

    for candidates in [candidates, reversed, repeated] {
        let rows = synthetic_rows(&candidates);
        for order in ROLE_ORDERS {
            let roles = order.map(|index| ROLES[index]);
            assert!(
                roles_have_distinct_authenticated_identities(&roles, &rows)
                    .expect("bounded synthetic assignment"),
                "legal assignment for role order {order:?}",
            );
        }
    }
}

#[test]
fn signing_identity_collisions_preserve_reservations_and_legal_alternatives() {
    let with_alternative = [
        vec![
            ("principal:a", "key:shared"),
            ("principal:b", "key:alternative"),
        ],
        vec![("principal:c", "key:shared")],
        vec![("principal:d", "key:third")],
    ];
    let without_alternative = [
        vec![("principal:a", "key:shared")],
        vec![("principal:c", "key:shared")],
        vec![("principal:d", "key:third")],
    ];

    for (candidates, expected) in [(with_alternative, true), (without_alternative, false)] {
        let rows = synthetic_rows(&candidates);
        for order in ROLE_ORDERS {
            let roles = order.map(|index| ROLES[index]);
            assert_eq!(
                roles_have_distinct_authenticated_identities(&roles, &rows)
                    .expect("bounded synthetic assignment"),
                expected,
                "signing identity constraint for role order {order:?}",
            );
        }
    }
}

#[test]
fn bounded_assignment_error_is_not_an_independence_verdict() {
    let roles = [
        EvidenceIssuerRoleV1::Generator,
        EvidenceIssuerRoleV1::Evaluator,
        EvidenceIssuerRoleV1::Reviewer,
        EvidenceIssuerRoleV1::Architecture,
        EvidenceIssuerRoleV1::Durability,
        EvidenceIssuerRoleV1::Learning,
        EvidenceIssuerRoleV1::Security,
        EvidenceIssuerRoleV1::Operator,
        EvidenceIssuerRoleV1::Documentation,
        EvidenceIssuerRoleV1::TerminalObserver,
        EvidenceIssuerRoleV1::ProductWriter,
        EvidenceIssuerRoleV1::Selector,
        EvidenceIssuerRoleV1::Loader,
    ];
    let template = synthetic_rows(&[
        vec![("principal:template", "key:template")],
        Vec::new(),
        Vec::new(),
    ])
    .remove(/*index*/ 0);
    let mut rows = Vec::new();
    // Twelve roles compete for eleven identities. Two separate Loader
    // identities keep the aggregate count sufficient, so the registered
    // search budget, rather than the cheap aggregate check, stops the search.
    for role in &roles[..12] {
        for identity in 0..11 {
            let mut row = template.clone();
            row.envelope.issuer_role = *role;
            row.issuer_principal_id = format!("principal:shared:{identity}");
            row.issuer_signing_identity_sha256 =
                Sha256Digest::for_bytes(format!("key:shared:{identity}").as_bytes());
            rows.push(row);
        }
    }
    for identity in 0..2 {
        let mut row = template.clone();
        row.envelope.issuer_role = EvidenceIssuerRoleV1::Loader;
        row.issuer_principal_id = format!("principal:loader:{identity}");
        row.issuer_signing_identity_sha256 =
            Sha256Digest::for_bytes(format!("key:loader:{identity}").as_bytes());
        rows.push(row);
    }
    assert!(rows.len() <= super::QUALIFICATION_EVIDENCE_MAX_QUERY_RESULTS);
    assert!(matches!(
        roles_have_distinct_authenticated_identities(&roles, &rows),
        Err(super::EvidenceError::InvalidRecord(reason))
            if reason == "qualification identity assignment exceeds the bounded search budget"
    ));
}

#[test]
fn empty_required_roles_keep_the_existing_qualification_semantics() {
    assert!(
        roles_have_distinct_authenticated_identities(&[], &[]).expect("empty required-role policy")
    );
}
