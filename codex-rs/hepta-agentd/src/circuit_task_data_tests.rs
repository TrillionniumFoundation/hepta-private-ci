//! Actual AutomationStore admissions and retained task inputs. Authentication
//! and model receipts here are controlled fixtures, not serving qualification.

use std::fs::OpenOptions;

use codex_hepta_fleet::ResourceBudget;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdIdentity;
use crate::CircuitTaskDataSourceV1;
use crate::CircuitTaskNodeSourceV1;
use crate::CircuitTaskRunSourceV1;
use crate::RetainedCircuitTaskDataV1;

fn file(path: &std::path::Path) -> std::fs::File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(path)
        .expect("owned file")
}

fn identity(root: &std::path::Path) -> AgentdIdentity {
    let fleet = checked(HeptaFleetRoot::parse(root.join("fleet")));
    let agent_id = checked(AgentId::parse(scope("run-1").agent_id.as_str()));
    let layout = fleet.layout().agent(&agent_id);
    AgentdIdentity {
        agent_id,
        layout: layout.clone(),
        spawn_generation: 1,
        fleet_root: root.join("fleet"),
        workspace: root.to_path_buf(),
        resources: ResourceBudget::local_default(),
        home_root: layout.home_root().to_path_buf(),
        run_root: layout.run_root().to_path_buf(),
        control_socket: layout.agentd_control_socket().to_path_buf(),
        app_server_socket: layout.app_server_socket().to_path_buf(),
    }
}

fn record() -> RunStartRecordV1 {
    let id = |value| checked(StableId::new(value));
    RunStartRecordV1 {
        authentication: RunStartAuthenticationV1 {
            issuer_id: id("host-source"),
            key_epoch: 1,
            message_id: id("message"),
            sequence: 1,
            expires_at_ms: 1_010,
            scope_digest: d("auth-scope"),
            signed_body_digest: d("signed-body"),
            signature: [1; 64],
        },
        admission: RunStartAdmissionBindingV1 {
            profile_id: id("profile"),
            profile_revision: 1,
            profile_digest: d("profile"),
            supplied_source_digest: d("supplied"),
            intent_digest: d("intent"),
            admitted_source_digest: d("frontier"),
            observed_at_unix_micros: 10_000,
            deadline_unix_micros: 1_010_000,
            authority: AuthorityPosture::DENY_ALL,
        },
        disposition: RunStartObjectiveDispositionV1::Compiled,
        snapshot: RunStartSnapshotV1 {
            run_id: id("run-1"),
            objective_digest: d("objective"),
            hard_constraint_digest: d("hard"),
            preference_state_digest: d("preference"),
            model_tuple_digest: d("model"),
            prompt_registry_digest: d("prompt"),
            artifact_set_digest: d("artifacts"),
            authority_epoch: 1,
            generation: 2,
            fence_digest: d("fence"),
        },
        runtime_body_digest: d("runtime"),
        objective_semantic_bytes: b"objective".to_vec(),
        objective_function_v1_digest: d("objective-function"),
        objective_function_v1_bytes: b"{}".to_vec(),
    }
}

fn sources(
    bindings: &[CircuitCellBindingV1],
) -> (Vec<CircuitTaskRunSourceV1>, Vec<CircuitTaskNodeSourceV1>) {
    let record = record();
    let input = input("run-1");
    (
        vec![CircuitTaskRunSourceV1 {
            run_id: record.snapshot.run_id,
            issuer_id: record.authentication.issuer_id,
            authenticated_scope: record.authentication.scope_digest,
            principal_digest: input.scope.principal_digest,
            source_frontier: input.source_frontier,
            objective_digest: input.objective_digest,
            ndu_snapshot_digest: input.ndu_snapshot_digest,
            observation: input.observation,
            lease_duration_ms: 2_000,
        }],
        bindings
            .iter()
            .map(|binding| CircuitTaskNodeSourceV1 {
                program_id: binding.program_id.clone(),
                node_id: binding.node_id.clone(),
                cell: binding.cell.clone(),
                candidates: input.candidates.clone(),
                source: CircuitTaskDataSourceV1::Root,
            })
            .collect(),
    )
}

#[tokio::test]
async fn source_binding_withdrawal_and_acknowledged_rollback_fail_closed() {
    let (definition, bindings) = configuration();
    let (root, _driver, _request, _calls) = fixture(definition, bindings.clone()).await;
    let identity = identity(&checked(root.path().canonicalize()));
    let (runs, nodes) = sources(&bindings);
    let path = root.path().join("inputs");
    let witness = root.path().join("inputs-witness");
    let data = checked(RetainedCircuitTaskDataV1::open(
        identity.clone(),
        file(&path),
        file(&witness),
        runs.clone(),
        nodes.clone(),
        time,
    ));
    let mut wrong = record();
    wrong.authentication.scope_digest = d("other scope");
    assert!(data.bind_run_start(&identity, &wrong).is_err());
    wrong = record();
    wrong.admission.admitted_source_digest = d("other source");
    assert!(data.bind_run_start(&identity, &wrong).is_err());
    let before_withdrawal = std::fs::read(&path).expect("acknowledged earlier prefix");
    checked(data.withdraw_source(&record().snapshot.run_id));
    assert!(data.bind_run_start(&identity, &record()).is_err());
    drop(data);
    let cold = checked(RetainedCircuitTaskDataV1::open(
        identity.clone(),
        file(&path),
        file(&witness),
        runs.clone(),
        nodes.clone(),
        time,
    ));
    assert!(cold.bind_run_start(&identity, &record()).is_err());
    drop(cold);
    std::fs::write(&path, &before_withdrawal).expect("isolated rollback, witness unchanged");
    assert!(matches!(
        RetainedCircuitTaskDataV1::open(identity, file(&path), file(&witness), runs, nodes, time),
        Err(Error::ReconciliationRequired)
    ));
    assert_eq!(
        std::fs::read(&path).expect("rolled-back bytes retained"),
        before_withdrawal
    );
}

#[tokio::test]
async fn missing_readback_is_never_recreated_from_a_fresh_clock() {
    let (definition, bindings) = configuration();
    let (root, mut driver, _request, calls) = fixture(definition, bindings.clone()).await;
    let identity = identity(&checked(root.path().canonicalize()));
    let (runs, nodes) = sources(&bindings);
    driver.fence.generation = identity.spawn_generation + 1;
    let mut data = checked(RetainedCircuitTaskDataV1::open(
        identity.clone(),
        file(&root.path().join("inputs")),
        file(&root.path().join("witness")),
        runs,
        nodes,
        || panic!("no reconstruction on readback"),
    ));
    let request = checked(data.bind_run_start(&identity, &record()));
    let (admission, _) = claim_without_delivery(&mut driver, &request).await;
    assert!(matches!(
        data.resolve(
            &request,
            admission.dispatch(),
            &BTreeMap::new(),
            CircuitTaskInputModeV1::Readback
        ),
        Err(Error::ReconciliationRequired)
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

