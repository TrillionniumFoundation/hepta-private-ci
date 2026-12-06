use super::*;
use codex_model_provider::HttpProviderEffectContractAttestation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;

fn config_value() -> serde_json::Value {
    json!({
        "schema_version": 3, "provider_kind": "trillionnium-pon-local-v1",
        "provider_scope": "pon:local", "destination_id": "pon:local",
        "final_use_scope_sha256": "01".repeat(32),
        "chain_binary": "/node", "chain_binary_sha256": "02".repeat(32),
        "chain_store": "/store", "chain_state_backend": "authenticated-v1",
        "chain_genesis_time": 1, "chain_evaluation_policy": "pinned",
        "chain_task_profile": "small", "chain_model_profile": "small",
        "chain_workers": 1, "chain_min_confirmation_depth": 1,
        "chain_min_confirmation_work_depth_hex": format!("{}01", "00".repeat(63)),
        "timeout_ms": 2000, "contract_id": "pon:contract",
        "contract_sha256": "03".repeat(32), "contract_authority_epoch": 1,
        "contract_signature_hex": "00".repeat(64),
        "contract_verifying_key_hex": "04".repeat(32),
        "final_use_signer_id": "signer", "final_use_verifying_key_hex": "05".repeat(32),
        "final_use_revocations_file": "/revocations.json",
    })
}

#[test]
fn strict_version_dispatch_preserves_duplicate_and_unknown_field_rejection() {
    let valid = config_value().to_string();
    assert!(matches!(
        decode(valid.as_bytes()),
        Ok(AutomationEffectHostFile::Pon(_))
    ));
    let duplicate = valid.replacen("{", "{\"provider_scope\":\"override\",", 1);
    assert!(decode(duplicate.as_bytes()).is_err());
    let duplicate_version = valid.replacen("{", "{\"schema_version\":3,", 1);
    assert!(decode(duplicate_version.as_bytes()).is_err());
    let mut unknown = config_value();
    unknown["caller_chosen_binary"] = json!("/other-node");
    assert!(decode(unknown.to_string().as_bytes()).is_err());

    let http = json!({
        "schema_version": 1, "provider_scope": "http:local", "destination_id": "http:local",
        "final_use_scope_sha256": "01".repeat(32), "dispatch_url": "http://localhost/send",
        "lookup_url_template": "http://localhost/{key}", "headers": {}, "timeout_ms": 2000,
        "contract_id": "http:contract", "contract_sha256": "03".repeat(32),
        "contract_authority_epoch": 1, "contract_signature_hex": "00".repeat(64),
        "contract_verifying_key_hex": "04".repeat(32), "final_use_signer_id": "signer",
        "final_use_verifying_key_hex": "05".repeat(32), "final_use_revocations_file": "/revocations.json",
    }).to_string();
    assert!(matches!(
        decode(http.as_bytes()),
        Ok(AutomationEffectHostFile::Http(_))
    ));
    let duplicate = http.replacen("{", "{\"provider_scope\":\"override\",", 1);
    assert!(decode(duplicate.as_bytes()).is_err());
}

#[test]
fn signed_local_contract_binds_each_native_execution_selection() {
    let baseline = config_value();
    let config: AutomationEffectHostFileV3 =
        serde_json::from_value(baseline.clone()).expect("config");
    let digest = pon_contract_digest(&config).expect("contract digest");
    let key = SigningKey::from_bytes(&[37; 32]);
    let signature = key.sign(&HttpProviderEffectContractAttestation::statement_for(
        &config.contract_id,
        &digest,
        config.contract_authority_epoch,
    ));
    let attestation = HttpProviderEffectContractAttestation::verify_signed(
        &config.contract_id,
        digest.clone(),
        config.contract_authority_epoch,
        &signature.to_bytes(),
        &key.verifying_key().to_bytes(),
    )
    .expect("valid contract");
    assert_eq!(attestation.contract_sha256(), &digest);
    for (field, changed) in [
        ("chain_binary", json!("/different-node")),
        ("chain_binary_sha256", json!("09".repeat(32))),
        ("chain_store", json!("/different-store")),
        ("chain_state_backend", json!("legacy-v2")),
        ("chain_genesis_time", json!(2)),
        ("chain_evaluation_policy", json!("other-policy")),
        ("chain_task_profile", json!("other-task")),
        ("chain_model_profile", json!("other-model")),
        ("chain_workers", json!(2)),
        ("chain_min_confirmation_depth", json!(2)),
        (
            "chain_min_confirmation_work_depth_hex",
            json!(format!("{}02", "00".repeat(63))),
        ),
        ("timeout_ms", json!(3000)),
        ("provider_scope", json!("pon:other")),
        ("destination_id", json!("pon:other")),
        ("pon_packet_root", json!("/signed-packets")),
    ] {
        let mut altered = baseline.clone();
        altered[field] = changed;
        let changed: AutomationEffectHostFileV3 =
            serde_json::from_value(altered).expect("changed config");
        let changed_digest = pon_contract_digest(&changed).expect("changed digest");
        assert_ne!(changed_digest, digest, "{field} escaped the contract");
        assert!(
            HttpProviderEffectContractAttestation::verify_signed(
                &config.contract_id,
                changed_digest,
                config.contract_authority_epoch,
                &signature.to_bytes(),
                &key.verifying_key().to_bytes(),
            )
            .is_err(),
            "{field} retained an unrelated signature"
        );
    }
}

#[test]
fn absent_packet_root_preserves_original_v2_contract_bytes() -> anyhow::Result<()> {
    let baseline = config_value();
    let config: AutomationEffectHostFileV3 = serde_json::from_value(baseline.clone())?;
    let mut expected = serde_json::Map::new();
    expected.insert(
        "schema".to_string(),
        json!("hepta-agentd-pon-provider-contract-v2"),
    );
    for field in [
        "provider_kind",
        "provider_scope",
        "destination_id",
        "chain_binary",
        "chain_binary_sha256",
        "chain_store",
        "chain_state_backend",
        "chain_genesis_time",
        "chain_evaluation_policy",
        "chain_task_profile",
        "chain_model_profile",
        "chain_workers",
        "chain_min_confirmation_depth",
        "chain_min_confirmation_work_depth_hex",
        "timeout_ms",
    ] {
        expected.insert(field.to_string(), baseline[field].clone());
    }
    let mut bytes = b"hepta.agentd.pon-provider-contract.v2\0".to_vec();
    bytes.extend(serde_json::to_vec(&expected)?);
    assert_eq!(
        pon_contract_digest(&config)?,
        Sha256Digest::for_bytes(&bytes)
    );
    let mut explicit_null = baseline.clone();
    explicit_null["pon_packet_root"] = serde_json::Value::Null;
    let null: AutomationEffectHostFileV3 = serde_json::from_value(explicit_null)?;
    assert_eq!(pon_contract_digest(&null)?, pon_contract_digest(&config)?);
    let mut rooted = baseline;
    rooted["pon_packet_root"] = json!("/signed-packets");
    let first: AutomationEffectHostFileV3 = serde_json::from_value(rooted.clone())?;
    rooted["pon_packet_root"] = json!("/different-packets");
    let second: AutomationEffectHostFileV3 = serde_json::from_value(rooted)?;
    assert_ne!(pon_contract_digest(&first)?, pon_contract_digest(&config)?);
    assert_ne!(pon_contract_digest(&first)?, pon_contract_digest(&second)?);
    Ok(())
}
