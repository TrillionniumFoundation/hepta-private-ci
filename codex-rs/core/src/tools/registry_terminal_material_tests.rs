use super::*;
use codex_extension_api::ToolPolicyContributor;
use codex_extension_api::ToolPolicyFuture;
use codex_extension_api::ToolPolicyTerminalInput;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

#[derive(Debug)]
struct Observed {
    call_id: String,
    attempt_id: String,
    outcome: ToolCallOutcome,
    material: ToolTerminalMaterial,
}

struct Observer(Arc<std::sync::Mutex<Vec<Observed>>>);

impl ToolPolicyContributor for Observer {
    fn wants_terminal_material(&self) -> bool {
        true
    }

    fn on_terminal_with_material<'a>(
        &'a self,
        input: ToolPolicyTerminalInput<'a>,
        material: ToolTerminalMaterial,
    ) -> ToolPolicyFuture<'a, ()> {
        self.0.lock().unwrap().push(Observed {
            call_id: input.call_id.to_string(),
            attempt_id: input.attempt_id.to_string(),
            outcome: input.outcome,
            material,
        });
        Box::pin(std::future::ready(Ok(())))
    }
}

struct LegacyCounter(Arc<AtomicUsize>);

impl ToolPolicyContributor for LegacyCounter {
    fn on_terminal<'a>(&'a self, _input: ToolPolicyTerminalInput<'a>) -> ToolPolicyFuture<'a, ()> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Box::pin(std::future::ready(Ok(())))
    }

    fn on_terminal_with_material<'a>(
        &'a self,
        _input: ToolPolicyTerminalInput<'a>,
        _material: ToolTerminalMaterial,
    ) -> ToolPolicyFuture<'a, ()> {
        panic!("legacy policy must not receive terminal material");
    }
}

struct ReturningCounter(Arc<AtomicUsize>);

impl ToolExecutor<ToolInvocation> for ReturningCounter {
    fn tool_name(&self) -> ToolName {
        ToolName::plain("synthetic_material")
    }
    fn spec(&self) -> ToolSpec {
        test_spec(&self.tool_name())
    }
    fn handle(&self, invocation: ToolInvocation) -> codex_tools::ToolExecutorFuture<'_> {
        let ordinal = self.0.fetch_add(1, Ordering::SeqCst) + 1;
        Box::pin(async move {
            if invocation.call_id == "failed-call" {
                return Err(FunctionCallError::RespondToModel(
                    "synthetic failure".into(),
                ));
            }
            let mut output = FunctionToolOutput::from_text(
                format!("result-{ordinal}"),
                /*success*/ Some(false),
            );
            output.post_tool_use_response = Some(serde_json::json!({"ordinal": ordinal}));
            Ok(Box::new(output) as Box<dyn ToolOutput>)
        })
    }
}

impl CoreToolRuntime for ReturningCounter {
    fn post_tool_use_payload(
        &self,
        invocation: &ToolInvocation,
        result: &dyn ToolOutput,
    ) -> Option<PostToolUsePayload> {
        if invocation.call_id == "unsupported-call" {
            return None;
        }
        Some(PostToolUsePayload {
            tool_name: HookToolName::new("synthetic_material"),
            tool_use_id: invocation.call_id.clone(),
            tool_input: serde_json::json!({}),
            tool_response: result
                .post_tool_use_response(&invocation.call_id, &invocation.payload)?,
        })
    }
}

#[tokio::test]
async fn actual_handler_material_preserves_attempts_failed_results_and_legacy_callbacks()
-> anyhow::Result<()> {
    let (mut session, turn) = crate::session::tests::make_session_and_context().await;
    let observed = Arc::new(std::sync::Mutex::new(Vec::new()));
    let legacy = Arc::new(AtomicUsize::new(0));
    let calls = Arc::new(AtomicUsize::new(0));
    let mut extensions =
        codex_extension_api::ExtensionRegistryBuilder::<crate::config::Config>::new();
    extensions.tool_policy_contributor(Arc::new(Observer(Arc::clone(&observed))));
    extensions.tool_policy_contributor(Arc::new(LegacyCounter(Arc::clone(&legacy))));
    session.services.extensions = Arc::new(extensions.build());
    let session = Arc::new(session);
    let turn = Arc::new(turn);
    let tool = Arc::new(ReturningCounter(Arc::clone(&calls))) as Arc<dyn CoreToolRuntime>;
    let registry = ToolRegistry::from_tools([tool]);
    for call_id in ["same-call", "same-call", "failed-call", "unsupported-call"] {
        let result = registry
            .dispatch_any_with_terminal_outcome(
                test_invocation(
                    Arc::clone(&session),
                    Arc::clone(&turn),
                    call_id,
                    ToolName::plain("synthetic_material"),
                ),
                /*terminal_outcome_reached*/ None,
            )
            .await;
        assert_eq!(result.is_err(), call_id == "failed-call");
    }
    assert_eq!(
        (calls.load(Ordering::SeqCst), legacy.load(Ordering::SeqCst)),
        (4, 4)
    );
    let observed = observed.lock().unwrap();
    assert_eq!(observed.len(), 4);
    let expected_commitment = |canonical_json: &[u8]| {
        let mut hash = Sha256::new();
        hash.update(b"hepta.tool-terminal.handler-response-json.v1\0");
        hash.update(canonical_json);
        ToolTerminalMaterial::Observed {
            sha256: hash.finalize().into(),
            canonical_bytes: canonical_json.len(),
        }
    };
    assert_eq!(
        observed
            .iter()
            .map(|r| (r.call_id.clone(), r.outcome, r.material))
            .collect::<Vec<_>>(),
        vec![
            (
                "same-call".to_string(),
                ToolCallOutcome::Completed { success: false },
                expected_commitment(br#"{"ordinal":1}"#)
            ),
            (
                "same-call".to_string(),
                ToolCallOutcome::Completed { success: false },
                expected_commitment(br#"{"ordinal":2}"#)
            ),
            (
                "failed-call".to_string(),
                ToolCallOutcome::Failed {
                    handler_executed: true
                },
                ToolTerminalMaterial::NoMaterial
            ),
            (
                "unsupported-call".to_string(),
                ToolCallOutcome::Completed { success: false },
                ToolTerminalMaterial::Unsupported
            ),
        ]
    );
    let attempts = observed
        .iter()
        .map(|r| r.attempt_id.as_str())
        .collect::<std::collections::BTreeSet<_>>();
    assert_eq!(attempts.len(), 4);
    assert!(attempts.iter().all(|id| !id.is_empty()));
    Ok(())
}
