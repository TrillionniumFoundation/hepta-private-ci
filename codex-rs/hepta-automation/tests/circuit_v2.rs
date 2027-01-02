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

#[path = "circuit_v2/recovery_boundary_tests.rs"]
mod recovery_boundary_tests;
#[path = "circuit_v2/recovery_replay_tests.rs"]
mod recovery_replay_tests;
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
        /*version*/ 2,
        /*predecessor_digest*/ None,
        /*compatibility_source_digest*/ None,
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
        /*max_rounds*/ 4,
        /*max_activations*/ 32,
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
        /*owner_epoch*/ 1,
        /*generation*/ 1,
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

fn terminal_definition(role: CircuitNodeRoleV2) -> Result<CircuitDefinitionV2, TaskFlowError> {
    CircuitDefinitionV2::new(
        "terminal-replay-circuit",
        /*version*/ 1,
        /*predecessor_digest*/ None,
        /*compatibility_source_digest*/ None,
        "exit",
        vec![CircuitNodeV2::new("exit", role)],
        Vec::new(),
        Vec::new(),
        digest("terminal-route-policy"),
        digest("terminal-parameter-bundle"),
        digest("terminal-resource-profile"),
        /*max_rounds*/ 1,
        /*max_activations*/ 1,
    )
}

#[tokio::test]
async fn circuit_v2_terminal_completion_replays_after_reopen_without_mutation() {
    for role in [
        CircuitNodeRoleV2::ExitSuccess,
        CircuitNodeRoleV2::ExitFailure,
        CircuitNodeRoleV2::ExitAbstain,
        CircuitNodeRoleV2::ExitCancel,
    ] {
        for lease_duration_ms in [10, 200_000] {
            let fixture = Fixture::new();
            let store = AutomationStore::open(&fixture.layout)
                .await
                .expect("automation store");
            let definition = terminal_definition(role).expect("terminal definition");
            let lease = fleet_lease(&definition);
            let owner = fence();
            store
                .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
                .await
                .expect("register terminal definition");
            store
                .start_circuit_run_v2(
                    "terminal-run",
                    &definition,
                    &digest("input"),
                    &lease,
                    /*now_ms*/ 101,
                )
                .await
                .expect("start terminal run");
            let activation = store
                .claim_next_circuit_activation_v2(
                    "terminal-run",
                    &owner,
                    /*now_ms*/ 102,
                    lease_duration_ms,
                )
                .await
                .expect("claim terminal activation")
                .expect("terminal activation");
            let evidence = completion(
                "terminal-completion",
                /*selected*/ None,
                role,
                &definition.route_policy_digest,
            );
            let original = store
                .complete_circuit_activation_v2(
                    "terminal-run",
                    activation.activation_id,
                    &owner,
                    &evidence,
                    /*now_ms*/ 103,
                )
                .await
                .expect("persist terminal completion");
            let persisted_run = store
                .circuit_run_v2("terminal-run")
                .await
                .expect("read run");
            store.close().await;
            let reopened = AutomationStore::open(&fixture.layout)
                .await
                .expect("reopen terminal run");

            let mut replay_times = [0, 103, 104, 102 + lease_duration_ms, lease.expires_at_ms];
            replay_times.sort();
            for now_ms in replay_times {
                let replay = reopened
                    .complete_circuit_activation_v2(
                        "terminal-run",
                        activation.activation_id,
                        &owner,
                        &evidence,
                        now_ms,
                    )
                    .await
                    .expect("read back exact completion without extending authority");
                assert_eq!(replay, original);
            }

            let mut conflicting = evidence.clone();
            conflicting.output_digest = digest("different-output");
            assert!(matches!(
                reopened
                    .complete_circuit_activation_v2(
                        "terminal-run",
                        activation.activation_id,
                        &owner,
                        &conflicting,
                        lease.expires_at_ms,
                    )
                    .await,
                Err(TaskFlowError::Conflict(_))
            ));
            let mut foreign_owners = [
                owner.clone(),
                owner.clone(),
                owner.clone(),
                owner.clone(),
                owner.clone(),
            ];
            foreign_owners[0].owner_id = "different-owner".to_string();
            foreign_owners[1].owner_epoch += 1;
            foreign_owners[2].generation += 1;
            foreign_owners[3].fencing_token = "different-owner-token".to_string();
            foreign_owners[4].owner_agent_id =
                AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c53").expect("other agent id");
            for foreign_owner in foreign_owners {
                assert!(matches!(
                    reopened
                        .complete_circuit_activation_v2(
                            "terminal-run",
                            activation.activation_id,
                            &foreign_owner,
                            &evidence,
                            lease.expires_at_ms,
                        )
                        .await,
                    Err(TaskFlowError::StaleFence)
                ));
            }
            assert_eq!(
                reopened
                    .circuit_run_v2("terminal-run")
                    .await
                    .expect("run after retries"),
                persisted_run,
            );
            assert_eq!(
                reopened
                    .circuit_activation_v2("terminal-run", activation.activation_id)
                    .await
                    .expect("activation after retries"),
                Some(original.completed),
            );
            assert_eq!(
                reopened
                    .circuit_activation_v2("terminal-run", /*activation_id*/ 2)
                    .await
                    .expect("no successor"),
                None,
            );
            reopened.close().await;
        }
    }
}

#[tokio::test]
async fn circuit_v2_expired_authority_cannot_record_a_new_completion() {
    for lease_duration_ms in [10, 200_000] {
        let fixture = Fixture::new();
        let store = AutomationStore::open(&fixture.layout)
            .await
            .expect("automation store");
        let definition =
            terminal_definition(CircuitNodeRoleV2::ExitSuccess).expect("terminal definition");
        let lease = fleet_lease(&definition);
        let owner = fence();
        store
            .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
            .await
            .expect("register");
        store
            .start_circuit_run_v2(
                "expired-run",
                &definition,
                &digest("input"),
                &lease,
                /*now_ms*/ 101,
            )
            .await
            .expect("start run");
        let activation = store
            .claim_next_circuit_activation_v2(
                "expired-run",
                &owner,
                /*now_ms*/ 102,
                lease_duration_ms,
            )
            .await
            .expect("claim")
            .expect("activation");
        let persisted_run = store.circuit_run_v2("expired-run").await.expect("read run");
        assert_eq!(
            persisted_run
                .as_ref()
                .expect("persisted run")
                .lease_expires_at_ms,
            Some((102 + lease_duration_ms).min(lease.expires_at_ms)),
        );
        let evidence = completion(
            "expired-completion",
            /*selected*/ None,
            CircuitNodeRoleV2::ExitSuccess,
            &definition.route_policy_digest,
        );
        let now_ms = (102 + lease_duration_ms).min(lease.expires_at_ms);
        let result = store
            .complete_circuit_activation_v2(
                "expired-run",
                activation.activation_id,
                &owner,
                &evidence,
                now_ms,
            )
            .await;
        assert!(matches!(result, Err(TaskFlowError::StaleFence)));
        assert_eq!(
            store
                .circuit_run_v2("expired-run")
                .await
                .expect("unchanged run"),
            persisted_run,
        );
        assert_eq!(
            store
                .circuit_activation_v2("expired-run", activation.activation_id)
                .await
                .expect("unchanged activation"),
            Some(activation),
        );
        store.close().await;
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
        .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
        .await
        .expect("register V2");
    let initial_signal = digest("initial-signal");
    let lease = fleet_lease(&definition);
    let original = store
        .start_circuit_run_v2(
            "circuit-run-1",
            &definition,
            &initial_signal,
            &lease,
            /*now_ms*/ 101,
        )
        .await
        .expect("start V2 run");
    let replay = store
        .start_circuit_run_v2(
            "circuit-run-1",
            &definition,
            &initial_signal,
            &lease,
            /*now_ms*/ 101,
        )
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
                /*now_ms*/ 101,
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    let owner = fence();

    let observe = store
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 102,
            /*lease_duration_ms*/ 10_000,
        )
        .await
        .expect("claim observe")
        .expect("observe activation");
    assert_eq!(observe.node_id, "observe");
    let observe_completion = completion(
        "observe-complete",
        Some("e-observe-decide"),
        CircuitNodeRoleV2::Observe,
        &definition.route_policy_digest,
    );
    let observed = store
        .complete_circuit_activation_v2(
            "circuit-run-1",
            observe.activation_id,
            &owner,
            &observe_completion,
            /*now_ms*/ 103,
        )
        .await
        .expect("complete observe");
    let run_after_observe = store
        .circuit_run_v2("circuit-run-1")
        .await
        .expect("read run");
    let repeated = store
        .complete_circuit_activation_v2(
            "circuit-run-1",
            observe.activation_id,
            &owner,
            &observe_completion,
            /*now_ms*/ 104,
        )
        .await
        .expect("replay nonterminal completion");
    assert_eq!(repeated.completed, observed.completed);
    assert_eq!(repeated.next_activation, None);
    assert_eq!(repeated.run_state, CircuitRunStateV2::Running);
    assert_eq!(
        store
            .circuit_run_v2("circuit-run-1")
            .await
            .expect("unchanged run"),
        run_after_observe,
    );
    assert_eq!(
        store
            .circuit_activation_v2("circuit-run-1", /*activation_id*/ 2)
            .await
            .expect("same successor"),
        observed.next_activation,
    );
    assert_eq!(
        store
            .circuit_activation_v2("circuit-run-1", /*activation_id*/ 3)
            .await
            .expect("no duplicate successor"),
        None,
    );

    let decide = store
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 104,
            /*lease_duration_ms*/ 10_000,
        )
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
            /*now_ms*/ 105,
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
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 106,
            /*lease_duration_ms*/ 10_000,
        )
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
            /*now_ms*/ 107,
        )
        .await
        .expect("complete guard");

    let child = store
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 108,
            /*lease_duration_ms*/ 10_000,
        )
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
            /*now_ms*/ 109,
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
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 110,
            /*lease_duration_ms*/ 10_000,
        )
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
            /*now_ms*/ 111,
        )
        .await
        .expect("effect advances only with a referenced TaskFlow step receipt");

    let wait = reopened
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 112,
            /*lease_duration_ms*/ 10_000,
        )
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
            /*now_ms*/ 113,
        )
        .await
        .expect("complete wait");

    let join = reopened
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 114,
            /*lease_duration_ms*/ 10_000,
        )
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
            /*now_ms*/ 115,
        )
        .await
        .expect("complete join");

    let exit = reopened
        .claim_next_circuit_activation_v2(
            "circuit-run-1",
            &owner,
            /*now_ms*/ 116,
            /*lease_duration_ms*/ 10_000,
        )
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
                /*selected*/ None,
                CircuitNodeRoleV2::ExitSuccess,
                &definition.route_policy_digest,
            ),
            /*now_ms*/ 117,
        )
        .await
        .expect("complete exit");
    assert_eq!(terminal.run_state, CircuitRunStateV2::Succeeded);
    let terminal_run = reopened
        .circuit_run_v2("circuit-run-1")
        .await
        .expect("terminal run");
    let completed_decide = reopened
        .circuit_activation_v2("circuit-run-1", /*activation_id*/ 2)
        .await
        .expect("completed successor");
    let repeated_observe = reopened
        .complete_circuit_activation_v2(
            "circuit-run-1",
            observe.activation_id,
            &owner,
            &observe_completion,
            lease.expires_at_ms,
        )
        .await
        .expect("replay earlier completion after run terminates");
    assert_eq!(repeated_observe.completed, observed.completed);
    assert_eq!(repeated_observe.next_activation, None);
    assert_eq!(repeated_observe.run_state, CircuitRunStateV2::Succeeded);
    assert_eq!(
        reopened
            .circuit_run_v2("circuit-run-1")
            .await
            .expect("unchanged terminal run"),
        terminal_run,
    );
    assert_eq!(
        reopened
            .circuit_activation_v2("circuit-run-1", /*activation_id*/ 2)
            .await
            .expect("unchanged successor"),
        completed_decide,
    );
    assert_eq!(
        reopened
            .circuit_activation_v2("circuit-run-1", /*activation_id*/ 9)
            .await
            .expect("no extra activation"),
        None,
    );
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
