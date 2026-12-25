//! Parser and custody composition only: these inputs are not deployed workers.

use super::super::super::AutomationEffectHostFile;
use super::super::super::MAX_AUTOMATION_EFFECT_HOST_FILE_BYTES;
use super::super::super::MAX_HCSN_EFFECT_HOST_FILE_BYTES;
use super::super::super::read_host_file;
use super::*;

#[tokio::test]
async fn schema_three_hcsn_keeps_typed_duplicates_and_mixed_profiles_closed() -> anyhow::Result<()>
{
    let fixture = PqFixture::new().await?;
    assert!(matches!(
        read_host_file(&fixture.config_path)?,
        AutomationEffectHostFile::HcsnPq(_)
    ));
    let encoded = serde_json::to_string(&fixture.config)?;
    for key in ["schema_version", "provider", "authority_profile"] {
        let duplicate = format!("{{\"{key}\":{},{}", fixture.config[key], &encoded[1..]);
        support::write_private(&fixture.config_path, duplicate.as_bytes())?;
        assert!(
            read_host_file(&fixture.config_path).is_err(),
            "duplicate {key}"
        );
    }
    let mut mixed = fixture.config.clone();
    mixed["provider_kind"] = serde_json::json!("trillionnium-pon-local-v1");
    support::write_private(&fixture.config_path, &serde_json::to_vec(&mixed)?)?;
    assert!(read_host_file(&fixture.config_path).is_err());
    assert_eq!(fixture.trust_requests(), 0);
    assert!(!fixture.marker.exists());
    assert!(
        !fixture
            .agent
            .identity
            .layout
            .automation_root()
            .join("final-use-authority")
            .exists()
    );
    fixture.agent.store.close().await;
    Ok(())
}

#[tokio::test]
async fn hcsn_schema_routing_keeps_original_parent_and_hardlink_custody_checks()
-> anyhow::Result<()> {
    let fixture = PqFixture::new().await?;
    let link = fixture.config_path.with_extension("linked.json");
    fs::hard_link(&fixture.config_path, &link)?;
    assert!(read_host_file(&fixture.config_path).is_err());
    fs::remove_file(link)?;
    assert!(read_host_file(&fixture.config_path).is_ok());
    let parent = fixture
        .config_path
        .parent()
        .ok_or_else(|| anyhow::anyhow!("fixture parent"))?;
    fs::set_permissions(parent, fs::Permissions::from_mode(0o777))?;
    assert!(read_host_file(&fixture.config_path).is_err());
    fs::set_permissions(parent, fs::Permissions::from_mode(0o700))?;
    assert!(read_host_file(&fixture.config_path).is_ok());
    assert_eq!(fixture.trust_requests(), 0);
    assert!(!fixture.marker.exists());
    fixture.agent.store.close().await;
    Ok(())
}

#[tokio::test]
async fn hcsn_inventory_budget_does_not_expand_the_standard_host_profile() -> anyhow::Result<()> {
    let fixture = PqFixture::new().await?;
    let mut inventory = fixture.config.clone();
    for index in 0..300 {
        let path = format!("qualification/hcsn/{index:03}-{}.py", "a".repeat(220));
        inventory["deployment"]["source_manifest"][path] =
            serde_json::json!(Sha256Digest::for_bytes(b"parser-only source identity"));
    }
    let bytes = serde_json::to_vec(&inventory)?;
    assert!(bytes.len() as u64 > MAX_AUTOMATION_EFFECT_HOST_FILE_BYTES);
    assert!(bytes.len() as u64 <= MAX_HCSN_EFFECT_HOST_FILE_BYTES);
    support::write_private(&fixture.config_path, &bytes)?;
    assert!(matches!(
        read_host_file(&fixture.config_path)?,
        AutomationEffectHostFile::HcsnPq(_)
    ));

    // This complete ordinary parser fixture is never opened as an authority.
    let mut standard = serde_json::json!({
        "schema_version": 1,
        "provider_scope": "fixture",
        "destination_id": "fixture",
        "final_use_scope_sha256": "00".repeat(32),
        "dispatch_url": "http://127.0.0.1/fixture",
        "lookup_url_template": "http://127.0.0.1/fixture/{key}",
        "headers": {},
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
    support::write_private(&fixture.config_path, &serde_json::to_vec(&standard)?)?;
    assert!(matches!(
        read_host_file(&fixture.config_path)?,
        AutomationEffectHostFile::Http(_)
    ));
    standard["headers"]["x-large-fixture"] = serde_json::json!("a".repeat(65 * 1024));
    support::write_private(&fixture.config_path, &serde_json::to_vec(&standard)?)?;
    assert!(read_host_file(&fixture.config_path).is_err());

    let mut over_budget = bytes;
    over_budget.resize(usize::try_from(MAX_HCSN_EFFECT_HOST_FILE_BYTES)? + 1, b' ');
    support::write_private(&fixture.config_path, &over_budget)?;
    assert!(read_host_file(&fixture.config_path).is_err());
    assert_eq!(fixture.trust_requests(), 0);
    assert!(!fixture.marker.exists());
    fixture.agent.store.close().await;
    Ok(())
}
