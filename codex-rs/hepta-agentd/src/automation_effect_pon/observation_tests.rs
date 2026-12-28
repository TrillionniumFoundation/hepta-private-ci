use super::*;
use serde_json::Value;
use serde_json::json;
use std::assert_eq;

fn digest(byte: &str) -> Sha256Digest {
    Sha256Digest::parse(byte.repeat(32)).expect("digest fixture")
}

fn packet() -> Vec<u8> {
    // Synthetic identity-only bytes, deliberately not an admissible work proof.
    let mut bytes = vec![0; MIN_PACKET_BYTES];
    bytes[..6].copy_from_slice(b"PNH1\x01\x00");
    bytes[6..38].fill(0x11);
    bytes[38..70].fill(0x22);
    bytes[70..102].fill(0x33);
    bytes[102..110].copy_from_slice(&7_u64.to_le_bytes());
    bytes[MIN_PACKET_BYTES - 32..].fill(0x44);
    bytes
}

fn identity(bytes: &[u8]) -> Option<PacketIdentity> {
    packet_identity(
        bytes,
        &digest("11"),
        &digest("22"),
        /*maximum_bytes*/ 65_536,
    )
}

fn work(value: u64) -> String {
    format!("{value:0128x}")
}

fn response() -> (PacketIdentity, Value) {
    let identity = identity(&packet()).expect("identity");
    let value = json!({
        "result": {
            "schema": "pon-native-exact-packet-observation-v3",
            "block": identity.block,
            "stored_exact": true,
            "block_height": 7,
            "block_chainwork_hex": work(16),
            "active_tip": digest("55"),
            "active_tip_height": 10,
            "active_tip_chainwork_hex": work(32),
            "active_chain_member": true,
            "active_depth": 3,
            "active_work_depth_hex": work(16),
            "active_membership_sql_lookups": 4,
            "active_membership_sql_budget": 1024,
            "generation": 9,
            "accepted_task": null,
            "local_target_only": true,
            "global_absence_authority": false,
            "confirmation_authority": false,
            "finality_authority": false,
            "execution_authority": false,
            "production_activation": false
        },
        "clock_scope": "local-wall",
        "production_activation": false,
        "observation_temp_root_bound": true
    });
    (identity, value)
}

fn parse(value: &Value, identity: &PacketIdentity) -> Option<NativeObservationV3> {
    parse_observation(&serde_json::to_vec(value).expect("fixture JSON"), identity)
}

#[test]
fn identity_matches_independent_pnh1_golden_without_claiming_admission() {
    let bytes = packet();
    let value = identity(&bytes).expect("identity");
    assert_eq!(
        value.block.as_str(),
        "b08ecec9afe616a23f67f21065e5ec8e35df00b3c2944a423b42af4c2217faab"
    );
    assert_eq!(
        value.packet_sha256.as_str(),
        "3724c4c8899a0ecbd036749f5c70955e56d31748267841196217947f372fb3e9"
    );
    let mut different_body = bytes.clone();
    different_body[HEADER_BYTES + 2] ^= 1;
    let body_identity = identity(&different_body).expect("identity only");
    assert_eq!(body_identity.block, value.block);
    assert_ne!(body_identity.packet_sha256, value.packet_sha256);
    for index in [0, 4, 6, 38] {
        let mut wrong = bytes.clone();
        wrong[index] ^= 1;
        assert!(identity(&wrong).is_none());
    }
    assert!(identity(&bytes[..MIN_PACKET_BYTES - 1]).is_none());
    assert!(identity(&vec![0; 65_537]).is_none());
}

#[test]
fn v3_requires_exact_identity_depth_work_and_all_denied_authorities() {
    let (identity, value) = response();
    assert!(parse(&value, &identity).is_some());
    for (pointer, replacement) in [
        ("/observation_temp_root_bound", json!(false)),
        (
            "/result/schema",
            json!("pon-native-exact-packet-observation-v2"),
        ),
        ("/result/block", json!(digest("66"))),
        ("/result/block_height", json!(8)),
        ("/result/active_depth", json!(2)),
        ("/result/active_work_depth_hex", json!(work(15))),
        ("/result/active_tip_chainwork_hex", json!(work(1))),
        ("/result/active_membership_sql_budget", json!(1025)),
        ("/result/active_membership_sql_lookups", json!(1025)),
        ("/result/local_target_only", json!(false)),
        ("/result/global_absence_authority", json!(true)),
        ("/result/confirmation_authority", json!(true)),
        ("/result/finality_authority", json!(true)),
        ("/result/execution_authority", json!(true)),
        ("/result/production_activation", json!(true)),
        ("/production_activation", json!(true)),
        ("/clock_scope", json!("logical-test")),
    ] {
        let mut wrong = value.clone();
        *wrong.pointer_mut(pointer).expect("fixture field") = replacement;
        assert!(parse(&wrong, &identity).is_none(), "{pointer}");
    }
    for field in ["accepted_task", "active_work_depth_hex", "block_height"] {
        let mut missing = value.clone();
        missing["result"]
            .as_object_mut()
            .expect("result")
            .remove(field);
        assert!(parse(&missing, &identity).is_none(), "{field}");
    }
    let mut legacy = value.clone();
    legacy
        .as_object_mut()
        .expect("wrapper")
        .remove("observation_temp_root_bound");
    assert!(
        parse(&legacy, &identity).is_none(),
        "old CLI cannot claim explicit temporary-root binding"
    );
    let mut extra = value.clone();
    extra["result"]["future_authority"] = json!(false);
    assert!(parse(&extra, &identity).is_none());
    let wire = serde_json::to_string(&value).expect("JSON");
    let duplicate = wire.replacen("\"generation\":9", "\"generation\":9,\"generation\":9", 1);
    assert!(parse_observation(duplicate.as_bytes(), &identity).is_none());
}

#[test]
fn inactive_and_absent_packets_remain_local_observations_without_authority() {
    let (identity, mut value) = response();
    value["result"]["active_chain_member"] = json!(false);
    value["result"]["active_depth"] = Value::Null;
    value["result"]["active_work_depth_hex"] = Value::Null;
    let inactive = parse(&value, &identity).expect("retained inactive packet");
    assert!(inactive.stored_exact);
    assert!(!inactive.active_chain_member);
    assert!(!inactive.execution_authority);

    value["result"]["stored_exact"] = json!(false);
    value["result"]["block_height"] = Value::Null;
    value["result"]["block_chainwork_hex"] = Value::Null;
    value["result"]["active_membership_sql_lookups"] = Value::Null;
    let absent = parse(&value, &identity).expect("local absence");
    assert!(!absent.stored_exact);
    assert!(!absent.global_absence_authority);
    value["result"]["active_tip"] = json!(identity.block);
    assert!(parse(&value, &identity).is_none());
}

#[test]
fn accepted_task_keeps_all_v3_identity_fields_and_requires_current_membership() {
    let (identity, mut value) = response();
    value["result"]["accepted_task"] = json!({
        "schema_version": 1,
        "task_id": digest("71"),
        "owner": digest("72"),
        "provider": digest("73"),
        "output_sha256": digest("74"),
        "accept_tx_id": digest("75"),
        "accepted_in_exact_packet": true,
        "current_status": "settled"
    });
    let observation = parse(&value, &identity).expect("current local task observation");
    let task = observation.accepted_task.expect("task");
    assert_eq!(task.task_id, digest("71"));
    assert_eq!(task.owner, digest("72"));
    assert_eq!(task.provider, digest("73"));
    assert_eq!(task.output_sha256, digest("74"));
    assert_eq!(task.accept_tx_id, digest("75"));
    for (field, replacement) in [
        ("schema_version", json!(2)),
        ("task_id", json!("not-a-digest")),
        ("owner", json!("not-a-digest")),
        ("provider", json!("A".repeat(64))),
        ("output_sha256", json!("11")),
        ("accept_tx_id", json!("1".repeat(65))),
        ("accepted_in_exact_packet", json!(false)),
        ("current_status", json!("receipt")),
    ] {
        let mut wrong = value.clone();
        wrong["result"]["accepted_task"][field] = replacement;
        assert!(parse(&wrong, &identity).is_none(), "{field}");
    }
    value["result"]["active_chain_member"] = json!(false);
    value["result"]["active_depth"] = Value::Null;
    value["result"]["active_work_depth_hex"] = Value::Null;
    assert!(parse(&value, &identity).is_none());
}

#[test]
fn work_difference_checks_borrow_underflow_and_canonical_width() {
    assert_eq!(subtract_work(&work(256), &work(1)), Some(work(255)));
    assert_eq!(subtract_work(&work(1), &work(256)), None);
    assert_eq!(subtract_work(&work(1), &work(1)), Some(work(0)));
    assert_eq!(subtract_work("00", &work(0)), None);
    assert_eq!(subtract_work(&"F".repeat(128), &work(0)), None);
}
