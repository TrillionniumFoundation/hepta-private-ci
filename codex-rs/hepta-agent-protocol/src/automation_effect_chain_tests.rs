use super::AutomationEffectChainObservation;
use super::AutomationEffectReconcileSnapshot;
use super::AutomationEffectReconcileState;
use serde_json::json;

#[test]
fn effect_reconcile_chain_round_trip_preserves_the_complete_non_authoritative_observation() {
    let expected = AutomationEffectReconcileSnapshot {
        state: AutomationEffectReconcileState::Terminal,
        effect: None,
        chain: Some(AutomationEffectChainObservation {
            schema_version: 3,
            block_id: "11".repeat(32),
            stored_exact: true,
            block_height: Some(7),
            block_chainwork_hex: Some(format!("{}01", "00".repeat(63))),
            active_tip: "22".repeat(32),
            active_tip_height: 11,
            active_tip_chainwork_hex: format!("{}05", "00".repeat(63)),
            active_chain_member: false,
            active_depth: None,
            active_work_depth_hex: None,
            active_membership_sql_lookups: Some(2),
            active_membership_sql_budget: 1024,
            confirmation_policy_min_depth: 3,
            confirmation_policy_min_work_depth_hex: format!("{}03", "00".repeat(63)),
            confirmation_policy_satisfied: false,
            provider_effect_key: Some("provider/fixture-v1:effect".to_string()),
            payload_sha256: Some("33".repeat(32)),
            accepted_task: None,
            owner_generation: 9,
            local_target_only: true,
            global_absence_authority: false,
            confirmation_authority: false,
            finality_authority: false,
            execution_authority: false,
        }),
    };
    let wire = serde_json::to_value(&expected).expect("serialize exact observation");
    assert_eq!(
        serde_json::from_value::<AutomationEffectReconcileSnapshot>(wire.clone())
            .expect("parse exact observation"),
        expected,
    );
    let mut unknown = wire;
    unknown["chain"]["unsupported_authority"] = json!(true);
    assert!(serde_json::from_value::<AutomationEffectReconcileSnapshot>(unknown).is_err());
}
