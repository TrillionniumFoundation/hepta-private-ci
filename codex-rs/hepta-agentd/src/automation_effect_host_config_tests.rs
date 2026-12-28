//! Normal parser compatibility; fixture configuration is never executed.
use super::AutomationEffectHostFile;
use super::read_host_file;
use serde_json::json;
use std::fs;
use std::os::unix::fs::PermissionsExt;

#[test]
fn host_schema_routing_preserves_typed_duplicate_field_rejection() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("host.json");
    for schema in [1_u32, 3_u32] {
        let mut value = json!({
            "schema_version": schema,
            "provider_scope": "fixture",
            "destination_id": "fixture",
            "final_use_scope_sha256": "00".repeat(32),
            "timeout_ms": 1000,
            "contract_id": "fixture",
            "contract_sha256": "00".repeat(32),
            "contract_authority_epoch": 1,
            "contract_signature_hex": "00".repeat(64),
            "contract_verifying_key_hex": "00".repeat(32),
            "final_use_signer_id": "fixture",
            "final_use_verifying_key_hex": "00".repeat(32),
            "final_use_revocations_file": "/fixture/revocations.json"
        });
        if schema == 1 {
            value["dispatch_url"] = json!("http://127.0.0.1/fixture");
            value["lookup_url_template"] = json!("http://127.0.0.1/fixture/{key}");
            value["headers"] = json!({});
        } else {
            value["provider_kind"] = json!("trillionnium-pon-local-v1");
            value["chain_binary"] = json!("/fixture/node");
            value["chain_binary_sha256"] = json!("00".repeat(32));
            value["chain_store"] = json!("/fixture/store");
            value["chain_state_backend"] = json!("authenticated-v1");
            value["chain_genesis_time"] = json!(1);
            value["chain_evaluation_policy"] = json!("fixture");
            value["chain_task_profile"] = json!("fixture");
            value["chain_model_profile"] = json!("fixture");
            value["chain_workers"] = json!(1);
            value["chain_min_confirmation_depth"] = json!(1);
            value["chain_min_confirmation_work_depth_hex"] = json!("00".repeat(64));
        }
        let encoded = serde_json::to_string(&value)?;
        fs::write(&path, &encoded)?;
        fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))?;
        let parsed = read_host_file(&path)?;
        assert!(matches!(
            (schema, parsed),
            (1, AutomationEffectHostFile::Http(_)) | (3, AutomationEffectHostFile::Pon(_))
        ));
        // HCSN also uses schema 3. An ordinary provider must not acquire
        // its larger inventory bound or select two provider identities.
        fs::write(&path, format!("{encoded}{}", " ".repeat(64 * 1024)))?;
        assert!(read_host_file(&path).is_err());
        let mut ambiguous = value.clone();
        ambiguous["provider"] = json!("hcsn_process_v1");
        fs::write(&path, serde_json::to_vec(&ambiguous)?)?;
        assert!(read_host_file(&path).is_err());
        let body = encoded
            .strip_prefix('{')
            .ok_or_else(|| anyhow::anyhow!("fixture object"))?;
        let duplicate = format!("{{\"schema_version\":{schema},{body}");
        fs::write(&path, duplicate)?;
        assert!(read_host_file(&path).is_err());
    }
    Ok(())
}

#[tokio::test]
async fn ordinary_entry_refuses_classical_schema_before_legacy_field_decoding() -> anyhow::Result<()>
{
    let fixture = super::tests::Fixture::new().await?;
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("host.json");
    let authority_root = fixture
        .identity
        .layout
        .automation_root()
        .join("final-use-authority");
    assert!(!authority_root.exists());
    for schema in [1_u32, 3_u32] {
        fs::write(
            &path,
            serde_json::to_vec(&json!({"schema_version": schema}))?,
        )?;
        fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))?;
        assert!(matches!(
            super::AgentdAutomationEffectHost::open(&fixture.identity, &path),
            Err(super::AgentdError::Invalid(message))
                if message.contains("explicit PQ host schema 4")
        ));
        assert!(!authority_root.exists());
    }
    Ok(())
}
