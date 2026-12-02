use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitDecisionReceiptV2;
use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_automation::CircuitEdgeV2;
use codex_hepta_automation::CircuitFleetLeaseRefV1;
use codex_hepta_automation::CircuitJoinReceiptV2;
use codex_hepta_automation::CircuitNodeRoleV2;
use codex_hepta_automation::CircuitNodeV2;
use codex_hepta_automation::CircuitPortV2;
use codex_hepta_automation::CircuitRunStateV2;
use codex_hepta_automation::TaskFlowError;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

#[path = "circuit_v2/clock_tests.rs"]
mod clock_tests;
#[path = "circuit_v2/recovery_tests.rs"]
mod recovery_tests;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c52";

struct Fixture {
    _temp: tempfile::TempDir,
    layout: codex_hepta_paths::HeptaAgentLayout,
}

impl Fixture {
    fn new() -> Self {
        let temp = tempfile::tempdir().unwrap_or_else(|error| panic!("temp root: {error:?}"));
        let root = temp
            .path()
            .canonicalize()
            .unwrap_or_else(|error| panic!("canonical temp root: {error:?}"));
        let fleet_root = HeptaFleetRoot::parse(root.join("fleet"))
            .unwrap_or_else(|error| panic!("fleet root: {error:?}"));
        let registry = FleetRegistry::initialize(fleet_root.clone())
            .unwrap_or_else(|error| panic!("fleet registry: {error:?}"));
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace).unwrap_or_else(|error| panic!("workspace: {error:?}"));
        let workspace = workspace
            .canonicalize()
            .unwrap_or_else(|error| panic!("canonical workspace: {error:?}"));
        let manifest = AgentManifest::new(
            AgentId::parse(AGENT_ID).unwrap_or_else(|error| panic!("agent id: {error:?}")),
            WorkspaceBinding::new(workspace, &fleet_root)
                .unwrap_or_else(|error| panic!("workspace binding: {error:?}")),
            ResourceBudget::local_default(),
        )
        .unwrap_or_else(|error| panic!("manifest: {error:?}"));
        Self {
            _temp: temp,
            layout: registry
                .register(manifest)
                .unwrap_or_else(|error| panic!("register agent: {error:?}"))
                .layout,
        }
    }
}

fn digest(label: &str) -> Sha256Digest {
    Sha256Digest::for_bytes(label.as_bytes())
}

fn port(name: &str, schema: &Sha256Digest) -> CircuitPortV2 {
    CircuitPortV2::new(name, schema.clone()).unwrap_or_else(|error| panic!("port: {error:?}"))
}

fn definition() -> CircuitDefinitionV2 {
    let schema = digest("circuit-v2-signal");
    let nodes = vec![
        CircuitNodeV2::new("observe", CircuitNodeRoleV2::Observe)
            .with_ports(vec![], vec![port("out", &schema)]),
        CircuitNodeV2::new("decide", CircuitNodeRoleV2::Decide)
            .with_ports(vec![port("in", &schema)], vec![port("out", &schema)]),
        CircuitNodeV2::new("guard", CircuitNodeRoleV2::TransformGuard)
            .with_ports(vec![port("in", &schema)], vec![port("out", &schema)]),
        CircuitNodeV2::new("child", CircuitNodeRoleV2::OrganCall)
            .with_ports(vec![port("in", &schema)], vec![port("out", &schema)])
            .with_capability("organ.retrieval"),
        CircuitNodeV2::new("effect", CircuitNodeRoleV2::Effect)
            .with_ports(vec![port("in", &schema)], vec![port("out", &schema)])
            .with_capability("provider.deliver")
            .with_idempotency_template("taskflow-logical-effect-v1"),
        CircuitNodeV2::new("wait", CircuitNodeRoleV2::Wait)
            .with_ports(vec![port("in", &schema)], vec![port("out", &schema)]),
        CircuitNodeV2::new("join", CircuitNodeRoleV2::Join)
            .with_ports(vec![port("in", &schema)], vec![port("out", &schema)]),
        CircuitNodeV2::new("success", CircuitNodeRoleV2::ExitSuccess)
            .with_ports(vec![port("in", &schema)], vec![]),
    ];
    let edges = vec![
        CircuitEdgeV2::new("e-observe-decide", "observe", "out", "decide", "in"),
        CircuitEdgeV2::new("e-decide-guard", "decide", "out", "guard", "in"),
        CircuitEdgeV2::new("e-guard-child", "guard", "out", "child", "in")
            .conditioned(digest("guard-approved")),
        CircuitEdgeV2::new("e-child-effect", "child", "out", "effect", "in"),
        CircuitEdgeV2::new("e-effect-wait", "effect", "out", "wait", "in"),
        CircuitEdgeV2::new("e-wait-join", "wait", "out", "join", "in"),
        CircuitEdgeV2::new("e-join-success", "join", "out", "success", "in"),
    ];
    CircuitDefinitionV2::new(
        "retrieval-delivery-circuit",
        2,
        None,
        None,
        "observe",
        nodes,
        edges,
        vec![
            "organ.retrieval".to_string(),
            "provider.deliver".to_string(),
        ],
        digest("route-policy-v2"),
        digest("parameter-bundle-v2"),
        digest("resource-profile-v2"),
        4,
        32,
    )
    .unwrap_or_else(|error| panic!("definition: {error:?}"))
}

fn fleet_lease(definition: &CircuitDefinitionV2) -> CircuitFleetLeaseRefV1 {
    CircuitFleetLeaseRefV1 {
        allocation_id: "fleet-allocation-circuit-1".to_string(),
        host_id: "host-a".to_string(),
        host_generation: 1,
        authority_epoch: 7,
        lease_generation: 1,
        expires_at_ms: 100_000,
        semantic_digest: digest("fleet-semantic"),
        verified_use_witness_digest: digest("fleet-authority-witness"),
        resource_profile_digest: definition.resource_profile_digest.clone(),
        remaining_projection_digest: digest("fleet-remaining-projection"),
    }
}

fn fence() -> TaskFlowFence {
    TaskFlowFence::new(
        AgentId::parse(AGENT_ID).unwrap_or_else(|error| panic!("agent id: {error:?}")),
        "circuit-v2-owner",
        1,
        1,
        "circuit-v2-fence",
    )
    .unwrap_or_else(|error| panic!("fence: {error:?}"))
}

fn completion(
    id: &str,
    selected: Option<&str>,
    node: CircuitNodeRoleV2,
    route_policy_digest: &Sha256Digest,
) -> CircuitActivationCompletionV2 {
    let decision_receipt = (node == CircuitNodeRoleV2::Decide).then(|| CircuitDecisionReceiptV2 {
        candidate_set_digest: digest("candidate-set"),
        policy_digest: route_policy_digest.clone(),
        model_receipt_digest: digest("model-receipt"),
        selected_edge_id: selected
            .unwrap_or_else(|| panic!("decision edge must be present"))
            .to_string(),
        propensity_micros: Some(500_000),
    });
    let join_receipts = if node == CircuitNodeRoleV2::Join {
        vec![
            CircuitJoinReceiptV2 {
                source_id: "branch-a".to_string(),
                receipt_digest: digest("join-a"),
            },
            CircuitJoinReceiptV2 {
                source_id: "branch-b".to_string(),
                receipt_digest: digest("join-b"),
            },
        ]
    } else {
        Vec::new()
    };
    CircuitActivationCompletionV2 {
        completion_id: id.to_string(),
        output_digest: digest(&format!("{id}-output")),
        receipt_digest: digest(&format!("{id}-receipt")),
        selected_edge_id: selected.map(str::to_string),
        decision_receipt,
        join_receipts,
        child_run_id: (node == CircuitNodeRoleV2::OrganCall)
            .then(|| "child-circuit-run-1".to_string()),
        effect_step_id: (node == CircuitNodeRoleV2::Effect)
            .then(|| "taskflow-effect-step-1".to_string()),
    }
}

#[tokio::test]
async fn circuit_v2_persists_choice_before_effect_and_recovers_mid_run() {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout)
        .await
        .expect("automation store");
    let definition = definition();
    let plan = definition.compile_plan().expect("plan");
    assert!(!plan.authority_granted);
    assert_eq!(
        plan.topological_order,
        [
            "observe", "decide", "guard", "child", "effect", "wait", "join", "success"
        ]
    );
    store
        .register_circuit_definition_v2(&definition, 100)
        .await
        .expect("register V2");
    let initial_signal = digest("initial-signal");
    let lease = fleet_lease(&definition);
    let original = store
        .start_circuit_run_v2("circuit-run-1", &definition, &initial_signal, &lease, 101)
        .await
        .expect("start V2 run");
    let replay = store
        .start_circuit_run_v2("circuit-run-1", &definition, &initial_signal, &lease, 101)
        .await
        .expect("exact input replay");
    assert_eq!(original, replay);
    assert!(matches!(
        store
            .start_circuit_run_v2(
                "circuit-run-1",
                &definition,
                &digest("different-initial-signal"),
                &lease,
                101,
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    let owner = fence();

    let observe = store
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 102, 10_000)
        .await
        .expect("claim observe")
        .expect("observe activation");
    assert_eq!(observe.node_id, "observe");
    store
        .complete_circuit_activation_v2(
            "circuit-run-1",
            observe.activation_id,
            &owner,
            &completion(
                "observe-complete",
                Some("e-observe-decide"),
                CircuitNodeRoleV2::Observe,
                &definition.route_policy_digest,
            ),
            103,
        )
        .await
        .expect("complete observe");

    let decide = store
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 104, 10_000)
        .await
        .expect("claim decide")
        .expect("decide activation");
    let advance = store
        .complete_circuit_activation_v2(
            "circuit-run-1",
            decide.activation_id,
            &owner,
            &completion(
                "decide-complete",
                Some("e-decide-guard"),
                CircuitNodeRoleV2::Decide,
                &definition.route_policy_digest,
            ),
            105,
        )
        .await
        .expect("commit durable decision");
    assert_eq!(
        advance
            .completed
            .completion
            .as_ref()
            .and_then(|value| value.decision_receipt.as_ref())
            .map(|value| value.selected_edge_id.as_str()),
        Some("e-decide-guard")
    );

    let guard = store
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 106, 10_000)
        .await
        .expect("claim guard")
        .expect("guard activation");
    store
        .complete_circuit_activation_v2(
            "circuit-run-1",
            guard.activation_id,
            &owner,
            &completion(
                "guard-complete",
                Some("e-guard-child"),
                CircuitNodeRoleV2::TransformGuard,
                &definition.route_policy_digest,
            ),
            107,
        )
        .await
        .expect("complete guard");

    let child = store
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 108, 10_000)
        .await
        .expect("claim child")
        .expect("child activation");
    store
        .complete_circuit_activation_v2(
            "circuit-run-1",
            child.activation_id,
            &owner,
            &completion(
                "child-complete",
                Some("e-child-effect"),
                CircuitNodeRoleV2::OrganCall,
                &definition.route_policy_digest,
            ),
            109,
        )
        .await
        .expect("complete child");

    // Reopen after the branch and child receipts are durable. The next effect
    // activation must be recovered from SQLite, not recomputed from a newer
    // policy or child result.
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout)
        .await
        .expect("reopen automation store");
    let effect = reopened
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 110, 10_000)
        .await
        .expect("claim effect after reopen")
        .expect("effect activation");
    assert_eq!(effect.node_id, "effect");
    assert_eq!(
        effect.predecessor_activation_id,
        Some(child.activation_id),
        "effect preserves the durable choice/child predecessor"
    );
    reopened
        .complete_circuit_activation_v2(
            "circuit-run-1",
            effect.activation_id,
            &owner,
            &completion(
                "effect-terminal",
                Some("e-effect-wait"),
                CircuitNodeRoleV2::Effect,
                &definition.route_policy_digest,
            ),
            111,
        )
        .await
        .expect("effect advances only with a referenced TaskFlow step receipt");

    let wait = reopened
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 112, 10_000)
        .await
        .expect("claim wait")
        .expect("wait activation");
    reopened
        .complete_circuit_activation_v2(
            "circuit-run-1",
            wait.activation_id,
            &owner,
            &completion(
                "wait-observed",
                Some("e-wait-join"),
                CircuitNodeRoleV2::Wait,
                &definition.route_policy_digest,
            ),
            113,
        )
        .await
        .expect("complete wait");

    let join = reopened
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 114, 10_000)
        .await
        .expect("claim join")
        .expect("join activation");
    reopened
        .complete_circuit_activation_v2(
            "circuit-run-1",
            join.activation_id,
            &owner,
            &completion(
                "join-complete",
                Some("e-join-success"),
                CircuitNodeRoleV2::Join,
                &definition.route_policy_digest,
            ),
            115,
        )
        .await
        .expect("complete join");

    let exit = reopened
        .claim_next_circuit_activation_v2("circuit-run-1", &owner, 116, 10_000)
        .await
        .expect("claim exit")
        .expect("exit activation");
    let terminal = reopened
        .complete_circuit_activation_v2(
            "circuit-run-1",
            exit.activation_id,
            &owner,
            &completion(
                "exit-success",
                None,
                CircuitNodeRoleV2::ExitSuccess,
                &definition.route_policy_digest,
            ),
            117,
        )
        .await
        .expect("complete exit");
    assert_eq!(terminal.run_state, CircuitRunStateV2::Succeeded);
    assert_eq!(
        reopened
            .circuit_run_v2("circuit-run-1")
            .await
            .expect("read run")
            .expect("run")
            .state,
        CircuitRunStateV2::Succeeded
    );
}

#[tokio::test]
async fn circuit_v2_terminal_completion_replays_after_reopen_without_new_activation() {
    for (exit_role, expected_state) in [
        (CircuitNodeRoleV2::ExitSuccess, CircuitRunStateV2::Succeeded),
        (CircuitNodeRoleV2::ExitFailure, CircuitRunStateV2::Failed),
        (CircuitNodeRoleV2::ExitAbstain, CircuitRunStateV2::Abstained),
        (CircuitNodeRoleV2::ExitCancel, CircuitRunStateV2::Cancelled),
    ] {
        let fixture = Fixture::new();
        let store = AutomationStore::open(&fixture.layout)
            .await
            .expect("automation store");
        let schema = digest("terminal-replay-signal");
        let definition = CircuitDefinitionV2::new(
            "terminal-replay",
            /*version*/ 2,
            /*predecessor_digest*/ None,
            /*compatibility_source_digest*/ None,
            "observe",
            vec![
                CircuitNodeV2::new("observe", CircuitNodeRoleV2::Observe)
                    .with_ports(vec![], vec![port("out", &schema)]),
                CircuitNodeV2::new("exit", exit_role).with_ports(vec![port("in", &schema)], vec![]),
            ],
            vec![CircuitEdgeV2::new("finish", "observe", "out", "exit", "in")],
            vec![],
            digest("terminal-route"),
            digest("terminal-parameters"),
            digest("terminal-resources"),
            /*max_rounds*/ 1,
            /*max_activations*/ 2,
        )
        .expect("terminal definition");
        store
            .register_circuit_definition_v2(&definition, /*now_ms*/ 100)
            .await
            .expect("register");
        store
            .start_circuit_run_v2(
                "terminal-run",
                &definition,
                &digest("terminal-input"),
                &fleet_lease(&definition),
                /*now_ms*/ 101,
            )
            .await
            .expect("start");
        let owner = fence();
        let observe = store
            .claim_next_circuit_activation_v2(
                "terminal-run",
                &owner,
                /*now_ms*/ 102,
                /*lease_duration_ms*/ 10_000,
            )
            .await
            .expect("claim observe")
            .expect("observe");
        store
            .complete_circuit_activation_v2(
                "terminal-run",
                observe.activation_id,
                &owner,
                &completion(
                    "terminal-observe",
                    Some("finish"),
                    CircuitNodeRoleV2::Observe,
                    &definition.route_policy_digest,
                ),
                /*now_ms*/ 103,
            )
            .await
            .expect("complete observe");
        let exit = store
            .claim_next_circuit_activation_v2(
                "terminal-run",
                &owner,
                /*now_ms*/ 104,
                /*lease_duration_ms*/ 10_000,
            )
            .await
            .expect("claim exit")
            .expect("exit");
        let receipt = completion(
            "terminal-exit",
            /*selected*/ None,
            exit_role,
            &definition.route_policy_digest,
        );
        let committed = store
            .complete_circuit_activation_v2(
                "terminal-run",
                exit.activation_id,
                &owner,
                &receipt,
                /*now_ms*/ 105,
            )
            .await
            .expect("commit terminal completion");
        assert_eq!(committed.run_state, expected_state);
        assert!(committed.next_activation.is_none());
        let run_before = store
            .circuit_run_v2("terminal-run")
            .await
            .expect("read run");
        store.close().await;

        // An acknowledgement may be lost after the terminal write commits.
        // Reopen the actual durable store and retry only the identical receipt.
        let reopened = AutomationStore::open(&fixture.layout)
            .await
            .expect("reopen automation store");
        let replay = reopened
            .complete_circuit_activation_v2(
                "terminal-run",
                exit.activation_id,
                &owner,
                &receipt,
                /*now_ms*/ 106,
            )
            .await
            .expect("read back exact committed terminal completion");
        assert_eq!(replay, committed);

        let mut changed = receipt.clone();
        changed.output_digest = digest("different-terminal-output");
        assert!(matches!(
            reopened
                .complete_circuit_activation_v2(
                    "terminal-run",
                    exit.activation_id,
                    &owner,
                    &changed,
                    /*now_ms*/ 107,
                )
                .await,
            Err(TaskFlowError::Conflict(_))
        ));
        let stale_owner = TaskFlowFence::new(
            AgentId::parse(AGENT_ID).expect("agent id"),
            "different-owner",
            /*owner_epoch*/ 2,
            /*generation*/ 2,
            "different-fence",
        )
        .expect("different owner fence");
        assert!(matches!(
            reopened
                .complete_circuit_activation_v2(
                    "terminal-run",
                    exit.activation_id,
                    &stale_owner,
                    &receipt,
                    /*now_ms*/ 108,
                )
                .await,
            Err(TaskFlowError::StaleFence)
        ));
        assert!(matches!(
            reopened
                .complete_circuit_activation_v2(
                    "terminal-run",
                    exit.activation_id,
                    &owner,
                    &receipt,
                    /*now_ms*/ 20_000,
                )
                .await,
            Err(TaskFlowError::StaleFence)
        ));
        assert!(matches!(
            reopened
                .claim_next_circuit_activation_v2(
                    "terminal-run",
                    &owner,
                    /*now_ms*/ 109,
                    /*lease_duration_ms*/ 10_000,
                )
                .await,
            Err(TaskFlowError::Conflict(_))
        ));
        assert_eq!(
            reopened
                .circuit_run_v2("terminal-run")
                .await
                .expect("read run"),
            run_before
        );
        assert_eq!(
            reopened
                .circuit_activation_v2("terminal-run", exit.activation_id)
                .await
                .expect("read activation"),
            Some(committed.completed)
        );
        reopened.close().await;
    }
}
