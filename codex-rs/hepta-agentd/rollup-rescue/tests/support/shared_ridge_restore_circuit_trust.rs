//! Trusted test bootstrap for the Ledger owner, separate from model sidecars.
//! Capture is called only in process A. Restore only verifies saved signatures.

use super::*;

pub(super) fn capture(writer: &LedgerWriter) -> serde_json::Value {
    let (root, signed) = crate::support::signed_trust_fixture();
    let signers = signed
        .distribution
        .trust
        .signers
        .iter()
        .map(|signer| {
            let p = &signer.principal;
            serde_json::json!({
                "principal_id": p.principal_id.as_str(),
                "credential_chain_digest": p.credential_chain_digest.to_string(),
                "signing_key_digest": p.signing_key_digest.to_string(),
                "scope_digest": p.scope_digest.to_string(),
                "authority_epoch": p.authority_epoch,
                "authenticated_at": p.authenticated_at, "expires_at": p.expires_at,
                "controller_id": signer.controller_id.as_str(),
                "verifying_key": signer.verifying_key.as_slice(),
                "roles": signer.roles.iter().map(|role| format!("{role:?}")).collect::<Vec<_>>(),
                "revoked_at": signer.revoked_at
            })
        })
        .collect::<Vec<_>>();
    let value = serde_json::json!({
        "root": {
            "root_id": root.root_id.as_str(), "scope_digest": root.scope_digest.to_string(),
            "verifying_key": root.verifying_key.as_slice(),
            "valid_from": root.valid_from, "expires_at": root.expires_at,
            "revoked_at": root.revoked_at
        },
        "signed": {
            "root_id": signed.root_id.as_str(), "issued_at": signed.issued_at,
            "expires_at": signed.expires_at, "signature": signed.signature.as_slice(),
            "distribution_id": signed.distribution.distribution_id.as_str(),
            "generation": signed.distribution.generation,
            "effective_at": signed.distribution.effective_at,
            "scope_digest": signed.distribution.trust.scope_digest.to_string(),
            "objective_digest": signed.distribution.trust.objective_digest.to_string(),
            "authority_epoch": signed.distribution.trust.authority_epoch,
            "signers": signers
        },
        "expected_distribution_digest": writer.trust_distribution_digest().to_string(),
        "expected_trust_digest": writer.verifier().trust_digest().to_string()
    });
    let (decoded_root, decoded_signed) = decode(&value);
    assert_eq!((&decoded_root, &decoded_signed), (&root, &signed));
    let activated = activate_learning_trust(&root, signed, /*previous*/ None, /*now*/ 50).unwrap();
    assert_eq!(
        activated.distribution_digest(),
        writer.trust_distribution_digest()
    );
    assert_eq!(
        activated.verifier().trust_digest(),
        writer.verifier().trust_digest()
    );
    assert_eq!(
        restore(&value).distribution_digest(),
        writer.trust_distribution_digest()
    );
    value
}

fn saved_digest(value: &serde_json::Value, field: &str) -> Digest32 {
    value[field].as_str().unwrap().parse().unwrap()
}

fn saved_bytes<const N: usize>(value: &serde_json::Value, field: &str) -> [u8; N] {
    let bytes: Vec<u8> = serde_json::from_value(value[field].clone()).unwrap();
    bytes.try_into().unwrap()
}

fn decode(value: &serde_json::Value) -> (LearningTrustRootV1, SignedLearningTrustDistributionV1) {
    let raw_root = &value["root"];
    let root = LearningTrustRootV1 {
        root_id: id(raw_root["root_id"].as_str().unwrap()),
        scope_digest: saved_digest(raw_root, "scope_digest"),
        verifying_key: saved_bytes(raw_root, "verifying_key"),
        valid_from: raw_root["valid_from"].as_u64().unwrap(),
        expires_at: raw_root["expires_at"].as_u64().unwrap(),
        revoked_at: raw_root["revoked_at"].as_u64(),
    };
    let raw = &value["signed"];
    let signers = raw["signers"]
        .as_array()
        .unwrap()
        .iter()
        .map(|signer| {
            let roles = signer["roles"]
                .as_array()
                .unwrap()
                .iter()
                .map(|role| match role.as_str().unwrap() {
                    "Generator" => LearningEvidenceRoleV1::Generator,
                    "Observer" => LearningEvidenceRoleV1::Observer,
                    "CreditAllocator" => LearningEvidenceRoleV1::CreditAllocator,
                    "Evaluator" => LearningEvidenceRoleV1::Evaluator,
                    "UnlearningAuthority" => LearningEvidenceRoleV1::UnlearningAuthority,
                    _ => panic!("unknown role in the trusted test bootstrap"),
                })
                .collect();
            TrustedLearningSignerV1 {
                principal: AuthenticatedPrincipalV1 {
                    principal_id: id(signer["principal_id"].as_str().unwrap()),
                    credential_chain_digest: saved_digest(signer, "credential_chain_digest"),
                    signing_key_digest: saved_digest(signer, "signing_key_digest"),
                    scope_digest: saved_digest(signer, "scope_digest"),
                    authority_epoch: signer["authority_epoch"].as_u64().unwrap(),
                    authenticated_at: signer["authenticated_at"].as_u64().unwrap(),
                    expires_at: signer["expires_at"].as_u64().unwrap(),
                },
                controller_id: id(signer["controller_id"].as_str().unwrap()),
                verifying_key: saved_bytes(signer, "verifying_key"),
                roles,
                revoked_at: signer["revoked_at"].as_u64(),
            }
        })
        .collect();
    let signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id(raw["distribution_id"].as_str().unwrap()),
            generation: raw["generation"].as_u64().unwrap(),
            effective_at: raw["effective_at"].as_u64().unwrap(),
            trust: LearningEvidenceTrustV1 {
                scope_digest: saved_digest(raw, "scope_digest"),
                objective_digest: saved_digest(raw, "objective_digest"),
                authority_epoch: raw["authority_epoch"].as_u64().unwrap(),
                signers,
            },
        },
        root_id: id(raw["root_id"].as_str().unwrap()),
        issued_at: raw["issued_at"].as_u64().unwrap(),
        expires_at: raw["expires_at"].as_u64().unwrap(),
        signature: saved_bytes(raw, "signature"),
    };
    (root, signed)
}

pub(super) fn restore(value: &serde_json::Value) -> ActivatedLearningTrustV1 {
    let (root, signed) = decode(value);
    let activated = activate_learning_trust(&root, signed, /*previous*/ None, /*now*/ 50).unwrap();
    assert_eq!(
        activated.distribution_digest().to_string(),
        value["expected_distribution_digest"].as_str().unwrap()
    );
    assert_eq!(
        activated.verifier().trust_digest().to_string(),
        value["expected_trust_digest"].as_str().unwrap()
    );
    activated
}
