use std::sync::Arc;

use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ThreadStartInput;
use codex_extension_api::ToolCallOutcome;
use codex_extension_api::ToolCallSource;
use codex_extension_api::ToolName;
use codex_extension_api::ToolPayload;
use codex_extension_api::ToolPolicyContributor;
use codex_extension_api::ToolPolicyDecision;
use codex_extension_api::ToolPolicyInput;
use codex_extension_api::ToolPolicyTerminalInput;
use codex_extension_api::ToolTerminalMaterial;
use codex_hepta_contracts::ActionId;
use codex_hepta_contracts::GovernanceMode;
use codex_hepta_contracts::GovernanceReceipt;
use codex_hepta_contracts::HandlerOutcome;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_state::SqliteConfig;
use codex_state::StateRuntime;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde_json::Value;
use tempfile::TempDir;

use crate::GovernanceState;
use crate::ToolTerminalObservationAuthorityV1;
use crate::ToolTerminalObservationHandleV1;
use crate::ToolTerminalProjectionV1;
use crate::install_with_terminal_observations_v1;

struct Fixture {
    _temp: TempDir,
    policy: Arc<dyn ToolPolicyContributor>,
    observations: ToolTerminalObservationHandleV1,
    evidence: HeptaEvidenceStore,
    session: ExtensionData,
    thread: ExtensionData,
    turn: ExtensionData,
    tool: ToolName,
}

impl Fixture {
    async fn new() -> Self {
        Self::new_with_mode(GovernanceMode::Shadow).await
    }

    async fn new_with_mode(mode: GovernanceMode) -> Self {
        let temp = TempDir::new().unwrap();
        let config = SqliteConfig::new_for_testing(
            AbsolutePathBuf::try_from(temp.path().to_path_buf()).unwrap(),
        );
        let state = StateRuntime::init(config, "synthetic-provider".to_string())
            .await
            .unwrap();
        let evidence = HeptaEvidenceStore::open(state.sqlite()).await.unwrap();
        let session = ExtensionData::new("session-fixture");
        let thread = ExtensionData::new("thread-fixture");
        let turn = ExtensionData::new("turn-fixture");
        let mut builder = ExtensionRegistryBuilder::<()>::new();
        let observations =
            install_with_terminal_observations_v1(&mut builder, Some(state), mode, |_: &()| true);
        let registry = builder.build();
        for contributor in registry.thread_lifecycle_contributors() {
            contributor
                .on_thread_start(ThreadStartInput {
                    config: &(),
                    session_source: &Default::default(),
                    installation_id: "synthetic-installation",
                    persistent_thread_state_available: true,
                    environments: &[],
                    mcp_resource_client: None,
                    extension_metrics: None,
                    session_store: &session,
                    thread_store: &thread,
                })
                .await;
        }
        let policy = Arc::clone(registry.tool_policy_contributors().first().unwrap());
        Self {
            _temp: temp,
            policy,
            observations,
            evidence,
            session,
            thread,
            turn,
            tool: ToolName::namespaced("fixture_", "nonce"),
        }
    }

    fn input<'a>(
        &'a self,
        attempt: &'a str,
        call: &'a str,
        payload: &'a ToolPayload,
    ) -> ToolPolicyInput<'a> {
        ToolPolicyInput {
            session_store: &self.session,
            thread_store: &self.thread,
            turn_store: &self.turn,
            turn_id: "turn-fixture",
            call_id: call,
            attempt_id: attempt,
            tool_name: &self.tool,
            source: ToolCallSource::Direct,
            payload,
        }
    }

    async fn allow(&self, attempt: &str, call: &str) {
        let original = ToolPayload::Function {
            arguments: "{\"phase\":\"original\"}".to_string(),
        };
        let final_payload = ToolPayload::Function {
            arguments: "{\"phase\":\"authorized\"}".to_string(),
        };
        assert!(matches!(
            self.policy
                .admit(self.input(attempt, call, &original))
                .await
                .unwrap(),
            ToolPolicyDecision::Allow
        ));
        assert!(matches!(
            self.policy
                .authorize(self.input(attempt, call, &final_payload))
                .await
                .unwrap(),
            ToolPolicyDecision::Allow
        ));
    }

    fn terminal_input<'a>(
        &'a self,
        attempt: &'a str,
        call: &'a str,
        outcome: ToolCallOutcome,
    ) -> ToolPolicyTerminalInput<'a> {
        ToolPolicyTerminalInput {
            session_store: &self.session,
            thread_store: &self.thread,
            turn_store: &self.turn,
            turn_id: "turn-fixture",
            call_id: call,
            attempt_id: attempt,
            tool_name: &self.tool,
            source: ToolCallSource::Direct,
            outcome,
            host_accepted: true,
        }
    }

    async fn terminal(
        &self,
        attempt: &str,
        call: &str,
        outcome: ToolCallOutcome,
        material: ToolTerminalMaterial<'_>,
    ) {
        self.policy
            .on_terminal_with_material(self.terminal_input(attempt, call, outcome), material)
            .await
            .unwrap();
    }
}

#[derive(Default)]
struct Counter(usize);
impl Counter {
    fn execute(&mut self) -> Value {
        self.0 += 1;
        serde_json::json!({"counter": self.0})
    }
}

#[tokio::test]
async fn terminal_observation_reads_actual_first_output_and_rejects_shadow_replay() {
    let fixture = Fixture::new().await;
    let mut tool = Counter::default();
    fixture.allow("original", "same-call").await;
    let first = tool.execute();
    fixture
        .terminal(
            "original",
            "same-call",
            ToolCallOutcome::Completed { success: false },
            ToolTerminalMaterial::HandlerResponse(&first),
        )
        .await;
    let original = fixture
        .observations
        .for_attempt("original")
        .unwrap()
        .unwrap();
    let expected = ToolTerminalProjectionV1::Observed {
        sha256: Sha256Digest::for_bytes(
            b"hepta.tool-terminal.handler-response-json.v1\0{\"counter\":1}",
        ),
        canonical_bytes: 13,
    };
    assert!(original.projection() == &expected);
    assert!(original.tool_name() == &fixture.tool);
    assert!(original.authority() == ToolTerminalObservationAuthorityV1::DenyAll);
    assert!(
        original.receipt().receipt.admission.action.payload_sha256
            != original
                .receipt()
                .receipt
                .authorization
                .as_ref()
                .unwrap()
                .action
                .payload_sha256
    );
    fixture.allow("replay", "same-call").await;
    let second = tool.execute();
    fixture
        .terminal(
            "replay",
            "same-call",
            ToolCallOutcome::Completed { success: false },
            ToolTerminalMaterial::HandlerResponse(&second),
        )
        .await;
    assert!(tool.0 == 2 && first != second);
    assert!(
        fixture
            .observations
            .for_attempt("replay")
            .unwrap()
            .is_none()
    );
    assert!(fixture.observations.latest().unwrap().as_ref() == Some(&original));
    let owner = fixture
        .evidence
        .get_action_evidence(&ActionId::for_tool_call(
            "thread-fixture",
            "turn-fixture",
            "same-call",
        ))
        .await
        .unwrap();
    assert!(owner.receipt.as_ref() == Some(original.receipt()));
}

#[tokio::test]
async fn terminal_observation_reordered_replay_cannot_publish_before_the_owner() {
    let fixture = Fixture::new().await;
    let mut tool = Counter::default();
    fixture.allow("original", "same-call").await;
    let first = tool.execute();
    fixture.allow("replay", "same-call").await;
    let second = tool.execute();
    fixture
        .terminal(
            "replay",
            "same-call",
            ToolCallOutcome::Completed { success: true },
            ToolTerminalMaterial::HandlerResponse(&second),
        )
        .await;
    assert!(fixture.observations.latest().unwrap().is_none());
    fixture
        .terminal(
            "original",
            "same-call",
            ToolCallOutcome::Completed { success: true },
            ToolTerminalMaterial::HandlerResponse(&first),
        )
        .await;
    let original = fixture.observations.latest().unwrap().unwrap();
    assert!(original.attempt_id() == "original");
    fixture
        .terminal(
            "original",
            "same-call",
            ToolCallOutcome::Completed { success: true },
            ToolTerminalMaterial::HandlerResponse(&second),
        )
        .await;
    assert!(fixture.observations.latest().unwrap().as_ref() == Some(&original));
}

#[tokio::test]
async fn terminal_observation_distinguishes_absent_unsupported_and_oversize_material() {
    let fixture = Fixture::new().await;
    let oversized = Value::String("synthetic".repeat(12_000));
    for (call, outcome, material, expected) in [
        (
            "failed",
            ToolCallOutcome::Failed {
                handler_executed: true,
            },
            ToolTerminalMaterial::NoMaterial,
            ToolTerminalProjectionV1::NoMaterial,
        ),
        (
            "unsupported",
            ToolCallOutcome::Completed { success: true },
            ToolTerminalMaterial::Unsupported,
            ToolTerminalProjectionV1::Unsupported,
        ),
        (
            "oversize",
            ToolCallOutcome::Completed { success: true },
            ToolTerminalMaterial::HandlerResponse(&oversized),
            ToolTerminalProjectionV1::Oversize,
        ),
    ] {
        fixture.allow(call, call).await;
        fixture.terminal(call, call, outcome, material).await;
        let observation = fixture.observations.for_attempt(call).unwrap().unwrap();
        assert!(observation.projection() == &expected);
    }
    assert!(
        fixture
            .observations
            .for_attempt("same-call")
            .unwrap()
            .is_none()
    );
}

#[tokio::test]
async fn preexisting_receipt_cannot_acquire_later_material_from_a_retained_claim() {
    let fixture = Fixture::new_with_mode(GovernanceMode::Enforce).await;
    let mut tool = Counter::default();
    fixture.allow("original", "first-call").await;
    let first = tool.execute();
    let action = ActionId::for_tool_call("thread-fixture", "turn-fixture", "first-call");
    let stored = fixture.evidence.get_action_evidence(&action).await.unwrap();
    let receipt = GovernanceReceipt::new(
        stored.admission.unwrap(),
        stored.authorization,
        /*host_accepted*/ true,
        HandlerOutcome::HandlerCompleted {
            reported_success: true,
        },
    );
    // Inject the real durable prefix of a lost confirmation: the original
    // receipt exists while its original in-process claim has not been released.
    fixture.evidence.append_receipt(&receipt).await.unwrap();
    let before = fixture.evidence.get_action_evidence(&action).await.unwrap();
    let state = fixture.thread.get::<GovernanceState>().unwrap();
    assert!(state.owns_action(&action, "original").unwrap());

    fixture.allow("later", "later-call").await;
    let second = tool.execute();
    assert!(first != second && tool.0 == 2);
    fixture
        .terminal(
            "original",
            "first-call",
            ToolCallOutcome::Completed { success: true },
            ToolTerminalMaterial::HandlerResponse(&second),
        )
        .await;
    assert!(
        fixture
            .observations
            .for_attempt("original")
            .unwrap()
            .is_none(),
        "a preexisting V1 receipt cannot acquire a new output commitment"
    );
    assert!(!state.owns_action(&action, "original").unwrap());
    assert!(fixture.evidence.get_action_evidence(&action).await.unwrap() == before);

    fixture
        .terminal(
            "later",
            "later-call",
            ToolCallOutcome::Completed { success: true },
            ToolTerminalMaterial::HandlerResponse(&second),
        )
        .await;
    assert!(fixture.observations.for_attempt("later").unwrap().is_some());
}

#[tokio::test]
async fn concurrent_terminal_writers_return_only_the_actual_inserted_receipt() {
    let fixture = Fixture::new_with_mode(GovernanceMode::Enforce).await;
    fixture.allow("original", "concurrent-call").await;
    let state = fixture.thread.get::<GovernanceState>().unwrap();
    let input = || {
        fixture.terminal_input(
            "original",
            "concurrent-call",
            ToolCallOutcome::Completed { success: true },
        )
    };
    let (left, right) = tokio::join!(
        state.terminal_inserted_receipt(input()),
        state.terminal_inserted_receipt(input()),
    );
    let mut inserted = Vec::new();
    for result in [left, right] {
        match result {
            Ok(Some(receipt)) => inserted.push(receipt),
            Ok(None) => {}
            // A real SQLite writer conflict can remain unconfirmed in Enforce;
            // it must not return an insertion witness for an existing receipt.
            Err(error) => assert!(error.reason_code() == "hepta_evidence_write_failed"),
        }
    }
    assert!(inserted.len() == 1);
    let action = ActionId::for_tool_call("thread-fixture", "turn-fixture", "concurrent-call");
    let stored = fixture.evidence.get_action_evidence(&action).await.unwrap();
    assert!(stored.receipt.unwrap().receipt == inserted[0]);
    assert!(!state.owns_action(&action, "original").unwrap());
}
