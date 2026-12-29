//! Functional current-owner rotation with the pre-existing synthetic fixture keys.
use codex_hepta_learning_ledger::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;

use super::super::support::digest;
use super::super::support::id;
use super::fixture::Setup;
use super::pair::TestResult;

#[derive(Clone, Copy)]
pub enum Change {
    DistributionOnly,
    ObserverRevoked,
}

pub fn rotate(setup: &mut Setup, change: Change) -> TestResult<codex_hepta_types::Digest32> {
    setup.trace.record("trust-rotation-request",json!({
        "change":match change {Change::DistributionOnly=>"distribution-only",Change::ObserverRevoked=>"observer-revoked"},
        "actual_owner":"same native LedgerWriter mutex",
    }))?;
    let signing = &setup.fixture.signing;
    let (digest, generation, now_ms, raw, signature) =
        setup
            .fixture
            .learning
            .with_writer(|writer| -> TestResult<_> {
                let now_ms = crate::authbus_ingress::now_ms()?;
                let generation = writer
                    .trust_generation()
                    .checked_add(1)
                    .ok_or("generation overflow")?;
                let keys = [11, 22, 33, 44];
                let roles = [
                    LearningEvidenceRoleV1::Generator,
                    LearningEvidenceRoleV1::Observer,
                    LearningEvidenceRoleV1::Evaluator,
                    LearningEvidenceRoleV1::CreditAllocator,
                ];
                let trust = LearningEvidenceTrustV1 {
                    scope_digest: digest("native-scope"),
                    objective_digest: signing.verifier.objective_digest(),
                    authority_epoch: 7,
                    signers: signing
                        .principals
                        .iter()
                        .zip(keys)
                        .zip(roles)
                        .map(|((principal, seed), role)| TrustedLearningSignerV1 {
                            principal: principal.clone(),
                            controller_id: id(&format!(
                                "{}-controller",
                                principal.principal_id.as_str()
                            )),
                            verifying_key: SigningKey::from_bytes(&[seed; 32])
                                .verifying_key()
                                .to_bytes(),
                            roles: vec![role],
                            revoked_at: match (change, role) {
                                (Change::ObserverRevoked, LearningEvidenceRoleV1::Observer) => {
                                    Some(now_ms)
                                }
                                _ => None,
                            },
                        })
                        .collect(),
                };
                let key = SigningKey::from_bytes(&[99; 32]);
                let root = LearningTrustRootV1 {
                    root_id: id("native-learning-root"),
                    scope_digest: digest("native-scope"),
                    verifying_key: key.verifying_key().to_bytes(),
                    valid_from: signing.now - 10_000,
                    expires_at: signing.now + 120_000,
                    revoked_at: None,
                };
                let mut distribution = SignedLearningTrustDistributionV1 {
                    distribution: LearningTrustDistributionV1 {
                        distribution_id: id(&format!("native-owner-successor-{generation}")),
                        generation,
                        effective_at: now_ms,
                        trust,
                    },
                    root_id: root.root_id.clone(),
                    issued_at: now_ms - 1,
                    expires_at: signing.now + 60_000,
                    signature: [0; 64],
                };
                let raw = distribution.signing_bytes()?;
                distribution.signature = key.sign(&raw).to_bytes();
                let signature = distribution.signature;
                let digest = writer.rotate_trust(&root, distribution, now_ms)?;
                Ok((digest, generation, now_ms, raw, signature))
            })??;
    setup.trace.record(
        "trust-rotation-return",
        json!({
            "actual_generation":generation,"actual_now_ms":now_ms,
            "distribution_digest":digest.to_string(),"original_signing_bytes":raw,
            "original_signature":signature.to_vec(),"grant_times_not_converted":true,
        }),
    )?;
    Ok(digest)
}
