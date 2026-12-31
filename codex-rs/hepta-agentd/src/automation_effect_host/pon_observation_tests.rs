use super::*;
use serde_json::json;

fn observation() -> serde_json::Value {
    json!({"clock_scope":"local-wall", "production_activation":false,
        "result": {"schema":"pon-native-exact-packet-observation-v3", "block":"11".repeat(32),
        "stored_exact":true, "block_height":2, "block_chainwork_hex":format!("{:0128x}", 250),
        "active_tip":"22".repeat(32), "active_tip_height":5,
        "active_tip_chainwork_hex":format!("{:0128x}", 270), "active_chain_member":true,
        "active_depth":3, "active_work_depth_hex":format!("{:0128x}", 20),
        "active_membership_sql_lookups":8, "active_membership_sql_budget":1024, "generation":6,
        "accepted_task":{"schema_version":1,"task_id":"33".repeat(32),"owner":"44".repeat(32),
            "provider":"55".repeat(32),"output_sha256":"66".repeat(32),"accept_tx_id":"77".repeat(32),
            "accepted_in_exact_packet":true,"current_status":"settled"},
        "local_target_only":true,"global_absence_authority":false,"confirmation_authority":false,
        "finality_authority":false,"execution_authority":false,"production_activation":false}})
}

#[test]
fn exact_current_shape_preserves_local_retention_across_reorg() {
    let mut value = observation();
    let active = parse(&serde_json::to_vec(&value).unwrap()).unwrap();
    assert!(active.stored_exact);
    value["result"]["active_chain_member"] = json!(false);
    value["result"]["active_depth"] = json!(null);
    value["result"]["active_work_depth_hex"] = json!(null);
    value["result"]["accepted_task"] = json!(null);
    let orphan = parse(&serde_json::to_vec(&value).unwrap()).unwrap();
    assert_eq!(active.operation_digest(), orphan.operation_digest());
    value["result"]["stored_exact"] = json!(false);
    value["result"]["block_height"] = json!(null);
    value["result"]["block_chainwork_hex"] = json!(null);
    value["result"]["active_membership_sql_lookups"] = json!(null);
    assert!(
        !parse(&serde_json::to_vec(&value).unwrap())
            .unwrap()
            .stored_exact
    );
}

#[test]
fn incomplete_wrong_wrapper_and_unknown_versions_are_rejected() {
    let original = observation();
    for key in original["result"].as_object().unwrap().keys() {
        let mut value = original.clone();
        value["result"].as_object_mut().unwrap().remove(key);
        assert!(
            parse(&serde_json::to_vec(&value).unwrap()).is_none(),
            "missing {key}"
        );
    }
    for (pointer, replacement) in [
        (
            "/result/schema",
            json!("pon-native-exact-packet-observation-v2"),
        ),
        ("/result/accepted_task/schema_version", json!(2)),
        (
            "/result/accepted_task/accepted_in_exact_packet",
            json!(false),
        ),
        ("/result/accepted_task/current_status", json!("pending")),
        ("/result/accepted_task/provider", json!("FF".repeat(32))),
        ("/result/global_absence_authority", json!(true)),
        ("/result/active_depth", json!(2)),
        (
            "/result/active_work_depth_hex",
            json!(format!("{:0128x}", 19)),
        ),
        ("/result/active_chain_member", json!(false)),
        ("/result/stored_exact", json!(false)),
        ("/result/active_membership_sql_lookups", json!(1025)),
        ("/result/active_membership_sql_budget", json!(2048)),
        ("/clock_scope", json!("logical-test")),
    ] {
        let mut value = original.clone();
        *value.pointer_mut(pointer).unwrap() = replacement;
        assert!(
            parse(&serde_json::to_vec(&value).unwrap()).is_none(),
            "{pointer}"
        );
    }
    let mut value = original.clone();
    value["result"]["unexpected"] = json!(null);
    assert!(parse(&serde_json::to_vec(&value).unwrap()).is_none());
    assert!(parse(&serde_json::to_vec(&original["result"]).unwrap()).is_none());
    assert!(parse(&serde_json::to_vec(&json!({"result":original})).unwrap()).is_none());
    let duplicate = serde_json::to_string(&original).unwrap().replacen(
        "\"stored_exact\":true",
        "\"stored_exact\":false,\"stored_exact\":true",
        1,
    );
    assert!(parse(duplicate.as_bytes()).is_none());
}
