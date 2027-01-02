//! Synthetic credentials, original strict process-loader descriptors and stores.
//! The producer closes its original writer before loading these exact files.
//! Adapted from the existing process ledger/artifact qualification helpers.
use super::owners::Signing;
use super::owners::digest;
use super::owners::id;
use crate::TestResult;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;
use std::path::Path;
use std::path::PathBuf;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

pub(super) fn create(
    root: &Path,
    identity: &AgentdIdentity,
    signing: &Signing,
    anchor: LedgerAnchor,
) -> TestResult<(PathBuf, Digest32)> {
    let write = |name: &str, value: Value| -> TestResult<Value> {
        let path = root.join(name);
        let bytes = serde_json::to_vec(&value)?;
        std::fs::write(&path, &bytes)?;
        Ok(json!({"path":path,"digest":Digest32::of_bytes(&bytes).to_string()}))
    };
    let value = json!({
        "schema":"hepta.agentd.shared-terminal-process.v1",
        "agent_id":identity.agent_id.as_str(),"spawn_generation":identity.spawn_generation,
        "workspace":identity.workspace,"queue_capacity":4,"parameter_scope":"native.terminal",
        "learning":write("learning.json", learning(root, identity, signing, anchor)?)?,
        "artifacts":write("artifacts.json", artifacts(root, identity, signing.now)?)?,
        "intuition":{"policy_profile_digest":digest("native-policy-profile").to_string(),
            "policy_digest":digest("native-policy").to_string(),"policy_generation":1,
            "objective_class_digest":digest("native-objective-class").to_string(),
            "model_artifact_digest":digest("native-model").to_string(),
            "scorer_contract_digest":digest("native-scorer").to_string(),
            "calibration_artifact_digest":digest("native-calibration").to_string(),
            "ood_artifact_digest":digest("native-ood").to_string(),
            "risk_rule_digest":digest("native-risk-rule").to_string(),"rng_owner_digest":null}
    });
    let bytes = serde_json::to_vec(&value)?;
    let path = root.join("shared-process.json");
    std::fs::write(&path, &bytes)?;
    Ok((path, Digest32::of_bytes(&bytes)))
}

fn learning(
    root_path: &Path,
    identity: &AgentdIdentity,
    signing: &Signing,
    anchor: LedgerAnchor,
) -> TestResult<Value> {
    let now = signing.now;
    let keys = [11, 22, 33, 44].map(|seed| SigningKey::from_bytes(&[seed; 32]));
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::CreditAllocator,
    ];
    let names = ["generator", "observer", "evaluator", "credit_allocator"];
    let signers: Vec<_> = signing
        .principals
        .iter()
        .zip(&keys)
        .zip(roles)
        .map(
            |((principal, key), role)| -> TestResult<TrustedLearningSignerV1> {
                Ok(TrustedLearningSignerV1 {
                    principal: principal.clone(),
                    controller_id: id(&format!("{}-controller", principal.principal_id.as_str()))?,
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![role],
                    revoked_at: None,
                })
            },
        )
        .collect::<TestResult<Vec<_>>>()?;
    let root = SigningKey::from_bytes(&[99; 32]);
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution")?,
            generation: 1,
            effective_at: now - 500,
            trust: LearningEvidenceTrustV1 {
                scope_digest: digest("native-scope"),
                objective_digest: signing.verifier.objective_digest(),
                authority_epoch: 7,
                signers: signers.clone(),
            },
        },
        root_id: id("native-learning-root")?,
        issued_at: now - 600,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    signed.signature = root.sign(&signed.signing_bytes()?).to_bytes();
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
    let path = root_path.canonicalize()?;
    Ok(json!({
        "schema":"hepta.agentd.shared-learning-owner.v1",
        "agent_id":identity.agent_id.as_str(),"spawn_generation":1,
        "workspace":identity.workspace,"ledger":path.join("learning/ledger"),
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
                    "objective_digest":signing.verifier.objective_digest().to_string(),
                    "authority_epoch":7,"signers":signers}}}
    }))
}

fn artifacts(root: &Path, identity: &AgentdIdentity, now: u64) -> TestResult<Value> {
    let artifact_root = root.join("process-artifacts");
    std::fs::create_dir(&artifact_root)?;
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("process.authority")?,
        registry_id: id("process.withdrawals")?,
        scope_id: id("process.scope")?,
    });
    let withdrawal_path = root.join("withdrawals.snapshot");
    let receipt = write_dataset_withdrawal_snapshot(
        CreateOnlyArtifactFile::create(&withdrawal_path)?,
        &withdrawals,
        digest("withdrawal.storage"),
    )?;
    let scope = receipt.scope_digest;
    let key = SigningKey::from_bytes(&[9; 32]);
    let key_digest = Digest32::of_bytes(&key.verifying_key().to_bytes());
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("process.lease")?,
        producer_id: id("process.producer")?,
        registry_id: id("process.registry")?,
        withdrawal_scope_digest: scope,
        signer_id: id("process.signer")?,
        signing_key_digest: key_digest,
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    let signer = json!({"signer_id":"process.signer","verifying_key":hex(&key.verifying_key().to_bytes()),
        "minimum_authority_epoch":1,"maximum_authority_epoch":1,
        "valid_from":now-1_000,"expires_at":now+120_000,"revoked_at":null});
    Ok(json!({
        "schema":"hepta.agentd.shared-artifact-owner.v1","agent_id":identity.agent_id.as_str(),
        "spawn_generation":identity.spawn_generation,"workspace":identity.workspace,
        "root":artifact_root,"storage_binding":digest("artifact.storage").to_string(),
        "trust":{"registry_id":"process.registry","withdrawal_scope_digest":scope.to_string(),
            "minimum_registry_generation":1,"genesis_predecessor_head_digest":Digest32::ZERO.to_string(),
            "minimum_authority_epoch":1,"writer_signers":[signer],"head_signers":[signer]},
        "writer_lease":{"lease_id":"process.lease","producer_id":"process.producer",
            "registry_id":"process.registry","withdrawal_scope_digest":scope.to_string(),
            "signer_id":"process.signer","signing_key_digest":key_digest.to_string(),
            "authority_epoch":1,"lease_generation":1,"issued_at":lease.issued_at,
            "expires_at":lease.expires_at,"signature":hex(&lease.signature)},
        "recovery":{"mode":"genesis"},"withdrawals":withdrawal_path,
        "withdrawal_receipt":{"binding":receipt.binding.to_string(),"scope_digest":scope.to_string(),
            "head_digest":receipt.head_digest.to_string(),"file_digest":receipt.file_digest.to_string(),
            "records":receipt.records,"encoded_bytes":receipt.encoded_bytes}
    }))
}
