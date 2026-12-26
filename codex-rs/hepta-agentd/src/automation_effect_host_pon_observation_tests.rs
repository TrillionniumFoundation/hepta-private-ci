use super::pon_observation::chain_observation_matches_intent;
use super::pon_observation::parse_pon_chain_observation;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use serde_json::Value;

#[test]
fn pon_chain_observation_keeps_reorg_state_separate_from_terminal_effect() {
    let block = "11".repeat(32);
    let tip = "22".repeat(32);
    let block_work = format!("{}01", "00".repeat(63));
    let tip_work = format!("{}05", "00".repeat(63));
    let value = serde_json::json!({
        "result": {
            "schema": "pon-native-exact-packet-observation-v3",
            "block": block,
            "stored_exact": true,
            "block_height": 7,
            "block_chainwork_hex": block_work,
            "active_tip": tip,
            "active_tip_height": 11,
            "active_tip_chainwork_hex": tip_work,
            "active_chain_member": false,
            "active_depth": null,
            "active_work_depth_hex": null,
            "active_membership_sql_lookups": 2,
            "active_membership_sql_budget": 1024,
            "generation": 9,
            "local_target_only": true,
            "global_absence_authority": false,
            "confirmation_authority": false,
            "finality_authority": false,
            "execution_authority": false,
            "production_activation": false
        }
    });
    let observation = parse_pon_chain_observation(
        &value,
        /*min_confirmation_depth*/ 3,
        &format!("{}03", "00".repeat(63)),
    )
    .expect("valid reorg observation");
    assert!(observation.stored_exact);
    assert!(!observation.active_chain_member);
    assert_eq!(observation.active_depth, None);
    assert_eq!(observation.active_work_depth_hex, None);
    assert_eq!(observation.active_membership_sql_lookups, Some(2));
    assert_eq!(observation.active_membership_sql_budget, 1024);
    assert!(!observation.confirmation_policy_satisfied);
    assert!(!observation.confirmation_authority);
    assert!(!observation.finality_authority);

    let mut active = value.clone();
    let expected_work_depth = format!("{}04", "00".repeat(63));
    active["result"]["active_chain_member"] = Value::Bool(true);
    active["result"]["active_depth"] = Value::from(4_u64);
    active["result"]["active_work_depth_hex"] = Value::String(expected_work_depth.clone());
    let observed = parse_pon_chain_observation(
        &active,
        /*min_confirmation_depth*/ 3,
        &format!("{}03", "00".repeat(63)),
    )
    .expect("valid work depth");
    assert_eq!(
        observed.schema_version,
        codex_hepta_agent_protocol::AUTOMATION_EFFECT_CHAIN_OBSERVATION_VERSION
    );
    assert_eq!(observed.provider_effect_key, None);
    assert_eq!(observed.payload_sha256, None);
    assert_eq!(
        observed.active_work_depth_hex.as_deref(),
        Some(expected_work_depth.as_str())
    );
    assert_eq!(observed.confirmation_policy_min_depth, 3);
    assert!(observed.confirmation_policy_satisfied);

    let under_depth = parse_pon_chain_observation(
        &active,
        /*min_confirmation_depth*/ 5,
        &format!("{}03", "00".repeat(63)),
    )
    .expect("valid observation below configured depth");
    assert!(!under_depth.confirmation_policy_satisfied);
    let under_work = parse_pon_chain_observation(
        &active,
        /*min_confirmation_depth*/ 3,
        &format!("{}05", "00".repeat(63)),
    )
    .expect("valid observation below configured work");
    assert!(!under_work.confirmation_policy_satisfied);

    let mut forged_work = active;
    forged_work["result"]["active_work_depth_hex"] =
        Value::String(format!("{}03", "00".repeat(63)));
    assert!(
        parse_pon_chain_observation(
            &forged_work,
            /*min_confirmation_depth*/ 3,
            &format!("{}03", "00".repeat(63))
        )
        .is_none()
    );

    let mut invalid_lookup = value.clone();
    invalid_lookup["result"]["active_membership_sql_lookups"] = Value::from(1025_u64);
    assert!(
        parse_pon_chain_observation(
            &invalid_lookup,
            /*min_confirmation_depth*/ 3,
            &format!("{}03", "00".repeat(63))
        )
        .is_none()
    );

    let mut invalid_budget = value.clone();
    invalid_budget["result"]["active_membership_sql_budget"] = Value::from(2048_u64);
    assert!(
        parse_pon_chain_observation(
            &invalid_budget,
            /*min_confirmation_depth*/ 3,
            &format!("{}03", "00".repeat(63))
        )
        .is_none()
    );

    let mut invalid_work = value.clone();
    invalid_work["result"]["block_chainwork_hex"] = Value::String("00".into());
    assert!(
        parse_pon_chain_observation(
            &invalid_work,
            /*min_confirmation_depth*/ 3,
            &format!("{}03", "00".repeat(63))
        )
        .is_none()
    );

    let mut invalid_depth = value.clone();
    invalid_depth["result"]["active_work_depth_hex"] = Value::String("gg".repeat(64));
    assert!(
        parse_pon_chain_observation(
            &invalid_depth,
            /*min_confirmation_depth*/ 3,
            &format!("{}03", "00".repeat(63))
        )
        .is_none()
    );

    let mut invalid = value.clone();
    invalid["result"]["confirmation_authority"] = Value::Bool(true);
    assert!(
        parse_pon_chain_observation(
            &invalid,
            /*min_confirmation_depth*/ 3,
            &format!("{}03", "00".repeat(63))
        )
        .is_none()
    );

    let mut inconsistent = value;
    inconsistent["result"]["active_chain_member"] = Value::Bool(true);
    assert!(
        parse_pon_chain_observation(
            &inconsistent,
            /*min_confirmation_depth*/ 3,
            &format!("{}03", "00".repeat(63))
        )
        .is_none()
    );
}

#[test]
fn pon_chain_observation_binding_requires_exact_durable_effect_and_payload() {
    let value = serde_json::json!({
        "result": {
            "schema": "pon-native-exact-packet-observation-v3",
            "block": "11".repeat(32),
            "stored_exact": true,
            "block_height": 7,
            "block_chainwork_hex": format!("{}01", "00".repeat(63)),
            "active_tip": "22".repeat(32),
            "active_tip_height": 11,
            "active_tip_chainwork_hex": format!("{}05", "00".repeat(63)),
            "active_chain_member": true,
            "active_depth": 4,
            "active_work_depth_hex": format!("{}04", "00".repeat(63)),
            "active_membership_sql_lookups": 2,
            "active_membership_sql_budget": 1024,
            "generation": 9,
            "local_target_only": true,
            "global_absence_authority": false,
            "confirmation_authority": false,
            "finality_authority": false,
            "execution_authority": false,
            "production_activation": false
        }
    });
    let mut observation = parse_pon_chain_observation(
        &value,
        /*min_confirmation_depth*/ 3,
        &format!("{}03", "00".repeat(63)),
    )
    .expect("valid observation");
    let key = ProviderEffectKey::for_operation("provider/fixture-v1", "run-1", "step-1")
        .expect("provider key");
    let intent = ProviderEffectIntent::new(key, Sha256Digest::for_bytes(b"exact-durable-wire"));
    assert!(!chain_observation_matches_intent(&observation, &intent));
    observation.provider_effect_key = Some(intent.key.as_str().to_owned());
    observation.payload_sha256 = Some(intent.payload_sha256.as_str().to_owned());
    assert!(chain_observation_matches_intent(&observation, &intent));

    let mut wrong_key = observation.clone();
    wrong_key.provider_effect_key = Some("provider/fixture-v1:other".to_string());
    assert!(!chain_observation_matches_intent(&wrong_key, &intent));
    let mut wrong_payload = observation;
    wrong_payload.payload_sha256 = Some(Sha256Digest::for_bytes(b"other-wire").as_str().to_owned());
    assert!(!chain_observation_matches_intent(&wrong_payload, &intent));
}
