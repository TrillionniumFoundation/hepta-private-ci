//! Real endpoint mismatch: the ordinary native client must refuse before any
//! FinalUse claim. The grant remains available, and no packet reaches storage.

use super::*;
use native::configure_live_with;

enum PinMismatch {
    Server,
    Resource,
}

async fn reject_mismatched_endpoint(mismatch: PinMismatch) -> anyhow::Result<()> {
    let inputs = qualification::qualification()?;
    let fixture = Fixture::new().await?;
    let mut setup = configure_live_with(&fixture, &inputs, |configuration| match mismatch {
        PinMismatch::Server => {
            configuration["pon"]["server_public"] =
                serde_json::json!(hex(&SigningKey::from_bytes(&[123; 32])
                    .verifying_key()
                    .to_bytes()));
        }
        PinMismatch::Resource => {
            configuration["pon"]["resource_profile_sha256"] = serde_json::json!(
                Sha256Digest::for_bytes(b"different-native-resource-profile")
            );
        }
    })?;
    initialize_namespace(&setup, "legacy-v2")?;
    let first = qualification::artifact(
        &inputs.first_packet,
        MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u64,
    )?;
    let mut intent = effect_intent(&setup.host.final_use_scope_digest);
    intent.destination_id = setup.host.destination_id.clone();
    intent.payload_digest = Sha256Digest::for_bytes(&first);
    let now = now_ms()?;
    prepare_effect(&fixture, now, &intent).await?;
    let grant = signed_final_use(&intent, now, &setup.signer)?;
    let before = journal_snapshot(&fixture.store).await?;
    let mut owner = LiveOwner::start(&mut setup, "legacy-v2")?;
    let rejected = setup
        .host
        .execute(
            &fixture.store,
            &intent,
            &first,
            &grant,
            "mismatched-live-endpoint",
            now_ms()?,
        )
        .await;
    let error = rejected
        .err()
        .context("the fixed native client must refuse the mismatched endpoint pin")?;
    assert!(
        error
            .to_string()
            .contains("context could not be verified before FinalUse")
    );
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 0);
    assert!(
        fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt,)
            .await?
            .is_none()
    );
    assert_eq!(journal_snapshot(&fixture.store).await?, before);
    owner.assert_running()?;
    owner.finish_naturally().await?;
    // After the real service exits, inspect its ordinary persisted status.
    // This is a test assertion, not a fallback within the live Host adapter.
    let persisted = initialize_namespace(&setup, "legacy-v2")?;
    assert_eq!(persisted["height"], 0);
    assert_eq!(persisted["stored_blocks"], 1);
    assert_eq!(persisted["generation"], 0);
    // This explicit claim is a fixture assertion that the original token was
    // untouched by the refusal. It does not invoke an adapter or submit bytes.
    setup
        .host
        .authority
        .claim(&grant, &intent.final_use_binding()?)?;
    assert_eq!(setup.host.authority.capacity()?.used_nonces, 1);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_live_wrong_server_pin_refuses_before_final_use() -> anyhow::Result<()> {
    reject_mismatched_endpoint(PinMismatch::Server).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_live_wrong_resource_pin_refuses_before_final_use() -> anyhow::Result<()> {
    reject_mismatched_endpoint(PinMismatch::Resource).await
}
