use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_authbus::IssuerRegistration;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;
use tempfile::TempDir;

use crate::EvidenceCandidateV1;
use crate::EvidenceClaimClassV1;
use crate::EvidenceDispositionV1;
use crate::EvidenceError;
use crate::EvidenceId;
use crate::EvidenceIssuerRoleV1;
use crate::EvidenceIssuerTrustBindingV1;
use crate::EvidenceReceiptKindV1;
use crate::HeptaEvidenceStore;
use crate::IndependentDecisionReceiptV1;
use crate::IndependentDecisionRoleV1;
use crate::IndependentDecisionV1;
use crate::QualificationEvidenceEnvelopeV1;
use crate::VerifyChainRequestV1;
use crate::evidence_set_digest;
use crate::qualification_append_scope_digest;
use crate::qualification_subject;

fn config(temp: &TempDir) -> SqliteConfig {
    SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(temp.path().to_path_buf()).expect("absolute temp path"),
    )
}

fn now_ms() -> u64 {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_millis(),
    )
    .expect("u64 millis")
}

fn candidate(tree: char) -> EvidenceCandidateV1 {
    EvidenceCandidateV1 {
        candidate_id: "candidate:kernel-evidence".to_string(),
        source_commit: "a".repeat(40),
        source_tree: tree.to_string().repeat(40),
    }
}

fn issuer(principal: &str, seed: u8) -> (IssuerRegistration, SigningKey) {
    let key = SigningKey::from_bytes(&[seed; 32]);
    (
        IssuerRegistration {
            issuer_id: StableId::new(principal).expect("principal"),
            key_epoch: Generation::new(/*value*/ 1).expect("epoch"),
            verifying_key: key.verifying_key().into(),
            revoked: false,
        },
        key,
    )
}

fn issuer_with_key(principal: &str, key: &SigningKey) -> IssuerRegistration {
    IssuerRegistration {
        issuer_id: StableId::new(principal).expect("principal"),
        key_epoch: Generation::new(/*value*/ 1).expect("epoch"),
        verifying_key: key.verifying_key().into(),
        revoked: false,
    }
}

fn trust_binding(
    issuer: &IssuerRegistration,
    role: EvidenceIssuerRoleV1,
) -> EvidenceIssuerTrustBindingV1 {
    EvidenceIssuerTrustBindingV1::from_registration(issuer, role)
}

fn evidence(
    id: &str,
    candidate: EvidenceCandidateV1,
    class: EvidenceClaimClassV1,
    role: EvidenceIssuerRoleV1,
    observed: u64,
    expires: Option<u64>,
    payload: serde_json::Value,
) -> QualificationEvidenceEnvelopeV1 {
    QualificationEvidenceEnvelopeV1 {
        schema_version: 1,
        evidence_id: EvidenceId::parse(id).expect("evidence id"),
        candidate,
        claim_class: class,
        receipt_kind: EvidenceReceiptKindV1::Evidence,
        issuer_role: role,
        payload,
        predecessor_evidence_id: None,
        target_evidence_id: None,
        observed_unix_ms: observed,
        expires_unix_ms: expires,
        asset_digests: Vec::new(),
    }
}

fn lineage(
    id: &str,
    predecessor: &str,
    target: &str,
    base: &QualificationEvidenceEnvelopeV1,
    kind: EvidenceReceiptKindV1,
    observed: u64,
) -> QualificationEvidenceEnvelopeV1 {
    QualificationEvidenceEnvelopeV1 {
        schema_version: 1,
        evidence_id: EvidenceId::parse(id).expect("evidence id"),
        candidate: base.candidate.clone(),
        claim_class: base.claim_class,
        receipt_kind: kind,
        issuer_role: base.issuer_role,
        payload: json!({"lineage": id}),
        predecessor_evidence_id: Some(EvidenceId::parse(predecessor).expect("predecessor")),
        target_evidence_id: Some(EvidenceId::parse(target).expect("target")),
        observed_unix_ms: observed,
        expires_unix_ms: None,
        asset_digests: Vec::new(),
    }
}

fn signed(
    envelope: &QualificationEvidenceEnvelopeV1,
    issuer: &IssuerRegistration,
    key: &SigningKey,
    sequence: u64,
    expires_at_ms: u64,
) -> SignedMessage {
    let bytes = crate::canonical::canonical_json(envelope).expect("canonical envelope");
    let claims = SignedMessageClaims {
        issuer_id: issuer.issuer_id.clone(),
        key_epoch: issuer.key_epoch,
        message_id: StableId::new(format!(
            "evidence-message:{}:{sequence}",
            envelope.evidence_id
        ))
        .expect("message id"),
        subject_id: qualification_subject(&envelope.candidate, envelope.issuer_role)
            .expect("qualification subject"),
        scope_digest: qualification_append_scope_digest(),
        payload_digest: Digest32::of_bytes(&bytes),
        sequence,
        expires_at_ms,
    };
    let signature = key.sign(&claims.signing_bytes()).to_bytes();
    SignedMessage {
        claims,
        signature: signature.into(),
    }
}

async fn append(
    store: &HeptaEvidenceStore,
    issuer: &IssuerRegistration,
    key: &SigningKey,
    envelope: &QualificationEvidenceEnvelopeV1,
    sequence: u64,
) -> Result<EvidenceId, EvidenceError> {
    let message = signed(
        envelope,
        issuer,
        key,
        sequence,
        now_ms().saturating_add(60_000),
    );
    store
        .qualification()
        .append_receipt(issuer, &message, envelope)
        .await
}

#[tokio::test]
async fn evid_01_one_principal_cannot_satisfy_generator_and_evaluator_independence() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (same_principal, key) = issuer("principal:shared", /*seed*/ 11);

    let generator = evidence(
        "evidence:generator",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Generator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(
        &store,
        &same_principal,
        &key,
        &generator,
        /*sequence*/ 1,
    )
    .await
    .expect("append generator");

    let evaluator = evidence(
        "evidence:evaluator",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(
        &store,
        &same_principal,
        &key,
        &evaluator,
        /*sequence*/ 1,
    )
    .await
    .expect("append evaluator");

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
                trust_binding(&same_principal, EvidenceIssuerRoleV1::Generator),
                trust_binding(&same_principal, EvidenceIssuerRoleV1::Evaluator),
            ],
        )
        .await
        .expect("verify");
    assert!(matches!(
        disposition,
        EvidenceDispositionV1::Conflicting { .. }
    ));
}

#[tokio::test]
async fn evid_01_distinct_authenticated_principals_satisfy_independence() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (generator_issuer, generator_key) = issuer("principal:generator", /*seed*/ 12);
    let (evaluator_issuer, evaluator_key) = issuer("principal:evaluator", /*seed*/ 13);
    let generator = evidence(
        "evidence:generator-distinct",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Generator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(
        &store,
        &generator_issuer,
        &generator_key,
        &generator,
        /*sequence*/ 1,
    )
    .await
    .expect("append generator");
    let evaluator = evidence(
        "evidence:evaluator-distinct",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(
        &store,
        &evaluator_issuer,
        &evaluator_key,
        &evaluator,
        /*sequence*/ 1,
    )
    .await
    .expect("append evaluator");

    assert!(matches!(
        store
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
                    trust_binding(&generator_issuer, EvidenceIssuerRoleV1::Generator),
                    trust_binding(&evaluator_issuer, EvidenceIssuerRoleV1::Evaluator),
                ],
            )
            .await
            .expect("verify"),
        EvidenceDispositionV1::Supported { .. }
    ));
}

#[tokio::test]
async fn evid_01_distinct_principals_sharing_one_signing_identity_are_not_independent() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let shared_key = SigningKey::from_bytes(&[41; 32]);
    let generator_issuer = issuer_with_key("principal:generator-shared-key", &shared_key);
    let evaluator_issuer = issuer_with_key("principal:evaluator-shared-key", &shared_key);

    let generator = evidence(
        "evidence:generator-shared-key",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Generator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(
        &store,
        &generator_issuer,
        &shared_key,
        &generator,
        /*sequence*/ 1,
    )
    .await
    .expect("append generator");

    let evaluator = evidence(
        "evidence:evaluator-shared-key",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(
        &store,
        &evaluator_issuer,
        &shared_key,
        &evaluator,
        /*sequence*/ 1,
    )
    .await
    .expect("append evaluator");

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
                trust_binding(&generator_issuer, EvidenceIssuerRoleV1::Generator),
                trust_binding(&evaluator_issuer, EvidenceIssuerRoleV1::Evaluator),
            ],
        )
        .await
        .expect("verify");
    assert!(matches!(
        disposition,
        EvidenceDispositionV1::Conflicting { .. }
    ));
}

#[tokio::test]
async fn current_trust_rotation_or_revocation_invalidates_positive_verification() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (issuer, key) = issuer("principal:current-trust", /*seed*/ 42);
    let receipt = evidence(
        "evidence:current-trust",
        candidate.clone(),
        EvidenceClaimClassV1::ExactSource,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        /*expires*/ None,
        json!({"exact_head": true}),
    );
    append(&store, &issuer, &key, &receipt, /*sequence*/ 1)
        .await
        .expect("append evidence");

    let request = VerifyChainRequestV1 {
        candidate,
        claim_class: EvidenceClaimClassV1::ExactSource,
        required_roles: vec![EvidenceIssuerRoleV1::Architecture],
        now_unix_ms: observed,
    };
    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &request,
                &[trust_binding(&issuer, EvidenceIssuerRoleV1::Architecture)],
            )
            .await
            .expect("verify current trust"),
        EvidenceDispositionV1::Supported { .. }
    ));

    let rotated_key = SigningKey::from_bytes(&[43; 32]);
    let rotated = issuer_with_key("principal:current-trust", &rotated_key);
    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &request,
                &[trust_binding(&rotated, EvidenceIssuerRoleV1::Architecture,)],
            )
            .await
            .expect("verify rotated trust"),
        EvidenceDispositionV1::Conflicting { .. }
    ));
    assert!(matches!(
        store
            .qualification()
            .verify_chain(&request, &[])
            .await
            .expect("verify revoked trust"),
        EvidenceDispositionV1::Conflicting { .. }
    ));
}

#[tokio::test]
async fn evid_02_wrong_tree_and_expired_candidate_are_unavailable() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let exact = candidate('b');
    let observed = now_ms();
    let expiry = observed.saturating_add(5_000);
    let (source_issuer, key) = issuer("principal:source", /*seed*/ 14);
    let receipt = evidence(
        "evidence:exact-source",
        exact.clone(),
        EvidenceClaimClassV1::ExactSource,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        Some(expiry),
        json!({"source": "exact"}),
    );
    append(&store, &source_issuer, &key, &receipt, /*sequence*/ 1)
        .await
        .expect("append source evidence");

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate: candidate('c'),
                    claim_class: EvidenceClaimClassV1::ExactSource,
                    required_roles: vec![EvidenceIssuerRoleV1::Architecture],
                    now_unix_ms: observed,
                },
                &[trust_binding(
                    &source_issuer,
                    EvidenceIssuerRoleV1::Architecture,
                )],
            )
            .await
            .expect("wrong tree verify"),
        EvidenceDispositionV1::Missing
    ));
    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate: exact,
                    claim_class: EvidenceClaimClassV1::ExactSource,
                    required_roles: vec![EvidenceIssuerRoleV1::Architecture],
                    now_unix_ms: expiry.saturating_add(1),
                },
                &[trust_binding(
                    &source_issuer,
                    EvidenceIssuerRoleV1::Architecture,
                )],
            )
            .await
            .expect("expired verify"),
        EvidenceDispositionV1::Expired { .. }
    ));
}

#[tokio::test]
async fn evid_03_corrupted_canonical_payload_fails_reopen() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("open evidence");
    let observed = now_ms();
    let (source_issuer, key) = issuer("principal:integrity", /*seed*/ 15);
    let receipt = evidence(
        "evidence:integrity",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Durability,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(&store, &source_issuer, &key, &receipt, /*sequence*/ 1)
        .await
        .expect("append integrity evidence");

    let mut connection = store.pool.acquire().await.expect("connection");
    sqlx::query("DROP TRIGGER qualification_evidence_no_update")
        .execute(&mut *connection)
        .await
        .expect("drop trigger");
    sqlx::query(
        "UPDATE qualification_evidence
         SET envelope_json = replace(envelope_json, '\"passed\":true', '\"passed\":false')
         WHERE evidence_id = 'evidence:integrity'",
    )
    .execute(&mut *connection)
    .await
    .expect("corrupt envelope");
    sqlx::query(
        "CREATE TRIGGER qualification_evidence_no_update
         BEFORE UPDATE ON qualification_evidence
         BEGIN
             SELECT RAISE(ABORT, 'qualification evidence is immutable');
         END",
    )
    .execute(&mut *connection)
    .await
    .expect("restore trigger");
    drop(connection);
    store.pool.close().await;

    assert!(matches!(
        HeptaEvidenceStore::open(&sqlite).await,
        Err(EvidenceError::Corrupt(_))
    ));
}

#[tokio::test]
async fn ordinary_append_rejects_historical_projection_drift_without_consuming_replay() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let observed = now_ms();
    let (source_issuer, key) = issuer("principal:append-integrity", /*seed*/ 54);
    let original = evidence(
        "evidence:append-integrity-original",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(&store, &source_issuer, &key, &original, /*sequence*/ 1)
        .await
        .expect("append original evidence");
    let next = evidence(
        "evidence:append-integrity-next",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true, "next": true}),
    );
    let message = signed(
        &next,
        &source_issuer,
        &key,
        /*sequence*/ 2,
        now_ms().saturating_add(60_000),
    );
    let original_projection: String = sqlx::query_scalar(
        "SELECT payload_sha256 FROM qualification_evidence
         WHERE evidence_id = 'evidence:append-integrity-original'",
    )
    .fetch_one(&store.pool)
    .await
    .expect("original payload projection");
    let changed_projection = codex_hepta_contracts::Sha256Digest::for_bytes(b"changed projection");
    let mut transaction = store.pool.begin().await.expect("import transaction");
    sqlx::query("DROP TRIGGER qualification_evidence_no_update")
        .execute(&mut *transaction)
        .await
        .expect("model imported historical projection");
    sqlx::query(
        "UPDATE qualification_evidence SET payload_sha256 = ?
         WHERE evidence_id = 'evidence:append-integrity-original'",
    )
    .bind(changed_projection.as_str())
    .execute(&mut *transaction)
    .await
    .expect("retain canonical envelope but change its projection");
    transaction.commit().await.expect("commit imported drift");
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&source_issuer, &message, &next)
            .await,
        Err(EvidenceError::Corrupt(detail))
            if detail.contains("payload digest differs from canonical payload")
    ));
    let mut transaction = store.pool.begin().await.expect("repair transaction");
    sqlx::query(
        "UPDATE qualification_evidence SET payload_sha256 = ?
         WHERE evidence_id = 'evidence:append-integrity-original'",
    )
    .bind(original_projection)
    .execute(&mut *transaction)
    .await
    .expect("restore the exact historical projection");
    sqlx::query(
        "CREATE TRIGGER qualification_evidence_no_update
         BEFORE UPDATE ON qualification_evidence
         BEGIN
             SELECT RAISE(ABORT, 'qualification evidence is immutable');
         END",
    )
    .execute(&mut *transaction)
    .await
    .expect("restore immutable evidence schema");
    transaction.commit().await.expect("commit exact repair");
    assert_eq!(
        store
            .qualification()
            .append_receipt(&source_issuer, &message, &next)
            .await
            .expect("the same signed attempt remains admissible after repair"),
        next.evidence_id
    );
}

#[tokio::test]
async fn evid_03_broken_predecessor_fails_reopen() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("open evidence");
    // Reserve the synthetic lineage timeline before the real append clock.
    let observed = now_ms().saturating_sub(/*rhs*/ 1);
    let (issuer, key) = issuer("principal:lineage", /*seed*/ 16);
    let base = evidence(
        "evidence:lineage-base",
        candidate('b'),
        EvidenceClaimClassV1::Conformance,
        EvidenceIssuerRoleV1::Reviewer,
        observed,
        /*expires*/ None,
        json!({"version": 1}),
    );
    append(&store, &issuer, &key, &base, /*sequence*/ 1)
        .await
        .expect("append base");
    let correction = lineage(
        "evidence:lineage-correction",
        base.evidence_id.as_str(),
        base.evidence_id.as_str(),
        &base,
        EvidenceReceiptKindV1::Correction,
        observed.saturating_add(1),
    );
    append(&store, &issuer, &key, &correction, /*sequence*/ 2)
        .await
        .expect("append correction");

    let mut connection = store.pool.acquire().await.expect("connection");
    sqlx::query("PRAGMA foreign_keys = OFF")
        .execute(&mut *connection)
        .await
        .expect("disable fk");
    sqlx::query("DROP TRIGGER qualification_evidence_no_update")
        .execute(&mut *connection)
        .await
        .expect("drop trigger");
    sqlx::query(
        "UPDATE qualification_evidence
         SET predecessor_evidence_id = 'evidence:missing'
         WHERE evidence_id = 'evidence:lineage-correction'",
    )
    .execute(&mut *connection)
    .await
    .expect("break predecessor");
    sqlx::query(
        "CREATE TRIGGER qualification_evidence_no_update
         BEFORE UPDATE ON qualification_evidence
         BEGIN
             SELECT RAISE(ABORT, 'qualification evidence is immutable');
         END",
    )
    .execute(&mut *connection)
    .await
    .expect("restore trigger");
    drop(connection);
    store.pool.close().await;

    assert!(matches!(
        HeptaEvidenceStore::open(&sqlite).await,
        Err(EvidenceError::Corrupt(_))
    ));
}

#[tokio::test]
async fn evid_04_fixture_cannot_satisfy_hardware_claim() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (issuer, key) = issuer("principal:fixture", /*seed*/ 17);
    let fixture = evidence(
        "evidence:fixture",
        candidate.clone(),
        EvidenceClaimClassV1::Fixture,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"environment": "fixture"}),
    );
    append(&store, &issuer, &key, &fixture, /*sequence*/ 1)
        .await
        .expect("append fixture");

    assert!(
        store
            .qualification()
            .query_claim(&candidate, EvidenceClaimClassV1::Hardware)
            .await
            .expect("hardware query")
            .is_empty()
    );
    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate,
                    claim_class: EvidenceClaimClassV1::Hardware,
                    required_roles: vec![EvidenceIssuerRoleV1::Evaluator],
                    now_unix_ms: observed,
                },
                &[trust_binding(&issuer, EvidenceIssuerRoleV1::Evaluator)],
            )
            .await
            .expect("hardware verify"),
        EvidenceDispositionV1::Missing
    ));
}

#[tokio::test]
async fn independent_decision_binds_candidate_principal_key_role_and_evidence_set() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let expiry = observed.saturating_add(30_000);
    let (reviewer, key) = issuer("principal:architecture", /*seed*/ 18);

    let source = evidence(
        "evidence:decision-source",
        candidate.clone(),
        EvidenceClaimClassV1::ExactSource,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        /*expires*/ None,
        json!({"exact_head": true}),
    );
    append(&store, &reviewer, &key, &source, /*sequence*/ 1)
        .await
        .expect("source");
    let refs = store
        .qualification()
        .query_claim(&candidate, EvidenceClaimClassV1::ExactSource)
        .await
        .expect("query source");
    let set_digest = evidence_set_digest(&refs).expect("evidence set digest");
    let signing_digest =
        codex_hepta_contracts::Sha256Digest::for_bytes(reviewer.verifying_key.as_bytes());
    let decision_id = "decision:architecture";
    let decision = IndependentDecisionReceiptV1 {
        decision_id: decision_id.to_string(),
        candidate_id: candidate.candidate_id.clone(),
        role: IndependentDecisionRoleV1::Architecture,
        principal_id: reviewer.issuer_id.to_string(),
        signing_identity_digest: signing_digest,
        evidence_set_digest: set_digest,
        decision: IndependentDecisionV1::Accept,
        conditions: Vec::new(),
        expires_unix_ms: expiry,
    };
    let envelope = evidence(
        decision_id,
        candidate.clone(),
        EvidenceClaimClassV1::IndependentDecision,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        Some(expiry),
        serde_json::to_value(decision).expect("decision value"),
    );
    append(&store, &reviewer, &key, &envelope, /*sequence*/ 2)
        .await
        .expect("append independent decision");

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate,
                    claim_class: EvidenceClaimClassV1::IndependentDecision,
                    required_roles: vec![EvidenceIssuerRoleV1::Architecture],
                    now_unix_ms: observed,
                },
                &[trust_binding(&reviewer, EvidenceIssuerRoleV1::Architecture,)],
            )
            .await
            .expect("verify decision"),
        EvidenceDispositionV1::Supported { .. }
    ));
}

#[tokio::test]
async fn independent_decision_validity_outlives_short_ingress_auth_ttl() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let decision_expiry = observed.saturating_add(3_600_000);
    let (reviewer, key) = issuer("principal:long-lived-architecture", /*seed*/ 25);

    let source = evidence(
        "evidence:long-lived-decision-source",
        candidate.clone(),
        EvidenceClaimClassV1::ExactSource,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        /*expires*/ None,
        json!({"exact_head": true}),
    );
    append(&store, &reviewer, &key, &source, /*sequence*/ 1)
        .await
        .expect("source");
    let refs = store
        .qualification()
        .query_claim(&candidate, EvidenceClaimClassV1::ExactSource)
        .await
        .expect("query source");
    let decision = IndependentDecisionReceiptV1 {
        decision_id: "decision:long-lived-architecture".to_string(),
        candidate_id: candidate.candidate_id.clone(),
        role: IndependentDecisionRoleV1::Architecture,
        principal_id: reviewer.issuer_id.to_string(),
        signing_identity_digest: codex_hepta_contracts::Sha256Digest::for_bytes(
            reviewer.verifying_key.as_bytes(),
        ),
        evidence_set_digest: evidence_set_digest(&refs).expect("evidence set digest"),
        decision: IndependentDecisionV1::Accept,
        conditions: Vec::new(),
        expires_unix_ms: decision_expiry,
    };
    let envelope = evidence(
        "decision:long-lived-architecture",
        candidate.clone(),
        EvidenceClaimClassV1::IndependentDecision,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        Some(decision_expiry),
        serde_json::to_value(decision).expect("decision value"),
    );

    // The AuthBus message is an admission-freshness envelope, not the durable
    // lifetime of the admitted independent decision.
    let short_lived_message = signed(
        &envelope,
        &reviewer,
        &key,
        /*sequence*/ 2,
        now_ms().saturating_add(5_000),
    );
    store
        .qualification()
        .append_receipt(&reviewer, &short_lived_message, &envelope)
        .await
        .expect("decision may outlive transport authentication ttl");

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate,
                    claim_class: EvidenceClaimClassV1::IndependentDecision,
                    required_roles: vec![EvidenceIssuerRoleV1::Architecture],
                    now_unix_ms: observed.saturating_add(60_000),
                },
                &[trust_binding(&reviewer, EvidenceIssuerRoleV1::Architecture,)],
            )
            .await
            .expect("verify durable decision after ingress ttl"),
        EvidenceDispositionV1::Supported { .. }
    ));
}

#[tokio::test]
async fn independent_decision_becomes_conflicting_when_candidate_evidence_set_changes() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let expiry = observed.saturating_add(30_000);
    let (reviewer, key) = issuer("principal:stale-review", /*seed*/ 22);

    let source = evidence(
        "evidence:stale-source",
        candidate.clone(),
        EvidenceClaimClassV1::ExactSource,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        /*expires*/ None,
        json!({"exact_head": true}),
    );
    append(&store, &reviewer, &key, &source, /*sequence*/ 1)
        .await
        .expect("source");
    let refs = store
        .qualification()
        .query_claim(&candidate, EvidenceClaimClassV1::ExactSource)
        .await
        .expect("query source");
    let decision = IndependentDecisionReceiptV1 {
        decision_id: "decision:stale-review".to_string(),
        candidate_id: candidate.candidate_id.clone(),
        role: IndependentDecisionRoleV1::Architecture,
        principal_id: reviewer.issuer_id.to_string(),
        signing_identity_digest: codex_hepta_contracts::Sha256Digest::for_bytes(
            reviewer.verifying_key.as_bytes(),
        ),
        evidence_set_digest: evidence_set_digest(&refs).expect("set digest"),
        decision: IndependentDecisionV1::Accept,
        conditions: Vec::new(),
        expires_unix_ms: expiry,
    };
    let decision_envelope = evidence(
        "decision:stale-review",
        candidate.clone(),
        EvidenceClaimClassV1::IndependentDecision,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        Some(expiry),
        serde_json::to_value(decision).expect("decision value"),
    );
    append(
        &store,
        &reviewer,
        &key,
        &decision_envelope,
        /*sequence*/ 2,
    )
    .await
    .expect("decision");

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate: candidate.clone(),
                    claim_class: EvidenceClaimClassV1::IndependentDecision,
                    required_roles: vec![EvidenceIssuerRoleV1::Architecture],
                    now_unix_ms: observed,
                },
                &[trust_binding(&reviewer, EvidenceIssuerRoleV1::Architecture,)],
            )
            .await
            .expect("initial decision"),
        EvidenceDispositionV1::Supported { .. }
    ));

    let registry = evidence(
        "evidence:stale-registry-change",
        candidate.clone(),
        EvidenceClaimClassV1::RegistrySnapshot,
        EvidenceIssuerRoleV1::Architecture,
        observed,
        /*expires*/ None,
        json!({"registry": "changed"}),
    );
    append(&store, &reviewer, &key, &registry, /*sequence*/ 3)
        .await
        .expect("registry evidence");

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate,
                    claim_class: EvidenceClaimClassV1::IndependentDecision,
                    required_roles: vec![EvidenceIssuerRoleV1::Architecture],
                    now_unix_ms: observed,
                },
                &[trust_binding(&reviewer, EvidenceIssuerRoleV1::Architecture,)],
            )
            .await
            .expect("stale decision"),
        EvidenceDispositionV1::Conflicting { .. }
    ));
}

#[tokio::test]
async fn exact_authenticated_retry_is_idempotent_but_payload_drift_conflicts() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let observed = now_ms();
    let (issuer, key) = issuer("principal:idempotent", /*seed*/ 19);
    let receipt = evidence(
        "evidence:idempotent",
        candidate('b'),
        EvidenceClaimClassV1::RegistrySnapshot,
        EvidenceIssuerRoleV1::Reviewer,
        observed,
        /*expires*/ None,
        json!({"revision": 1}),
    );
    let message = signed(
        &receipt,
        &issuer,
        &key,
        /*sequence*/ 1,
        observed.saturating_add(60_000),
    );
    let first = store
        .qualification()
        .append_receipt(&issuer, &message, &receipt)
        .await
        .expect("first append");
    let retry = store
        .qualification()
        .append_receipt(&issuer, &message, &receipt)
        .await
        .expect("exact retry");
    assert_eq!(first, retry);

    let mut changed = receipt.clone();
    changed.payload = json!({"revision": 2});
    let changed_message = signed(
        &changed,
        &issuer,
        &key,
        /*sequence*/ 2,
        observed.saturating_add(60_000),
    );
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&issuer, &changed_message, &changed)
            .await,
        Err(EvidenceError::IdempotencyConflict { .. })
    ));
}

#[tokio::test]
async fn correction_and_revocation_are_append_only_and_non_resurrecting() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite).await.expect("open");
    // Reserve the synthetic lineage timeline before the real append clock.
    let observed = now_ms().saturating_sub(/*rhs*/ 3);
    let (issuer, key) = issuer("principal:reviewer", /*seed*/ 20);
    let base = evidence(
        "evidence:revocable",
        candidate('b'),
        EvidenceClaimClassV1::Conformance,
        EvidenceIssuerRoleV1::Reviewer,
        observed,
        /*expires*/ None,
        json!({"version": 1}),
    );
    append(&store, &issuer, &key, &base, /*sequence*/ 1)
        .await
        .expect("base");
    let correction = lineage(
        "evidence:corrected",
        base.evidence_id.as_str(),
        base.evidence_id.as_str(),
        &base,
        EvidenceReceiptKindV1::Correction,
        observed.saturating_add(1),
    );
    append(&store, &issuer, &key, &correction, /*sequence*/ 2)
        .await
        .expect("correction");
    let revocation = lineage(
        "evidence:revoked",
        correction.evidence_id.as_str(),
        correction.evidence_id.as_str(),
        &correction,
        EvidenceReceiptKindV1::Revocation,
        observed.saturating_add(2),
    );
    append(&store, &issuer, &key, &revocation, /*sequence*/ 3)
        .await
        .expect("revocation");

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate: base.candidate.clone(),
                    claim_class: EvidenceClaimClassV1::Conformance,
                    required_roles: vec![EvidenceIssuerRoleV1::Reviewer],
                    now_unix_ms: observed.saturating_add(3),
                },
                &[trust_binding(&issuer, EvidenceIssuerRoleV1::Reviewer)],
            )
            .await
            .expect("verify revoked"),
        EvidenceDispositionV1::Missing
    ));
    store.pool.close().await;
    let reopened = HeptaEvidenceStore::open(&sqlite).await.expect("reopen");
    assert_eq!(
        reopened
            .qualification()
            .query_claim(&base.candidate, EvidenceClaimClassV1::Conformance)
            .await
            .expect("query history")
            .len(),
        3
    );
}

#[tokio::test]
async fn lineage_mutation_is_principal_scoped_with_security_revocation_exception() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite).await.expect("open");
    // Reserve the synthetic lineage timeline before the real append clock.
    let observed = now_ms().saturating_sub(/*rhs*/ 4);

    let (owner, owner_key) = issuer("principal:lineage-owner", /*seed*/ 22);
    let base = evidence(
        "evidence:lineage-owner-base",
        candidate('b'),
        EvidenceClaimClassV1::Conformance,
        EvidenceIssuerRoleV1::Reviewer,
        observed,
        /*expires*/ None,
        json!({"version": 1}),
    );
    append(&store, &owner, &owner_key, &base, /*sequence*/ 1)
        .await
        .expect("owner base");

    let (other, other_key) = issuer("principal:lineage-other", /*seed*/ 23);
    let forged_correction = lineage(
        "evidence:lineage-forged-correction",
        base.evidence_id.as_str(),
        base.evidence_id.as_str(),
        &base,
        EvidenceReceiptKindV1::Correction,
        observed.saturating_add(1),
    );
    assert!(matches!(
        append(
            &store,
            &other,
            &other_key,
            &forged_correction,
            /*sequence*/ 1
        )
        .await,
        Err(EvidenceError::InvalidRecord(message))
            if message == "qualification predecessor evidence cannot be corrected or revoked by another principal or role"
    ));

    let forged_revocation = lineage(
        "evidence:lineage-forged-revocation",
        base.evidence_id.as_str(),
        base.evidence_id.as_str(),
        &base,
        EvidenceReceiptKindV1::Revocation,
        observed.saturating_add(2),
    );
    assert!(matches!(
        append(
            &store,
            &other,
            &other_key,
            &forged_revocation,
            /*sequence*/ 1
        )
        .await,
        Err(EvidenceError::InvalidRecord(message))
            if message == "qualification predecessor evidence cannot be corrected or revoked by another principal or role"
    ));

    let (security, security_key) = issuer("principal:lineage-security", /*seed*/ 24);
    let mut security_revocation = lineage(
        "evidence:lineage-security-revocation",
        base.evidence_id.as_str(),
        base.evidence_id.as_str(),
        &base,
        EvidenceReceiptKindV1::Revocation,
        observed.saturating_add(3),
    );
    security_revocation.issuer_role = EvidenceIssuerRoleV1::Security;
    append(
        &store,
        &security,
        &security_key,
        &security_revocation,
        /*sequence*/ 1,
    )
    .await
    .expect("security revocation");

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate: base.candidate.clone(),
                    claim_class: EvidenceClaimClassV1::Conformance,
                    required_roles: vec![EvidenceIssuerRoleV1::Reviewer],
                    now_unix_ms: observed.saturating_add(4),
                },
                &[
                    trust_binding(&owner, EvidenceIssuerRoleV1::Reviewer),
                    trust_binding(&security, EvidenceIssuerRoleV1::Security),
                ],
            )
            .await
            .expect("verify security-revoked"),
        EvidenceDispositionV1::Missing
    ));

    store.pool.close().await;
    HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("reopen accepts authorized security revocation");
}

#[tokio::test]
async fn replay_sequence_is_consumed_atomically_with_insert() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let observed = now_ms();
    let (issuer, key) = issuer("principal:atomic", /*seed*/ 21);
    let first = evidence(
        "evidence:atomic-one",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"case": 1}),
    );
    append(&store, &issuer, &key, &first, /*sequence*/ 7)
        .await
        .expect("first sequence");

    let second = evidence(
        "evidence:atomic-two",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"case": 2}),
    );
    let replay = signed(
        &second,
        &issuer,
        &key,
        /*sequence*/ 7,
        observed.saturating_add(60_000),
    );
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&issuer, &replay, &second)
            .await,
        Err(EvidenceError::InvalidRecord(_))
    ));
    assert!(
        store
            .qualification()
            .query_claim(&second.candidate, second.claim_class)
            .await
            .expect("query")
            .iter()
            .all(|reference| reference.evidence_id != second.evidence_id)
    );
}

#[tokio::test]
async fn claim_query_rejects_more_than_512_references() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (issuer, key) = issuer("principal:query-bound", /*seed*/ 51);

    for index in 0_u64..=512 {
        if index == 512 {
            let accepted = store
                .qualification()
                .query_claim(&candidate, EvidenceClaimClassV1::MandatoryTests)
                .await
                .expect("all 512 valid authenticated references remain readable");
            assert_eq!(accepted.len(), 512);
            for (index, reference) in accepted.iter().enumerate() {
                assert_eq!(
                    reference.evidence_id.as_str(),
                    format!("evidence:query-bound:{index}")
                );
            }
        }
        let receipt = evidence(
            &format!("evidence:query-bound:{index}"),
            candidate.clone(),
            EvidenceClaimClassV1::MandatoryTests,
            EvidenceIssuerRoleV1::Evaluator,
            observed,
            /*expires*/ None,
            json!({"index": index}),
        );
        append(&store, &issuer, &key, &receipt, index + 1)
            .await
            .expect("append bounded evidence");
    }

    assert!(matches!(
        store
            .qualification()
            .query_claim(&candidate, EvidenceClaimClassV1::MandatoryTests)
            .await,
        Err(EvidenceError::InvalidRecord(message))
            if message.contains("exceeds 512 references")
    ));
}

#[tokio::test]
async fn predecessor_traversal_fails_closed_beyond_256_edges() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    // Reserve the synthetic lineage timeline before the real append clock.
    let observed = now_ms().saturating_sub(/*rhs*/ 300);
    let (issuer, key) = issuer("principal:traversal-bound", /*seed*/ 52);
    let base = evidence(
        "evidence:traversal:0",
        candidate('b'),
        EvidenceClaimClassV1::Conformance,
        EvidenceIssuerRoleV1::Reviewer,
        observed,
        /*expires*/ None,
        json!({"index": 0}),
    );
    append(&store, &issuer, &key, &base, /*sequence*/ 1)
        .await
        .expect("append base");

    let mut previous = base;
    for index in 1_u64..=257 {
        let next = lineage(
            &format!("evidence:traversal:{index}"),
            previous.evidence_id.as_str(),
            previous.evidence_id.as_str(),
            &previous,
            EvidenceReceiptKindV1::Correction,
            observed.saturating_add(index),
        );
        append(&store, &issuer, &key, &next, index + 1)
            .await
            .expect("append lineage");
        previous = next;
    }

    assert!(matches!(
        store
            .qualification()
            .verify_chain(
                &VerifyChainRequestV1 {
                    candidate: previous.candidate.clone(),
                    claim_class: EvidenceClaimClassV1::Conformance,
                    required_roles: vec![EvidenceIssuerRoleV1::Reviewer],
                    now_unix_ms: observed.saturating_add(300),
                },
                &[trust_binding(&issuer, EvidenceIssuerRoleV1::Reviewer)],
            )
            .await,
        Err(EvidenceError::Corrupt(message))
            if message.contains("traversal exhausted")
    ));
}

#[tokio::test]
async fn concurrent_store_handles_serialize_conflicting_evidence_identity() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let left_store = HeptaEvidenceStore::open(&sqlite).await.expect("open left");
    let right_store = HeptaEvidenceStore::open(&sqlite).await.expect("open right");
    let observed = now_ms();
    let (issuer, key) = issuer("principal:concurrent-writer", /*seed*/ 53);
    let left = evidence(
        "evidence:concurrent-id",
        candidate('b'),
        EvidenceClaimClassV1::RegistrySnapshot,
        EvidenceIssuerRoleV1::Reviewer,
        observed,
        /*expires*/ None,
        json!({"writer": "left"}),
    );
    let right = evidence(
        "evidence:concurrent-id",
        candidate('b'),
        EvidenceClaimClassV1::RegistrySnapshot,
        EvidenceIssuerRoleV1::Reviewer,
        observed,
        /*expires*/ None,
        json!({"writer": "right"}),
    );
    let left_message = signed(
        &left,
        &issuer,
        &key,
        /*sequence*/ 1,
        observed.saturating_add(60_000),
    );
    let right_message = signed(
        &right,
        &issuer,
        &key,
        /*sequence*/ 2,
        observed.saturating_add(60_000),
    );

    let left_qualification = left_store.qualification();
    let right_qualification = right_store.qualification();
    let (left_result, right_result) = tokio::join!(
        left_qualification.append_receipt(&issuer, &left_message, &left),
        right_qualification.append_receipt(&issuer, &right_message, &right),
    );
    let inserted = usize::from(left_result.is_ok()) + usize::from(right_result.is_ok());
    let conflicts = usize::from(matches!(
        left_result,
        Err(EvidenceError::IdempotencyConflict { .. })
    )) + usize::from(matches!(
        right_result,
        Err(EvidenceError::IdempotencyConflict { .. })
    ));
    assert_eq!(inserted, 1);
    assert_eq!(conflicts, 1);
}

#[tokio::test]
async fn failed_evidence_insert_rolls_back_authbus_replay_advance() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let observed = now_ms();
    let (issuer, key) = issuer("principal:atomic-fault", /*seed*/ 54);

    sqlx::query(
        "CREATE TRIGGER qualification_fault_injection
         BEFORE INSERT ON qualification_evidence
         WHEN NEW.evidence_id = 'evidence:fault-insert'
         BEGIN
             SELECT RAISE(ABORT, 'qualification fault injection');
         END",
    )
    .execute(&store.pool)
    .await
    .expect("install fault trigger");

    let failed = evidence(
        "evidence:fault-insert",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"fault": true}),
    );
    let failed_message = signed(
        &failed,
        &issuer,
        &key,
        /*sequence*/ 7,
        observed.saturating_add(60_000),
    );
    assert!(
        store
            .qualification()
            .append_receipt(&issuer, &failed_message, &failed)
            .await
            .is_err()
    );

    sqlx::query("DROP TRIGGER qualification_fault_injection")
        .execute(&store.pool)
        .await
        .expect("drop fault trigger");

    let retry = evidence(
        "evidence:fault-retry",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"fault": false}),
    );
    let retry_message = signed(
        &retry,
        &issuer,
        &key,
        /*sequence*/ 7,
        observed.saturating_add(60_000),
    );
    store
        .qualification()
        .append_receipt(&issuer, &retry_message, &retry)
        .await
        .expect("failed evidence insert must not consume replay sequence");
}

#[tokio::test]
async fn live_append_revalidates_warm_history_without_consuming_replay() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open evidence");
    let candidate = candidate('b');
    let observed = now_ms();
    let (issuer, key) = issuer("principal:live-integrity", /*seed*/ 52);
    let original = evidence(
        "evidence:live-integrity:original",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(&store, &issuer, &key, &original, /*sequence*/ 1)
        .await
        .expect("first receipt");
    let warm = evidence(
        "evidence:live-integrity:warm",
        candidate.clone(),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    append(&store, &issuer, &key, &warm, /*sequence*/ 2)
        .await
        .expect("validate warm history");
    let next = evidence(
        "evidence:live-integrity:next",
        candidate,
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        observed,
        /*expires*/ None,
        json!({"passed": true}),
    );
    let message = signed(
        &next,
        &issuer,
        &key,
        /*sequence*/ 3,
        now_ms().saturating_add(60_000),
    );

    // As in the existing corruption/reopen control, mutate through a separate
    // acquired connection then restore the original immutable-row trigger.
    let original_json =
        String::from_utf8(crate::qualification_envelope_bytes(&original).unwrap()).unwrap();
    let damaged_json = original_json.replace("\"passed\":true", "\"passed\":false");
    assert_ne!(damaged_json, original_json);
    for encoded in [&damaged_json, &original_json] {
        let mut connection = store.pool.acquire().await.expect("connection");
        sqlx::query("DROP TRIGGER qualification_evidence_no_update")
            .execute(&mut *connection)
            .await
            .expect("drop trigger");
        sqlx::query("UPDATE qualification_evidence SET envelope_json = ? WHERE evidence_id = ?")
            .bind(encoded)
            .bind(original.evidence_id.as_str())
            .execute(&mut *connection)
            .await
            .expect("write controlled history");
        sqlx::query(
            "CREATE TRIGGER qualification_evidence_no_update
             BEFORE UPDATE ON qualification_evidence
             BEGIN SELECT RAISE(ABORT, 'qualification evidence is immutable'); END",
        )
        .execute(&mut *connection)
        .await
        .expect("restore trigger");
        drop(connection);
        let result = store
            .qualification()
            .append_receipt(&issuer, &message, &next)
            .await;
        if encoded == &damaged_json {
            assert!(matches!(result, Err(EvidenceError::Corrupt(_))));
        } else {
            // The identical signed sequence still succeeds: rejection did not
            // consume replay or publish the unverified new receipt.
            assert_eq!(
                result.expect("same signed retry after repair"),
                next.evidence_id
            );
        }
    }
    assert_eq!(
        store
            .qualification()
            .query_claim(&original.candidate, EvidenceClaimClassV1::MandatoryTests)
            .await
            .expect("three valid receipts")
            .len(),
        3
    );
}

// These boundary tests exercise the original Source checks at the public
// Current qualification entry point; neither profile is an authority fallback.
fn qualification_pq_fixture() -> (
    IssuerRegistration,
    codex_hepta_contracts::pq_auth::PqNativeSigningKey,
) {
    use codex_hepta_authbus::AuthBusVerifyingKey;
    use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
    use codex_hepta_contracts::pq_auth::ml_dsa_65_key_id_from_spki;

    let seed = [113; 32];
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed.into());
    let key = PqNativeSigningKey::from_owned_seed(
        seed.into(),
        ml_dsa_65_key_id_from_spki(&spki).expect("PQ key identity"),
    )
    .expect("PQ signing fixture");
    let issuer = IssuerRegistration {
        issuer_id: StableId::new("issuer:qualification-pq-boundary").expect("issuer"),
        key_epoch: Generation::new(1).expect("epoch"),
        verifying_key: AuthBusVerifyingKey::from_pq_spki(&spki).expect("verifying key"),
        revoked: false,
    };
    (issuer, key)
}

fn qualification_pq_signed(
    envelope: &QualificationEvidenceEnvelopeV1,
    issuer: &IssuerRegistration,
    key: &codex_hepta_contracts::pq_auth::PqNativeSigningKey,
    sequence: u64,
    expires_at_ms: u64,
) -> SignedMessage {
    let bytes = crate::canonical::canonical_json(envelope).expect("canonical envelope");
    let claims = SignedMessageClaims {
        issuer_id: issuer.issuer_id.clone(),
        key_epoch: issuer.key_epoch,
        message_id: StableId::new(format!(
            "evidence-message:{}:{sequence}",
            envelope.evidence_id
        ))
        .expect("message id"),
        subject_id: qualification_subject(&envelope.candidate, envelope.issuer_role)
            .expect("qualification subject"),
        scope_digest: qualification_append_scope_digest(),
        payload_digest: Digest32::of_bytes(&bytes),
        sequence,
        expires_at_ms,
    };
    let signature = key
        .sign_exact_message(
            &claims.signing_bytes_for(codex_hepta_authbus::AuthBusAlgorithm::MlDsa65V2),
        )
        .expect("genuine PQ signature");
    SignedMessage {
        claims,
        signature: signature.into(),
    }
}

async fn qualification_and_replay_counts(store: &HeptaEvidenceStore) -> (i64, i64) {
    let receipts = sqlx::query_scalar("SELECT COUNT(*) FROM qualification_evidence")
        .fetch_one(&store.pool)
        .await
        .expect("receipt count");
    let replay = sqlx::query_scalar("SELECT COUNT(*) FROM authbus_replay_sequences")
        .fetch_one(&store.pool)
        .await
        .expect("replay count");
    (receipts, replay)
}

#[tokio::test]
async fn qualification_pq_admission_requires_the_pinned_issuer_before_replay_or_insert() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open");
    store
        .bind_authbus_profile(codex_hepta_authbus::AuthBusAlgorithm::MlDsa65V2)
        .await
        .expect("PQ profile");
    let (issuer, key) = qualification_pq_fixture();
    let envelope = evidence(
        "evidence:pq-pin-boundary",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        now_ms(),
        None,
        json!({"passed": true}),
    );
    let message =
        qualification_pq_signed(&envelope, &issuer, &key, 1, now_ms().saturating_add(60_000));
    let before = store
        .authbus_replay_frontier_digest()
        .await
        .expect("frontier");
    let pending_before = store
        .pending_authbus_restore_checkpoint()
        .await
        .expect("pending");
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&issuer, &message, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(_))
    ));
    assert_eq!(qualification_and_replay_counts(&store).await, (0, 0));
    assert_eq!(
        store.authbus_replay_frontier_digest().await.unwrap(),
        before
    );
    assert_eq!(
        store.pending_authbus_restore_checkpoint().await.unwrap(),
        pending_before
    );

    store
        .pin_authbus_issuer(&issuer)
        .await
        .expect("pin actual issuer");
    assert_eq!(
        store
            .qualification()
            .append_receipt(&issuer, &message, &envelope)
            .await
            .expect("same signed message remains admissible after pin"),
        envelope.evidence_id
    );
    assert_eq!(qualification_and_replay_counts(&store).await, (1, 1));
}

#[tokio::test]
async fn qualification_pq_deadline_bound_rejects_without_consuming_the_signed_sequence() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open");
    store
        .bind_authbus_profile(codex_hepta_authbus::AuthBusAlgorithm::MlDsa65V2)
        .await
        .expect("PQ profile");
    let (issuer, key) = qualification_pq_fixture();
    store.pin_authbus_issuer(&issuer).await.expect("pin");
    let envelope = evidence(
        "evidence:pq-deadline-boundary",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        now_ms(),
        None,
        json!({"passed": true}),
    );
    let overlong = qualification_pq_signed(
        &envelope,
        &issuer,
        &key,
        1,
        now_ms().saturating_add(600_000),
    );
    let before = store
        .authbus_replay_frontier_digest()
        .await
        .expect("frontier");
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&issuer, &overlong, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(_))
    ));
    assert_eq!(qualification_and_replay_counts(&store).await, (0, 0));
    assert_eq!(
        store.authbus_replay_frontier_digest().await.unwrap(),
        before
    );
    let bounded =
        qualification_pq_signed(&envelope, &issuer, &key, 1, now_ms().saturating_add(60_000));
    assert_eq!(
        store
            .qualification()
            .append_receipt(&issuer, &bounded, &envelope)
            .await
            .expect("bounded message can use the rejected sequence"),
        envelope.evidence_id
    );
    assert_eq!(qualification_and_replay_counts(&store).await, (1, 1));
}

#[tokio::test]
async fn qualification_verify1_payload_validation_precedes_replay_and_receipt_insertion() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open");
    let (issuer, key) = issuer("issuer:verify1-validation-boundary", 114);
    let mut envelope = evidence(
        "evidence:verify1-validation-boundary",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Evaluator,
        now_ms(),
        None,
        json!({"payload_type": "hepta.verify1.report"}),
    );
    let message = signed(&envelope, &issuer, &key, 1, now_ms().saturating_add(60_000));
    let before = store
        .authbus_replay_frontier_digest()
        .await
        .expect("frontier");
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&issuer, &message, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(_))
    ));
    assert_eq!(qualification_and_replay_counts(&store).await, (0, 0));
    assert_eq!(
        store.authbus_replay_frontier_digest().await.unwrap(),
        before
    );

    envelope.payload = json!({"passed": true});
    let message = signed(&envelope, &issuer, &key, 1, now_ms().saturating_add(60_000));
    assert_eq!(
        store
            .qualification()
            .append_receipt(&issuer, &message, &envelope)
            .await
            .expect("rejection did not consume replay or evidence identity"),
        envelope.evidence_id
    );
    assert_eq!(qualification_and_replay_counts(&store).await, (1, 1));
}
