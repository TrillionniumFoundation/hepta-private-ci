//! Synthetic JSON contract tests only. No fixture here verifies a transport
//! signature, admits a packet, contacts a real owner or qualifies the live Host.

use super::*;
use crate::automation_effect_pon::DEVELOPMENT_GENESIS;
use crate::automation_effect_pon::DEVELOPMENT_NETWORK;
use crate::automation_effect_pon::DEVELOPMENT_PARAMETERS;

fn fixture() -> anyhow::Result<(PonLiveProfileV1, PacketIdentity, serde_json::Value)> {
    let profile: PonLiveProfileV1 = serde_json::from_value(serde_json::json!({
        "profile":"native-live-owner", "executable":"/fixture/not-executed",
        "executable_sha256":"11".repeat(32), "peer":"127.0.0.1:12345",
        "server_public":"22".repeat(32), "resource_profile_sha256":"33".repeat(32),
        "client_secret_file":"/fixture/key-not-read", "client_public":"44".repeat(32),
        "network":DEVELOPMENT_NETWORK, "parameters":DEVELOPMENT_PARAMETERS, "genesis":DEVELOPMENT_GENESIS,
        "genesis_time_ms":1, "admission_bits":8, "admission_ttl_ms":2000,
        "packet_max_bytes":65536, "control_frame_max_bytes":180168, "timeout_ms":2000
    }))?;
    let expected = PacketIdentity {
        packet_sha256: Sha256Digest::for_bytes(b"synthetic-parser-only-packet"),
        block: Sha256Digest::for_bytes(b"synthetic-parser-only-block"),
        height: 1,
    };
    let value = serde_json::json!({
        "schema":"pon-native-live-client-result-v1", "transport_profile":NATIVE_LIVE_TRANSPORT_PROFILE,
        "resource_profile":profile.resource_profile_sha256, "server_public":profile.server_public,
        "network":profile.network, "parameters":profile.parameters, "genesis":profile.genesis,
        "operation":"native_packet_status_v1", "verified_signed_response":true, "production_activation":false,
        "response": { "ok":true, "solve_trials":1, "solve_elapsed_ns":1, "body_bytes_sent":99060,
            "public_network_ready":false, "identity_authority":false,
            "value": {
                "schema":"pon-native-exact-packet-observation-v3", "block":expected.block,
                "stored_exact":false, "block_height":null, "block_chainwork_hex":null,
                "active_tip":DEVELOPMENT_GENESIS, "active_tip_height":0, "active_tip_chainwork_hex":"00".repeat(64),
                "active_chain_member":false, "active_depth":null, "active_work_depth_hex":null,
                "active_membership_sql_lookups":null, "active_membership_sql_budget":1024,
                "generation":0, "accepted_task":null, "local_target_only":true,
                "global_absence_authority":false, "confirmation_authority":false, "finality_authority":false,
                "execution_authority":false, "production_activation":false
            }
        }
    });
    Ok((profile, expected, value))
}

#[test]
fn typed_live_observation_refuses_context_operation_and_authority_drift() -> anyhow::Result<()> {
    let (profile, expected, value) = fixture()?;
    assert!(observation(&serde_json::to_vec(&value)?, &expected, &profile).is_some());
    for (field, invalid) in [
        (
            "schema",
            serde_json::json!("pon-native-live-client-result-v2"),
        ),
        ("transport_profile", serde_json::json!("legacy")),
        ("resource_profile", serde_json::json!("99".repeat(32))),
        ("server_public", serde_json::json!("99".repeat(32))),
        ("network", serde_json::json!("99".repeat(32))),
        ("parameters", serde_json::json!("99".repeat(32))),
        ("genesis", serde_json::json!("99".repeat(32))),
        ("operation", serde_json::json!("submit")),
        ("verified_signed_response", serde_json::json!(false)),
        ("production_activation", serde_json::json!(true)),
    ] {
        let mut changed = value.clone();
        changed[field] = invalid;
        assert!(
            observation(&serde_json::to_vec(&changed)?, &expected, &profile).is_none(),
            "{field}"
        );
    }
    for field in ["public_network_ready", "identity_authority"] {
        let mut changed = value.clone();
        changed["response"][field] = serde_json::json!(true);
        assert!(
            observation(&serde_json::to_vec(&changed)?, &expected, &profile).is_none(),
            "{field}"
        );
    }
    for field in [
        "global_absence_authority",
        "confirmation_authority",
        "finality_authority",
        "execution_authority",
        "production_activation",
    ] {
        let mut changed = value.clone();
        changed["response"]["value"][field] = serde_json::json!(true);
        assert!(
            observation(&serde_json::to_vec(&changed)?, &expected, &profile).is_none(),
            "{field}"
        );
    }
    for field in ["block_height", "accepted_task", "active_depth"] {
        let mut changed = value.clone();
        changed["response"]["value"]
            .as_object_mut()
            .ok_or_else(|| anyhow::anyhow!("fixture object"))?
            .remove(field);
        assert!(
            observation(&serde_json::to_vec(&changed)?, &expected, &profile).is_none(),
            "{field}"
        );
    }
    Ok(())
}

#[test]
fn typed_live_delivery_is_exact_and_never_physical_execution() -> anyhow::Result<()> {
    let (profile, expected, mut value) = fixture()?;
    value["operation"] = serde_json::json!("submit");
    value["response"]["value"] = serde_json::json!({
        "block":expected.block, "active":expected.block, "generation":1, "physical_execution":false
    });
    assert!(accepted(&serde_json::to_vec(&value)?, &expected, &profile));
    for (field, invalid) in [
        ("block", serde_json::json!("99".repeat(32))),
        ("active", serde_json::json!("malformed")),
        ("physical_execution", serde_json::json!(true)),
        ("unexpected", serde_json::json!(true)),
    ] {
        let mut changed = value.clone();
        changed["response"]["value"][field] = invalid;
        assert!(
            !accepted(&serde_json::to_vec(&changed)?, &expected, &profile),
            "{field}"
        );
    }
    value["response"]["ok"] = serde_json::json!(false);
    assert!(!accepted(&serde_json::to_vec(&value)?, &expected, &profile));
    Ok(())
}
