//! Explicit synthetic timestamp/crypto contracts, not a runtime clock change.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn original_observer_ttl_does_not_renew_attestation_or_bypass_current_owner() {
    let mut observer=signer("observer","observer-controller",3,LearningEvidenceRoleV1::Observer);
    observer.revoked_at=Some(80);
    let trust=LearningEvidenceTrustV1 {scope_digest:digest("scope"),objective_digest:digest("objective"),authority_epoch:7,signers:vec![observer]};
    let verifier=must(LearningEvidenceVerifierV1::new(trust.clone()),"actual trust").with_activated_trust_window(10,95,None);
    let mut evidence=sign(&verifier,"observer",LearningEvidenceRoleV1::Observer,3,b"original stored fact");
    evidence.expires_at=30;
    evidence.signature=SigningKey::from_bytes(&[3;32]).sign(&evidence.signing_bytes()).to_bytes();
    let original=evidence.clone();
    assert_eq!(verifier.verify(LearningEvidenceRoleV1::Observer,&evidence,b"original stored fact",50),Err(SignedEvidenceError::ValidityWindow));
    let recorded=must(verifier.verify_recorded_observer_v1(&evidence,b"original stored fact",50),"past original attestation only");
    assert_eq!(evidence,original);
    assert_eq!(recorded.principal(),&trust.signers[0].principal);
    assert_eq!(recorded.revalidate_current_owner(&verifier,79),Ok(()));
    assert_eq!(recorded.revalidate_current_owner(&verifier,80),Err(SignedEvidenceError::Revoked));
    assert_eq!(verifier.verify_recorded_observer_v1(&evidence,b"original stored fact",80),Err(SignedEvidenceError::Revoked));
    assert_eq!(recorded.revalidate_current_owner(&verifier,96),Err(SignedEvidenceError::ValidityWindow));
    assert_eq!(recorded.revalidate_current_owner(&verifier,19),Err(SignedEvidenceError::ValidityWindow));
    let mut changed=trust.clone();changed.signers[0].roles=vec![LearningEvidenceRoleV1::Evaluator];
    let changed=must(LearningEvidenceVerifierV1::new(changed),"rotated role");
    assert_eq!(recorded.revalidate_current_owner(&changed,50),Err(SignedEvidenceError::ContextMismatch));
    let root_revoked=verifier.clone().with_activated_trust_window(10,95,Some(60));
    assert_eq!(recorded.revalidate_current_owner(&root_revoked,60),Err(SignedEvidenceError::Revoked));
    let future_current=verifier.clone().with_activated_trust_window(60,95,None);
    assert_eq!(recorded.revalidate_current_owner(&future_current,50),Err(SignedEvidenceError::ValidityWindow));
    let mut changed=evidence.clone();changed.issued_at=21;
    assert_eq!(verifier.verify_recorded_observer_v1(&changed,b"original stored fact",50),Err(SignedEvidenceError::InvalidSignature));
    assert_eq!(verifier.verify_recorded_observer_v1(&evidence,b"substituted fact",50),Err(SignedEvidenceError::PayloadMismatch));
    let mut no_scheduled_revocation=trust;no_scheduled_revocation.signers[0].revoked_at=None;
    let current=must(LearningEvidenceVerifierV1::new(no_scheduled_revocation),"unrevoked credential contract");
    let evidence=sign(&current,"observer",LearningEvidenceRoleV1::Observer,3,b"credential expiry contract");
    assert!(matches!(current.verify_recorded_observer_v1(&evidence,b"credential expiry contract",101),Err(SignedEvidenceError::Principal(_))));
}
