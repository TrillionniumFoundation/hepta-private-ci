//! Exercise the actual production router with model metadata and managed features.
use std::collections::BTreeSet;
use std::sync::Arc;

use codex_features::Feature;
use codex_protocol::dynamic_tools::DynamicToolFunctionSpec;
use codex_protocol::dynamic_tools::DynamicToolSpec;
use codex_protocol::openai_models::ToolMode;
use pretty_assertions::assert_eq;
use serde_json::json;

use crate::session::step_context::StepContext;
use crate::session::tests::make_session_and_context;
use crate::session::turn_context::TurnContext;
use crate::tools::effective_tool_mode;

fn configure_finite(turn: &mut TurnContext) -> anyhow::Result<()> {
    let config = Arc::make_mut(&mut turn.config);
    for feature in [
        Feature::HeptaFiniteApplicationTools,
        Feature::ShellTool,
        Feature::UnifiedExec,
        Feature::Plugins,
        Feature::Apps,
        Feature::CodeMode,
        Feature::CodeModeOnly,
        Feature::CurrentTimeReminder,
        Feature::ViewImage,
    ] {
        // Config holds ManagedFeatures: preserve its fallible constraint check.
        config.features.enable(feature)?;
    }
    config.update_plan_enabled = true;
    let model = Arc::make_mut(&mut turn.model_info);
    model.tool_mode = Some(ToolMode::CodeModeOnly);
    model.supports_search_tool = true;
    model.experimental_supported_tools =
        vec!["send_user_message_async".into(), "test_sync_tool".into()];
    Ok(())
}

fn original_catalog() -> Vec<DynamicToolSpec> {
    [
        "hepta_notes_state",
        "hepta_notes_replace",
        "hepta_notes_status",
    ]
    .into_iter()
    .map(|name| {
        DynamicToolSpec::Function(DynamicToolFunctionSpec {
            name: name.into(),
            description: format!("Original finite catalog member {name}"),
            input_schema: json!({
                "type": "object",
                "properties": {},
                "additionalProperties": false,
            }),
            defer_loading: false,
        })
    })
    .collect()
}

#[tokio::test]
async fn finite_application_catalog_survives_model_tool_mode_and_experimental_tools()
-> anyhow::Result<()> {
    let (session, mut turn) = make_session_and_context().await;
    configure_finite(&mut turn)?;
    turn.dynamic_tools = original_catalog();
    assert_eq!(effective_tool_mode(&turn), ToolMode::Direct);
    assert!(!super::search_tool_enabled(&turn));
    let turn = Arc::new(turn);
    let step = StepContext::for_test(Arc::clone(&turn));
    let router = super::build_tool_router(
        &session,
        &turn,
        &step.environments,
        &step.mcp,
        /*apps_enabled*/ true,
        &step.step_store,
        /*tool_suggest_candidates*/ None,
    )?;
    let expected: BTreeSet<String> = [
        "hepta_notes_state",
        "hepta_notes_replace",
        "hepta_notes_status",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect();
    let names = router.registered_tool_names_for_test();
    assert!(
        names
            .iter()
            .all(codex_protocol::ToolName::is_default_namespace)
    );
    assert_eq!(
        names
            .into_iter()
            .map(|name| name.name)
            .collect::<BTreeSet<_>>(),
        expected
    );
    assert_eq!(
        router
            .model_visible_specs()
            .iter()
            .map(|spec| spec.name().to_owned())
            .collect::<BTreeSet<_>>(),
        expected
    );
    Ok(())
}

#[tokio::test]
async fn finite_application_empty_catalog_does_not_synthesize_code_or_model_tools()
-> anyhow::Result<()> {
    let (session, mut turn) = make_session_and_context().await;
    configure_finite(&mut turn)?;
    turn.dynamic_tools.clear();
    let turn = Arc::new(turn);
    let step = StepContext::for_test(Arc::clone(&turn));
    let router = super::build_tool_router(
        &session,
        &turn,
        &step.environments,
        &step.mcp,
        /*apps_enabled*/ true,
        &step.step_store,
        /*tool_suggest_candidates*/ None,
    )?;
    assert_eq!(effective_tool_mode(&turn), ToolMode::Direct);
    assert!(!super::search_tool_enabled(&turn));
    assert!(router.registered_tool_names_for_test().is_empty());
    assert!(router.model_visible_specs().is_empty());
    Ok(())
}

#[tokio::test]
async fn ordinary_profile_keeps_model_tool_mode_and_experimental_tool_selection()
-> anyhow::Result<()> {
    let (session, mut turn) = make_session_and_context().await;
    {
        let config = Arc::make_mut(&mut turn.config);
        assert!(
            !config
                .features
                .enabled(Feature::HeptaFiniteApplicationTools)
        );
        config.features.enable(Feature::CodeModeOnly)?;
        config.update_plan_enabled = true;
    }
    Arc::make_mut(&mut turn.model_info).tool_mode = Some(ToolMode::CodeModeOnly);
    assert_eq!(effective_tool_mode(&turn), ToolMode::CodeModeOnly);
    {
        let model = Arc::make_mut(&mut turn.model_info);
        model.tool_mode = Some(ToolMode::Direct);
        model.experimental_supported_tools = vec!["test_sync_tool".into()];
    }
    assert_eq!(effective_tool_mode(&turn), ToolMode::Direct);
    turn.dynamic_tools.clear();
    let turn = Arc::new(turn);
    let step = StepContext::for_test(Arc::clone(&turn));
    let router = super::build_tool_router(
        &session,
        &turn,
        &step.environments,
        &step.mcp,
        /*apps_enabled*/ false,
        &step.step_store,
        /*tool_suggest_candidates*/ None,
    )?;
    let registered: BTreeSet<_> = router
        .registered_tool_names_for_test()
        .into_iter()
        .map(|name| name.name)
        .collect();
    let visible: BTreeSet<_> = router
        .model_visible_specs()
        .iter()
        .map(|spec| spec.name().to_owned())
        .collect();
    for name in ["update_plan", "test_sync_tool"] {
        assert!(
            registered.contains(name),
            "missing ordinary registered tool {name}"
        );
        assert!(
            visible.contains(name),
            "missing ordinary visible tool {name}"
        );
    }
    Ok(())
}
