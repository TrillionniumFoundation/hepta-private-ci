use pretty_assertions::assert_eq;

use super::*;
use crate::CircuitActivationCompletionV2;
use crate::CircuitActivationV2;
use crate::CircuitDefinitionV2;
use crate::CircuitEdgeV2;
use crate::CircuitFleetLeaseRefV1;
use crate::CircuitNodeRoleV2;
use crate::CircuitNodeV2;
use crate::CircuitPortV2;

const RUN: &str = "computation-run";
const REQUEST: &[u8] = b"complete bounded request\x00including opaque bytes";

#[path = "circuit_v2_shared_computation_tests.rs"]
mod shared_tests;

struct Fixture {
    _home: tempfile::TempDir,
    root: std::path::PathBuf,
    store: AutomationStore,
    activation: CircuitActivationV2,
    fence: TaskFlowFence,
    profile: Sha256Digest,
}

fn digest(label: &str) -> Sha256Digest {
    Sha256Digest::for_bytes(label.as_bytes())
}

impl Fixture {
    async fn new(lease_duration_ms: u64) -> Self {
        let home = tempfile::tempdir().expect("owner root");
        let root = home.path().canonicalize().expect("absolute owner root");
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c52").expect("owner");
        let store = AutomationStore::open_root(root.clone(), owner.clone())
            .await
            .expect("owner store");
        let schema = digest("signal schema");
        let definition = CircuitDefinitionV2::new(
            "compute",
            /*version*/ 2,
            /*predecessor_digest*/ None,
            /*compatibility_source_digest*/ None,
            "observe",
            vec![
                CircuitNodeV2::new("observe", CircuitNodeRoleV2::Observe).with_ports(
                    vec![],
                    vec![CircuitPortV2::new("out", schema.clone()).expect("port")],
                ),
                CircuitNodeV2::new("exit", CircuitNodeRoleV2::ExitSuccess).with_ports(
                    vec![CircuitPortV2::new("in", schema).expect("port")],
                    vec![],
                ),
            ],
            vec![CircuitEdgeV2::new("finish", "observe", "out", "exit", "in")],
            vec![],
            digest("routes"),
            digest("parameters"),
            digest("resources"),
            /*max_rounds*/ 1,
            /*max_activations*/ 2,
        )
        .expect("definition");
        store
            .register_circuit_definition_v2(&definition, /*now_ms*/ 100)
            .await
            .expect("definition row");
        let fleet = CircuitFleetLeaseRefV1 {
            allocation_id: "allocation".into(),
            host_id: "host".into(),
            host_generation: 1,
            authority_epoch: 1,
            lease_generation: 1,
            expires_at_ms: 1_000,
            semantic_digest: digest("semantic"),
            verified_use_witness_digest: digest("witness"),
            resource_profile_digest: definition.resource_profile_digest.clone(),
            remaining_projection_digest: digest("remaining"),
        };
        store
            .start_circuit_run_v2(
                RUN,
                &definition,
                &digest("input"),
                &fleet,
                /*now_ms*/ 101,
            )
            .await
            .expect("run");
        let fence = TaskFlowFence::new(
            owner, "owner", /*owner_epoch*/ 1, /*generation*/ 1, "token",
        )
        .expect("fence");
        let activation = store
            .claim_next_circuit_activation_v2(RUN, &fence, /*now_ms*/ 102, lease_duration_ms)
            .await
            .expect("claim")
            .expect("activation");
        Self {
            _home: home,
            root,
            store,
            activation,
            fence,
            profile: digest("fixed model profile"),
        }
    }

    async fn admit(&self) -> CircuitComputationAdmissionV2 {
        self.admit_at(REQUEST, /*now_ms*/ 103)
            .await
            .expect("admission")
    }

    async fn admit_at(
        &self,
        bytes: &[u8],
        now_ms: u64,
    ) -> Result<CircuitComputationAdmissionV2, TaskFlowError> {
        self.store
            .admit_circuit_computation_v2(
                RUN,
                self.activation.activation_id,
                &self.activation.input_digest,
                &self.profile,
                bytes,
                &self.fence,
                now_ms,
            )
            .await
    }

    async fn response(
        &self,
        request: &Sha256Digest,
        bytes: &[u8],
        now_ms: u64,
    ) -> Result<CircuitComputationRecordV2, TaskFlowError> {
        self.store
            .record_circuit_computation_result_v2(
                RUN,
                self.activation.activation_id,
                request,
                bytes,
                now_ms,
            )
            .await
    }

    async fn read(&self) -> Result<Option<CircuitComputationRecordV2>, TaskFlowError> {
        self.store
            .circuit_computation_v2(RUN, self.activation.activation_id)
            .await
    }

    async fn reopen(&mut self) {
        self.store.close().await;
        self.store =
            AutomationStore::open_root(self.root.clone(), self.store.owner_agent_id().clone())
                .await
                .expect("reopened owner");
    }
}

fn completion(edge: Option<&str>) -> CircuitActivationCompletionV2 {
    CircuitActivationCompletionV2 {
        completion_id: format!("complete-{edge:?}"),
        output_digest: digest("output"),
        receipt_digest: digest("receipt"),
        selected_edge_id: edge.map(str::to_owned),
        decision_receipt: None,
        join_receipts: vec![],
        child_run_id: None,
        effect_step_id: None,
    }
}

#[tokio::test]
async fn concurrent_sqlite_owners_grant_exactly_one_new_ticket() {
    let fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let peer =
        AutomationStore::open_root(fixture.root.clone(), fixture.store.owner_agent_id().clone())
            .await
            .expect("independent SQLite owner connection");
    let (first, second) = tokio::join!(
        fixture.admit(),
        peer.admit_circuit_computation_v2(
            RUN,
            fixture.activation.activation_id,
            &fixture.activation.input_digest,
            &fixture.profile,
            REQUEST,
            &fixture.fence,
            /*now_ms*/ 103,
        )
    );
    let second = second.expect("concurrent admission");
    let (ticket, existing) = match (first, second) {
        (
            CircuitComputationAdmissionV2::New(ticket),
            CircuitComputationAdmissionV2::Existing(record),
        )
        | (
            CircuitComputationAdmissionV2::Existing(record),
            CircuitComputationAdmissionV2::New(ticket),
        ) => (ticket, record),
        _ => panic!("exactly one acknowledged insert may grant a dispatch ticket"),
    };
    assert_eq!(ticket.record(), &existing);
    assert_eq!(existing.request_bytes, REQUEST);
    assert_eq!(existing.response_bytes, None);
    peer.close().await;
    fixture.store.close().await;
}

#[tokio::test]
async fn reopened_pending_record_is_readback_only_and_rebinding_conflicts() {
    let mut fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let CircuitComputationAdmissionV2::New(ticket) = fixture.admit().await else {
        panic!("first admission")
    };
    let expected = ticket.record().clone();
    drop(ticket);
    fixture.reopen().await;
    assert_eq!(fixture.read().await.expect("read"), Some(expected.clone()));
    let replay = fixture
        .admit_at(REQUEST, /*now_ms*/ 2_000)
        .await
        .expect("expired leases do not erase original readback");
    let CircuitComputationAdmissionV2::Existing(existing) = replay else {
        panic!("pending must never redispatch")
    };
    assert_eq!(existing, expected);
    for (input, profile, bytes) in [
        (digest("wrong input"), fixture.profile.clone(), REQUEST),
        (
            fixture.activation.input_digest.clone(),
            digest("wrong profile"),
            REQUEST,
        ),
        (
            fixture.activation.input_digest.clone(),
            fixture.profile.clone(),
            b"different request".as_slice(),
        ),
    ] {
        assert!(matches!(
            fixture
                .store
                .admit_circuit_computation_v2(
                    RUN,
                    fixture.activation.activation_id,
                    &input,
                    &profile,
                    bytes,
                    &fixture.fence,
                    /*now_ms*/ 2_000
                )
                .await,
            Err(TaskFlowError::Conflict(_))
        ));
    }
    fixture.store.close().await;
}

#[tokio::test]
async fn late_response_survives_takeover_and_terminal_run_but_cannot_change_identity() {
    let mut fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let CircuitComputationAdmissionV2::New(ticket) = fixture.admit().await else {
        panic!("first admission")
    };
    let request = ticket.record().request_digest.clone();
    assert!(matches!(
        fixture
            .response(&digest("wrong request"), b"response", /*now_ms*/ 104)
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    // Other owner lifecycle work is independent of retaining the original bytes.
    let advanced = fixture
        .store
        .complete_circuit_activation_v2(
            RUN,
            fixture.activation.activation_id,
            &fixture.fence,
            &completion(Some("finish")),
            /*now_ms*/ 104,
        )
        .await
        .expect("advance");
    let ready = advanced.next_activation.expect("ready exit");
    assert!(matches!(
        fixture
            .store
            .admit_circuit_computation_v2(
                RUN,
                ready.activation_id,
                &ready.input_digest,
                &fixture.profile,
                REQUEST,
                &fixture.fence,
                /*now_ms*/ 105
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    let successor = TaskFlowFence::new(
        fixture.store.owner_agent_id().clone(),
        "successor",
        /*owner_epoch*/ 2,
        /*generation*/ 2,
        "successor-token",
    )
    .expect("successor fence");
    let exit = fixture
        .store
        .claim_next_circuit_activation_v2(
            RUN, &successor, /*now_ms*/ 113, /*lease_duration_ms*/ 10,
        )
        .await
        .expect("takeover")
        .expect("exit");
    fixture
        .store
        .complete_circuit_activation_v2(
            RUN,
            exit.activation_id,
            &successor,
            &completion(/*edge*/ None),
            /*now_ms*/ 114,
        )
        .await
        .expect("terminal run");
    let before = fixture.store.circuit_run_v2(RUN).await.expect("run");
    let stored = fixture
        .response(
            &request,
            b"response\x00with exact bytes",
            /*now_ms*/ 2_000,
        )
        .await
        .expect("late original result");
    assert_eq!(
        fixture
            .store
            .circuit_run_v2(RUN)
            .await
            .expect("unchanged run"),
        before
    );
    assert_eq!(
        fixture
            .response(
                &request,
                b"response\x00with exact bytes",
                /*now_ms*/ 2_001
            )
            .await
            .expect("idempotent result"),
        stored
    );
    assert!(matches!(
        fixture
            .response(&request, b"different response", /*now_ms*/ 2_002)
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    fixture.reopen().await;
    assert_eq!(fixture.read().await.expect("durable result"), Some(stored));
    fixture.store.close().await;
}

#[tokio::test]
async fn first_admission_enforces_claim_fence_fleet_time_and_byte_bounds() {
    let fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let wrong = TaskFlowFence::new(
        fixture.store.owner_agent_id().clone(),
        "other",
        /*owner_epoch*/ 2,
        /*generation*/ 2,
        "other-token",
    )
    .expect("different fence");
    for (fence, now) in [(&wrong, 103), (&fixture.fence, 112)] {
        assert!(matches!(
            fixture
                .store
                .admit_circuit_computation_v2(
                    RUN,
                    fixture.activation.activation_id,
                    &fixture.activation.input_digest,
                    &fixture.profile,
                    REQUEST,
                    fence,
                    now
                )
                .await,
            Err(TaskFlowError::StaleFence)
        ));
    }
    assert!(matches!(
        fixture.admit_at(REQUEST, /*now_ms*/ 101).await,
        Err(TaskFlowError::Conflict(_))
    ));
    for bytes in [Vec::new(), vec![7; MAX_CIRCUIT_COMPUTATION_BYTES_V2 + 1]] {
        assert!(matches!(
            fixture.admit_at(&bytes, /*now_ms*/ 103).await,
            Err(TaskFlowError::Invalid(_))
        ));
    }
    assert_eq!(fixture.read().await.expect("not admitted"), None);
    let maximum = vec![8; MAX_CIRCUIT_COMPUTATION_BYTES_V2];
    let admission = fixture
        .admit_at(&maximum, /*now_ms*/ 103)
        .await
        .expect("inclusive request bound");
    let CircuitComputationAdmissionV2::New(ticket) = admission else {
        panic!("first admission")
    };
    for bytes in [Vec::new(), vec![9; MAX_CIRCUIT_COMPUTATION_BYTES_V2 + 1]] {
        assert!(matches!(
            fixture
                .response(&ticket.record().request_digest, &bytes, /*now_ms*/ 104)
                .await,
            Err(TaskFlowError::Invalid(_))
        ));
    }
    let result = fixture
        .response(
            &ticket.record().request_digest,
            &maximum,
            /*now_ms*/ 104,
        )
        .await
        .expect("inclusive response bound");
    assert_eq!(result.request_bytes, maximum);
    assert_eq!(result.response_bytes, Some(maximum));
    fixture.store.close().await;
    let fleet_expired = Fixture::new(/*lease_duration_ms*/ 2_000).await;
    assert!(matches!(
        fleet_expired.admit_at(REQUEST, /*now_ms*/ 1_000).await,
        Err(TaskFlowError::Invalid(_))
    ));
    fleet_expired.store.close().await;

    // Defend against historically inconsistent rows without requiring the
    // current claim API to create one. Isolate each chronology invariant.
    for statement in [
        "UPDATE circuit_v2_runs SET created_at_ms = 104 WHERE owner_agent_id = ? AND run_id = ?",
        "UPDATE circuit_v2_activations SET created_at_ms = 104 WHERE owner_agent_id = ? AND run_id = ?",
    ] {
        let inconsistent = Fixture::new(/*lease_duration_ms*/ 10).await;
        sqlx::query(statement)
            .bind(inconsistent.store.owner_agent_id().as_str())
            .bind(RUN)
            .execute(inconsistent.store.taskflow_pool())
            .await
            .expect("isolated historical clock inconsistency");
        assert!(matches!(
            inconsistent.admit_at(REQUEST, /*now_ms*/ 103).await,
            Err(TaskFlowError::Conflict(_))
        ));
        inconsistent.store.close().await;
    }
}

#[tokio::test]
async fn readback_only_takeover_cannot_admit_a_missing_computation() {
    let fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    // Exact persisted footprint of expired-lease reconciliation: only the run
    // changes; the original activation remains claimed at its original time.
    sqlx::query(
        "UPDATE circuit_v2_runs SET owner_id='reconciler', owner_epoch=2,
        generation=2, fencing_token='reconciled', lease_expires_at_ms=123, updated_at_ms=113",
    )
    .execute(fixture.store.taskflow_pool())
    .await
    .expect("reconciliation cut");
    let fence = TaskFlowFence::new(
        fixture.store.owner_agent_id().clone(),
        "reconciler",
        /*owner_epoch*/ 2,
        /*generation*/ 2,
        "reconciled",
    )
    .expect("current reconciliation fence");
    assert!(matches!(
        fixture
            .store
            .admit_circuit_computation_v2(
                RUN,
                fixture.activation.activation_id,
                &fixture.activation.input_digest,
                &fixture.profile,
                REQUEST,
                &fence,
                /*now_ms*/ 114
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    assert_eq!(
        fixture
            .read()
            .await
            .expect("still missing, not new dispatch"),
        None
    );
    fixture.store.close().await;
}

#[tokio::test]
async fn sqlite_constraints_preserve_admission_and_readback_detects_hash_corruption() {
    let fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let CircuitComputationAdmissionV2::New(ticket) = fixture.admit().await else {
        panic!("first admission")
    };
    for statement in [
        "DELETE FROM circuit_v2_computations",
        "INSERT OR REPLACE INTO circuit_v2_computations SELECT * FROM circuit_v2_computations",
        "UPDATE circuit_v2_computations SET request_bytes = x'01'",
        "UPDATE circuit_v2_computations SET response_bytes = x'01'",
    ] {
        assert!(
            sqlx::query(statement)
                .execute(fixture.store.taskflow_pool())
                .await
                .is_err()
        );
    }
    assert_eq!(
        fixture.read().await.expect("unchanged"),
        Some(ticket.record().clone())
    );
    // Explicit owner-local disk fault injection; not a production recovery path.
    sqlx::query("DROP TRIGGER circuit_v2_computations_immutable")
        .execute(fixture.store.taskflow_pool())
        .await
        .expect("fault setup");
    sqlx::query("UPDATE circuit_v2_computations SET request_digest = ?")
        .bind(digest("corrupt bytes").as_str())
        .execute(fixture.store.taskflow_pool())
        .await
        .expect("fault injection");
    assert!(matches!(
        fixture.read().await,
        Err(TaskFlowError::Corrupt(_))
    ));
    fixture.store.close().await;
}
