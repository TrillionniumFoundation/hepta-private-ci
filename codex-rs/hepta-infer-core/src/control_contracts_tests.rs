use pretty_assertions::assert_eq;

use super::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

const NOW: u64 = 1_000_000;

struct Keys {
    manifest: SigningKey,
    quota: SigningKey,
    resource: SigningKey,
    data: SigningKey,
    receipt: SigningKey,
    operator_a: SigningKey,
    operator_b: SigningKey,
}

fn keys() -> Keys {
    Keys {
        manifest: SigningKey::from_bytes(&[1; 32]),
        quota: SigningKey::from_bytes(&[2; 32]),
        resource: SigningKey::from_bytes(&[3; 32]),
        data: SigningKey::from_bytes(&[4; 32]),
        receipt: SigningKey::from_bytes(&[5; 32]),
        operator_a: SigningKey::from_bytes(&[6; 32]),
        operator_b: SigningKey::from_bytes(&[7; 32]),
    }
}

fn trust(keys: &Keys) -> ControlTrustStore {
    let entry =
        |key_id: &str, signer_id: &str, role: TrustRole, key: &SigningKey| -> TrustKey {
            TrustKey {
                key_id: key_id.to_string(),
                signer_id: signer_id.to_string(),
                role,
                verifying_key: key.verifying_key().to_bytes(),
                not_before_authority_epoch: 1,
                not_after_authority_epoch: 9,
                revoked_at_authority_epoch: None,
            }
        };
    ControlTrustStore::new(vec![
        entry(
            "manifest-key",
            "manifest-authority",
            TrustRole::ManifestAuthority,
            &keys.manifest,
        ),
        entry(
            "quota-key",
            "quota-authority",
            TrustRole::QuotaAuthority,
            &keys.quota,
        ),
        entry(
            "resource-key",
            "resource-authority",
            TrustRole::ResourceAuthority,
            &keys.resource,
        ),
        entry(
            "data-key",
            "data-authority",
            TrustRole::DataAuthority,
            &keys.data,
        ),
        entry(
            "receipt-key",
            "provider-reconciler",
            TrustRole::ReconciliationIssuer,
            &keys.receipt,
        ),
        entry(
            "operator-key-a",
            "operator-a",
            TrustRole::RetirementOperator,
            &keys.operator_a,
        ),
        entry(
            "operator-key-b",
            "operator-b",
            TrustRole::RetirementOperator,
            &keys.operator_b,
        ),
    ])
    .unwrap()
}

fn manifest() -> ExecutionManifest {
    ExecutionManifest {
        schema_version: 1,
        manifest_id: "manifest-1".into(),
        issuer_id: "manifest-authority".into(),
        authority_epoch: 3,
        provider_id: "provider-1".into(),
        model_id: "model-1".into(),
        model_revision: "revision-1".into(),
        model_digest: "1".repeat(64),
        tokenizer_id: "tokenizer-1".into(),
        tokenizer_version: "version-1".into(),
        tokenizer_digest: "2".repeat(64),
        template_id: "template-1".into(),
        template_digest: "3".repeat(64),
        runtime_abi: "runtime.v1".into(),
        runtime_digest: "4".repeat(64),
        adapter_abi: "adapter.v1".into(),
        adapter_digest: "5".repeat(64),
        payload_digest: "6".repeat(64),
        policy_digest: "7".repeat(64),
    }
}

fn signed_bundle(keys: &Keys) -> SignedExecutionAuthorityBundle {
    let manifest = manifest();
    let manifest_digest = digest_domain(
        b"hepta.inference-control.manifest.v1\0",
        &serde_json::to_vec(&manifest).unwrap(),
    )
    .unwrap();
    let bundle = ExecutionAuthorityBundle {
        schema_version: 1,
        request_id: "request-1".into(),
        principal_id: "principal-1".into(),
        manifest,
        quota_lease: QuotaLease {
            schema_version: 1,
            lease_id: "quota-1".into(),
            authority_id: "quota-authority".into(),
            authority_epoch: 3,
            request_id: "request-1".into(),
            principal_id: "principal-1".into(),
            manifest_digest: manifest_digest.clone(),
            maximum_input_tokens: 100,
            maximum_output_tokens: 200,
            maximum_cost_microunits: 50_000,
            valid_from_unix_ms: NOW - 10,
            valid_until_unix_ms: NOW + 1_000,
        },
        resource_lease: ResourceLease {
            schema_version: 1,
            lease_id: "resource-1".into(),
            authority_id: "resource-authority".into(),
            authority_epoch: 3,
            request_id: "request-1".into(),
            worker_id: "worker-1".into(),
            worker_generation: 4,
            manifest_digest,
            cpu_millis: 1_000,
            memory_bytes: 1024 * 1024,
            accelerator_count: 1,
            accelerator_profile_digest: "8".repeat(64),
            valid_from_unix_ms: NOW - 10,
            valid_until_unix_ms: NOW + 1_000,
        },
        output_policy: OutputDataPolicy {
            schema_version: 1,
            policy_id: "policy-1".into(),
            authority_id: "data-authority".into(),
            authority_epoch: 3,
            classification: OutputClassification::Internal,
            storage_mode: OutputStorageMode::DigestOnly,
            maximum_retention_ms: 2_000,
            delete_after_unix_ms: NOW + 1_000,
            encryption_key_id: None,
            encrypted_store_namespace: None,
        },
    };
    let message = bundle.signing_bytes().unwrap();
    let signature = |key_id: &str, signer_id: &str, key: &SigningKey| ControlSignature {
        key_id: key_id.into(),
        signer_id: signer_id.into(),
        signature: key.sign(&message).to_bytes().to_vec(),
    };
    SignedExecutionAuthorityBundle {
        bundle,
        signatures: vec![
            signature("manifest-key", "manifest-authority", &keys.manifest),
            signature("quota-key", "quota-authority", &keys.quota),
            signature("resource-key", "resource-authority", &keys.resource),
            signature("data-key", "data-authority", &keys.data),
        ],
    }
}

#[test]
fn four_independent_authorities_bind_one_exact_execution() {
    let keys = keys();
    let trust = trust(&keys);
    let signed = signed_bundle(&keys);
    let plan = verify_execution_plan(NOW, &trust, &signed).unwrap();
    assert_eq!(plan.request_id(), "request-1");
    assert_eq!(plan.manifest().model_digest, "1".repeat(64));
    assert_eq!(plan.authenticated_keys().len(), 4);

    let mut drifted = signed;
    drifted.bundle.manifest.tokenizer_digest = "9".repeat(64);
    assert_eq!(
        verify_execution_plan(NOW, &trust, &drifted),
        Err(ContractError::BindingMismatch)
    );
}

#[test]
fn key_rotation_window_and_revocation_are_enforced() {
    let keys = keys();
    let mut trust_keys = trust(&keys);
    let signed = signed_bundle(&keys);
    assert!(verify_execution_plan(NOW, &trust_keys, &signed).is_ok());
    trust_keys
        .keys
        .get_mut("quota-key")
        .unwrap()
        .revoked_at_authority_epoch = Some(3);
    assert_eq!(
        verify_execution_plan(NOW, &trust_keys, &signed),
        Err(ContractError::InvalidTrust)
    );
}

#[test]
fn signed_reconciliation_is_exact_and_rotation_bound() {
    let keys = keys();
    let trust = trust(&keys);
    let plan = verify_execution_plan(NOW, &trust, &signed_bundle(&keys)).unwrap();
    let receipt = ReconciliationReceipt {
        schema_version: 1,
        issuer_id: "provider-reconciler".into(),
        authority_epoch: 3,
        request_id: plan.request_id().into(),
        principal_id: plan.principal_id().into(),
        execution_binding_digest: plan.execution_binding_digest().into(),
        dispatch_digest: "a".repeat(64),
        thread_id: "thread-1".into(),
        turn_id: "turn-1".into(),
        provider_id: plan.manifest().provider_id.clone(),
        model_digest: plan.manifest().model_digest.clone(),
        terminal_sequence: 7,
        terminal_status: ReconciledTerminalStatus::Completed,
        output_digest: Some("b".repeat(64)),
        encrypted_output_reference: None,
        observed_output_tokens: Some(19),
        usage_microunits: Some(42),
        issued_at_unix_ms: NOW - 1,
        expires_at_unix_ms: NOW + 100,
    };
    let signed = SignedReconciliationReceipt {
        signature: ControlSignature {
            key_id: "receipt-key".into(),
            signer_id: "provider-reconciler".into(),
            signature: keys
                .receipt
                .sign(&receipt.signing_bytes().unwrap())
                .to_bytes()
                .to_vec(),
        },
        receipt,
    };
    let verified = verify_reconciliation_receipt(NOW, &trust, &plan, &signed).unwrap();
    assert_eq!(verified.receipt().terminal_sequence, 7);

    let mut drifted = signed;
    drifted.receipt.turn_id = "turn-2".into();
    assert_eq!(
        verify_reconciliation_receipt(NOW, &trust, &plan, &drifted),
        Err(ContractError::InvalidSignature)
    );
}

#[test]
fn retirement_requires_two_distinct_operators() {
    let keys = keys();
    let trust = trust(&keys);
    let plan = verify_execution_plan(NOW, &trust, &signed_bundle(&keys)).unwrap();
    let retirement = IndeterminateRetirement {
        schema_version: 1,
        authority_epoch: 3,
        request_id: plan.request_id().into(),
        principal_id: plan.principal_id().into(),
        execution_binding_digest: plan.execution_binding_digest().into(),
        dispatch_digest: "a".repeat(64),
        record_revision: 5,
        reason_code: "provider_unrecoverable".into(),
        reason: "provider has no independently recoverable terminal record".into(),
        issued_at_unix_ms: NOW - 1,
        expires_at_unix_ms: NOW + 100,
    };
    let message = retirement.signing_bytes().unwrap();
    let approval = |key_id: &str, signer_id: &str, key: &SigningKey| ControlSignature {
        key_id: key_id.into(),
        signer_id: signer_id.into(),
        signature: key.sign(&message).to_bytes().to_vec(),
    };
    let signed = SignedIndeterminateRetirement {
        retirement,
        approvals: vec![
            approval("operator-key-a", "operator-a", &keys.operator_a),
            approval("operator-key-b", "operator-b", &keys.operator_b),
        ],
    };
    let verified = verify_indeterminate_retirement(NOW, &trust, &plan, &signed).unwrap();
    assert_eq!(
        verified.operator_ids(),
        &["operator-a".to_string(), "operator-b".to_string()]
    );

    let mut one_person = signed;
    one_person.approvals[1] = one_person.approvals[0].clone();
    assert_eq!(
        verify_indeterminate_retirement(NOW, &trust, &plan, &one_person),
        Err(ContractError::SignatureQuorum)
    );
}

#[test]
fn confidential_output_requires_external_encryption_metadata() {
    let policy = OutputDataPolicy {
        schema_version: 1,
        policy_id: "policy-1".into(),
        authority_id: "data-authority".into(),
        authority_epoch: 3,
        classification: OutputClassification::Confidential,
        storage_mode: OutputStorageMode::ExternalEncrypted,
        maximum_retention_ms: 2_000,
        delete_after_unix_ms: NOW + 1_000,
        encryption_key_id: Some("key-1".into()),
        encrypted_store_namespace: Some("vault-1".into()),
    };
    assert_eq!(
        ProtectedOutput::digest_only(NOW, &policy, b"secret"),
        Err(ContractError::InvalidDataPolicy)
    );
    let protected = ProtectedOutput::external_encrypted(
        NOW,
        &policy,
        b"secret",
        "vault://vault-1/object-1".into(),
        "c".repeat(64),
    )
    .unwrap();
    assert!(!protected.journal_marker().unwrap().contains("secret"));
    assert_eq!(protected.encryption_key_id.as_deref(), Some("key-1"));
}
