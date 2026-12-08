use super::*;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use serde_json::json;

fn observation() -> Value {
    json!({"result": {
        "schema": "pon-native-exact-packet-observation-v3",
        "block": "01".repeat(32), "stored_exact": true, "block_height": 5,
        "block_chainwork_hex": format!("{}01", "00".repeat(63)),
        "active_tip": "02".repeat(32), "active_tip_height": 7,
        "active_tip_chainwork_hex": format!("{}03", "00".repeat(63)),
        "active_chain_member": true, "active_depth": 2,
        "active_work_depth_hex": format!("{}02", "00".repeat(63)),
        "active_membership_sql_lookups": 2, "active_membership_sql_budget": 1024,
        "generation": 3, "local_target_only": true, "global_absence_authority": false,
        "confirmation_authority": false, "finality_authority": false,
        "execution_authority": false, "production_activation": false
    }})
}

fn parse(value: &Value) -> Option<AutomationEffectChainObservationV3> {
    parse_pon_chain_observation(
        value,
        /*min_confirmation_depth*/ 1,
        &format!("{}01", "00".repeat(63)),
        &ProviderEffectIntent::new(
            ProviderEffectKey::for_operation("provider:pon", "run", "step").expect("key"),
            Sha256Digest::for_bytes(b"packet"),
        ),
    )
}

#[test]
fn pon_depth_must_equal_actual_height_difference_not_a_plausible_number() {
    let value = observation();
    assert!(
        parse(&value)
            .expect("valid native observation")
            .confirmation_policy_satisfied
    );
    for depth in [0, 1, 3, u64::MAX] {
        let mut changed = value.clone();
        changed["result"]["active_depth"] = json!(depth);
        assert!(parse(&changed).is_none(), "forged height depth accepted");
    }
    let mut changed = value;
    changed["result"]["active_work_depth_hex"] = json!("00".repeat(64));
    assert!(parse(&changed).is_none(), "forged work depth accepted");
}

#[test]
fn pon_tip_identity_and_height_cannot_describe_two_different_active_blocks() {
    let mut value = observation();
    value["result"]["block_height"] = json!(7);
    value["result"]["active_depth"] = json!(0);
    value["result"]["block_chainwork_hex"] = value["result"]["active_tip_chainwork_hex"].clone();
    value["result"]["active_work_depth_hex"] = json!("00".repeat(64));
    assert!(parse(&value).is_none());
    value["result"]["block"] = value["result"]["active_tip"].clone();
    assert!(
        !parse(&value)
            .expect("valid native observation")
            .confirmation_policy_satisfied
    );
    value["result"]["active_chain_member"] = json!(false);
    value["result"]["active_depth"] = Value::Null;
    value["result"]["active_work_depth_hex"] = Value::Null;
    assert!(parse(&value).is_none());
}

#[test]
fn pon_inactive_fork_and_absent_packet_keep_non_authoritative_shapes() {
    let mut value = observation();
    value["result"]["active_chain_member"] = json!(false);
    value["result"]["active_depth"] = Value::Null;
    value["result"]["active_work_depth_hex"] = Value::Null;
    value["result"]["block_height"] = json!(9);
    let inactive = parse(&value).expect("valid native observation");
    assert!(inactive.stored_exact && !inactive.active_chain_member);
    assert!(!inactive.confirmation_policy_satisfied && !inactive.execution_authority);
    value["result"]["stored_exact"] = json!(false);
    for field in [
        "block_height",
        "block_chainwork_hex",
        "active_membership_sql_lookups",
    ] {
        value["result"][field] = Value::Null;
    }
    let absent = parse(&value).expect("valid native observation");
    assert!(!absent.stored_exact && !absent.global_absence_authority);
    value["result"]["generation"] = json!(0);
    assert!(parse(&value).is_none());
}

#[test]
fn pon_distinct_active_ancestor_cannot_have_zero_required_work_distance() {
    let mut value = observation();
    value["result"]["block_chainwork_hex"] = value["result"]["active_tip_chainwork_hex"].clone();
    value["result"]["active_work_depth_hex"] = json!("00".repeat(64));
    assert!(parse(&value).is_none());
}

#[test]
fn native_observation_cannot_claim_authority_or_omit_durable_binding() {
    let original = observation();
    let parsed = parse(&original).expect("valid observation");
    assert_eq!(
        (parsed.provider_effect_key, parsed.payload_sha256),
        (
            ProviderEffectKey::for_operation("provider:pon", "run", "step").expect("key"),
            Sha256Digest::for_bytes(b"packet"),
        ),
    );
    for field in [
        "global_absence_authority",
        "confirmation_authority",
        "finality_authority",
        "execution_authority",
        "production_activation",
    ] {
        let mut changed = original.clone();
        changed["result"][field] = json!(true);
        assert!(
            parse(&changed).is_none(),
            "{field} must not grant authority"
        );
    }
    for (field, value) in [
        ("local_target_only", json!(false)),
        ("active_membership_sql_budget", json!(1025)),
        ("active_membership_sql_lookups", json!(1025)),
        ("generation", json!(0)),
    ] {
        let mut changed = original.clone();
        changed["result"][field] = value;
        assert!(
            parse(&changed).is_none(),
            "{field} escaped the native contract"
        );
    }
}

#[test]
fn native_observation_work_difference_checks_borrow_and_underflow() {
    let prefix = "00".repeat(62);
    assert_eq!(
        work_difference_hex(&format!("{prefix}0100"), &format!("{prefix}00ff")),
        Some(format!("{prefix}0001")),
    );
    assert_eq!(
        work_difference_hex(&format!("{prefix}00ff"), &format!("{prefix}0100")),
        None,
    );
}
