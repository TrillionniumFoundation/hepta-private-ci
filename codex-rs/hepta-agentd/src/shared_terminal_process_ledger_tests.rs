//! Synthetic credentials exercise real disk recovery, not external authority.

use codex_hepta_learning_ledger::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;

use super::*;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::decision;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;

fn release_fixture(fixture: Fixture) -> (tempfile::TempDir, AgentdIdentity) {
    (fixture.root, fixture.identity)
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

pub(crate) fn descriptor(fixture: &Fixture, anchor: LedgerAnchor) -> Value {
    let now = fixture.signing.now;
    let keys = [11, 22, 33, 44].map(|seed| SigningKey::from_bytes(&[seed; 32]));
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::CreditAllocator,
    ];
    let names = ["generator", "observer", "evaluator", "credit_allocator"];
    let signers: Vec<_> = fixture
        .signing
        .principals
        .iter()
        .zip(&keys)
        .zip(roles)
        .map(|((principal, key), role)| TrustedLearningSignerV1 {
            principal: principal.clone(),
            controller_id: id(&format!("{}-controller", principal.principal_id.as_str())),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        })
        .collect();
    let root = SigningKey::from_bytes(&[99; 32]);
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution"),
            generation: 1,
            effective_at: now - 500,
            trust: LearningEvidenceTrustV1 {
                scope_digest: digest("native-scope"),
                objective_digest: fixture.signing.verifier.objective_digest(),
                authority_epoch: 7,
                signers: signers.clone(),
            },
        },
        root_id: id("native-learning-root"),
        issued_at: now - 600,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    signed.signature = root
        .sign(&signed.signing_bytes().expect("distribution bytes"))
        .to_bytes();
    let signers: Vec<_> = signers.iter().zip(names).map(|(signer, role)| {
        let p = &signer.principal;
        json!({
            "principal": {"principal_id":p.principal_id.to_string(),
                "credential_chain_digest":p.credential_chain_digest.to_string(),
                "signing_key_digest":p.signing_key_digest.to_string(),
                "scope_digest":p.scope_digest.to_string(),"authority_epoch":p.authority_epoch,
                "authenticated_at":p.authenticated_at,"expires_at":p.expires_at},
            "controller_id":signer.controller_id.to_string(),"verifying_key":hex(&signer.verifying_key),
            "roles":[role],"revoked_at":null
        })
    }).collect();
    let path = fixture
        .root
        .path()
        .canonicalize()
        .expect("canonical fixture");
    json!({
        "schema":"hepta.agentd.shared-learning-owner.v1",
        "agent_id":fixture.identity.agent_id.as_str(),"spawn_generation":1,
        "workspace":fixture.identity.workspace,"ledger":path.join("learning/ledger"),
        "witness":path.join("learning/witness"),"binding":digest("native-ledger-binding").to_string(),
        "max_records":64,"acknowledged_sequence":anchor.sequence,
        "acknowledged_chain_digest":anchor.chain_digest.to_string(),"required_trust_generation":1,
        "root":{"root_id":"native-learning-root","scope_digest":digest("native-scope").to_string(),
            "verifying_key":hex(&root.verifying_key().to_bytes()),"valid_from":now-10_000,
            "expires_at":now+120_000,"revoked_at":null},
        "distribution":{"root_id":"native-learning-root","issued_at":now-600,
            "expires_at":now+60_000,"signature":hex(&signed.signature),
            "distribution":{"distribution_id":"native-learning-distribution","generation":1,
                "effective_at":now-500,"trust":{"scope_digest":digest("native-scope").to_string(),
                    "objective_digest":fixture.signing.verifier.objective_digest().to_string(),
                    "authority_epoch":7,"signers":signers}}}
    })
}

fn write_descriptor(root: &Path, value: &Value) -> (std::path::PathBuf, Digest32) {
    let path = root
        .canonicalize()
        .expect("canonical root")
        .join("shared-learning.json");
    let bytes = serde_json::to_vec(value).expect("descriptor JSON");
    std::fs::write(&path, &bytes).expect("persist descriptor");
    (path, Digest32::of_bytes(&bytes))
}

#[tokio::test]
async fn restores_original_signed_history_and_preserves_single_writer_and_frontier() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let request = decision("bootstrap-original");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).expect("payload"),
    );
    let acknowledged = fixture
        .learning
        .with_writer(|writer| {
            writer.append_decision(
                Digest32::ZERO,
                request.clone(),
                &evidence,
                fixture.signing.now,
            )
        })
        .expect("sink")
        .expect("original append");
    let anchor = LedgerAnchor {
        sequence: acknowledged.sequence.get(),
        chain_digest: acknowledged.chain_digest,
    };
    let value = descriptor(&fixture, anchor);
    let expected_trust = fixture.signing.verifier.trust_digest();
    let (root, identity) = release_fixture(fixture);
    let (path, pin) = write_descriptor(root.path(), &value);
    let (learning, verifier) = load_shared_terminal_learning_owner_v1(&path, pin, &identity)
        .expect("restore signed original owner");
    assert_eq!(verifier.trust_digest(), expected_trust);
    assert_eq!(
        learning
            .with_writer(|writer| writer.witness_frontier())
            .expect("sink")
            .expect("frontier")
            .anchor,
        anchor
    );
    assert!(load_shared_terminal_learning_owner_v1(&path, pin, &identity).is_err());
    let historical = learning
        .with_writer(|writer| {
            writer.historical_decision_receipt(Digest32::ZERO, &request, &evidence)
        })
        .expect("sink")
        .expect("historical check")
        .expect("original receipt");
    assert_eq!(
        historical.state,
        HistoricalAppendStateV1::WitnessAcknowledged
    );
    assert_eq!(
        historical.append,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..acknowledged
        }
    );
    drop(learning);
    let mut stale = value.clone();
    stale["acknowledged_sequence"] = json!(0);
    stale["acknowledged_chain_digest"] = json!(Digest32::ZERO.to_string());
    let (path, stale_pin) = write_descriptor(root.path(), &stale);
    assert!(load_shared_terminal_learning_owner_v1(&path, stale_pin, &identity).is_err());
    let (path, pin) = write_descriptor(root.path(), &value);
    assert!(load_shared_terminal_learning_owner_v1(&path, pin, &identity).is_ok());
}

#[tokio::test]
async fn bad_signature_identity_and_digest_cannot_open_or_rewrite_history() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let value = descriptor(
        &fixture,
        LedgerAnchor {
            sequence: 0,
            chain_digest: Digest32::ZERO,
        },
    );
    let (root, identity) = release_fixture(fixture);
    let files = [
        root.path().join("learning/ledger"),
        root.path().join("learning/witness"),
    ];
    let before = files
        .each_ref()
        .map(|path| std::fs::read(path).expect("original bytes"));
    for mutation in 0..4 {
        let mut changed = value.clone();
        match mutation {
            0 => changed["distribution"]["signature"] = json!("00".repeat(64)),
            1 => changed["spawn_generation"] = json!(2),
            2 => changed["required_trust_generation"] = json!(2),
            3 => changed["root"]["unexpected_authority"] = json!(true),
            _ => unreachable!(),
        }
        let (path, pin) = write_descriptor(root.path(), &changed);
        assert!(load_shared_terminal_learning_owner_v1(&path, pin, &identity).is_err());
    }
    let (path, _) = write_descriptor(root.path(), &value);
    assert!(load_shared_terminal_learning_owner_v1(&path, digest("wrong pin"), &identity).is_err());
    assert_eq!(
        files
            .each_ref()
            .map(|path| std::fs::read(path).expect("unchanged bytes")),
        before
    );
}

#[tokio::test]
async fn missing_or_aliased_witness_is_never_bootstrapped() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let mut value = descriptor(
        &fixture,
        LedgerAnchor {
            sequence: 0,
            chain_digest: Digest32::ZERO,
        },
    );
    let (root, identity) = release_fixture(fixture);
    let missing = root
        .path()
        .canonicalize()
        .expect("root")
        .join("missing-witness");
    value["witness"] = json!(missing);
    let (path, pin) = write_descriptor(root.path(), &value);
    assert!(load_shared_terminal_learning_owner_v1(&path, pin, &identity).is_err());
    assert!(!missing.exists());
    value["witness"] = value["ledger"].clone();
    let (path, pin) = write_descriptor(root.path(), &value);
    assert!(load_shared_terminal_learning_owner_v1(&path, pin, &identity).is_err());
}
