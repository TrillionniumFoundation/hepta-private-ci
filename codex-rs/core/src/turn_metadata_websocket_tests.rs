use super::*;
use pretty_assertions::assert_eq;

fn websocket_metadata_state() -> anyhow::Result<(TempDir, TurnMetadataState)> {
    let temp_dir = TempDir::new()?;
    let state = TurnMetadataState::new(
        "session-a".to_string(),
        "thread-a".to_string(),
        /*forked_from_thread_id*/ None,
        /*parent_thread_id*/ None,
        &SessionSource::Exec,
        /*thread_source*/ None,
        "turn-a".to_string(),
        temp_dir.path().abs(),
        &PermissionProfile::read_only(),
        WindowsSandboxLevel::Disabled,
        /*enforce_managed_network*/ false,
        /*auto_review_enabled*/ false,
        &model_info_from_slug("gpt-5.4"),
    );
    Ok((temp_dir, state))
}

#[test]
fn websocket_metadata_preserves_complete_configured_extra_provenance() -> anyhow::Result<()> {
    let (_temp_dir, state) = websocket_metadata_state()?;
    let configured = BTreeMap::from([
        ("codex_security_surface".to_string(), "sdk".to_string()),
        (
            "future_product_boundary".to_string(),
            "account-a".to_string(),
        ),
    ]);
    state.set_responses_api_metadata(configured.clone());
    state.set_responsesapi_client_metadata(HashMap::from([
        (
            "codex_security_surface".to_string(),
            "untrusted".to_string(),
        ),
        ("fiber_run_id".to_string(), "first".to_string()),
    ]));
    let first = state.responses_metadata_template();
    for (key, value) in &configured {
        assert_eq!(first.extra.get(key), Some(value));
    }
    assert_eq!(first.extra["codex_security_surface"], "sdk");
    assert_eq!(first.extra["fiber_run_id"], "first");

    state.set_responsesapi_client_metadata(HashMap::from([
        (
            "codex_security_surface".to_string(),
            "different-untrusted".to_string(),
        ),
        ("fiber_run_id".to_string(), "second".to_string()),
    ]));
    let second = state.responses_metadata_template();
    // Current connection identity uses this complete recovery projection.
    // Caller changes retain the conservative separate-connection boundary.
    assert_ne!(
        serde_json::to_value(first.turn_recovery_compatibility_projection())?,
        serde_json::to_value(second.turn_recovery_compatibility_projection())?,
    );
    let wire = second
        .turn_metadata_value()
        .ok_or_else(|| anyhow::anyhow!("second turn metadata"))?;
    assert_eq!(wire["fiber_run_id"], "second");
    assert_eq!(wire["codex_security_surface"], "sdk");
    assert!(
        !state
            .mcp_metadata_template()
            .extra
            .contains_key("codex_security_surface")
    );

    let mut changed_configured = configured;
    changed_configured.insert(
        "future_product_boundary".to_string(),
        "account-b".to_string(),
    );
    state.set_responses_api_metadata(changed_configured);
    let changed = state.responses_metadata_template();
    assert_ne!(
        serde_json::to_value(second.turn_recovery_compatibility_projection())?,
        serde_json::to_value(changed.turn_recovery_compatibility_projection())?,
        "all configured keys bind the complete identity, including names unknown to Core",
    );
    Ok(())
}

#[test]
fn recovered_metadata_without_provenance_binds_all_extra() -> anyhow::Result<()> {
    let (_temp_dir, state) = websocket_metadata_state()?;
    state.set_responses_api_metadata(BTreeMap::from([(
        "codex_security_surface".to_string(),
        "sdk".to_string(),
    )]));
    state.set_responsesapi_client_metadata(HashMap::from([(
        "fiber_run_id".to_string(),
        "historical".to_string(),
    )]));
    let original = state.responses_metadata_template();
    let recovery_json = serde_json::to_value(original.turn_recovery_compatibility_projection())?;
    let start = original.turn_recovery_start_state(/*final_output_json_schema*/ None);
    state.set_responses_api_metadata(BTreeMap::from([(
        "codex_security_surface".to_string(),
        "current-config".to_string(),
    )]));
    state.apply_recovery_start_state(&start);
    let recovered = state.responses_metadata_template();
    assert_eq!(recovered.extra, original.extra);
    assert_eq!(
        serde_json::to_value(recovered.turn_recovery_compatibility_projection())?,
        recovery_json,
        "the persisted merged metadata and recovery identity remain unchanged",
    );
    assert_eq!(
        serde_json::to_value(recovered.turn_recovery_compatibility_projection())?["extra"],
        serde_json::to_value(&original.extra)?,
    );
    let mut changed = recovered.clone();
    changed
        .extra
        .insert("fiber_run_id".to_string(), "different".to_string());
    assert_ne!(
        serde_json::to_value(recovered.turn_recovery_compatibility_projection())?,
        serde_json::to_value(changed.turn_recovery_compatibility_projection())?,
        "unclassified recovered keys cannot be treated as caller-only attribution",
    );
    Ok(())
}
