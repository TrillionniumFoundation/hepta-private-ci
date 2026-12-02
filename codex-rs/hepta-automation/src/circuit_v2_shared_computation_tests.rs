//! Real SQLite transactions using the original per-activation owner fixture.

use super::*;
use pretty_assertions::assert_eq;

const SHARED_REQUEST: &[u8] = b"one exact numerical request bound to ordered heads";

async fn members(fixture: &Fixture) -> Vec<CircuitSharedComputationMemberV2> {
    let definition = fixture
        .store
        .circuit_definition_v2("compute", 2)
        .await
        .unwrap()
        .unwrap();
    let run = fixture.store.circuit_run_v2(RUN).await.unwrap().unwrap();
    fixture
        .store
        .start_circuit_run_v2(
            "peer-run",
            &definition,
            &fixture.activation.input_digest,
            &run.fleet_lease,
            /*now_ms*/ 101,
        )
        .await
        .unwrap();
    let second = fixture
        .store
        .claim_next_circuit_activation_v2(
            "peer-run",
            &fixture.fence,
            /*now_ms*/ 102,
            /*lease_duration_ms*/ 500,
        )
        .await
        .unwrap()
        .unwrap();
    [fixture.activation.clone(), second]
        .into_iter()
        .zip([RUN, "peer-run"])
        .map(|(activation, run_id)| CircuitSharedComputationMemberV2 {
            run_id: run_id.into(),
            activation_id: activation.activation_id,
            input_digest: activation.input_digest,
            fence: fixture.fence.clone(),
        })
        .collect()
}

async fn admit(
    store: &AutomationStore,
    members: &[CircuitSharedComputationMemberV2],
) -> Result<CircuitSharedComputationAdmissionV2, TaskFlowError> {
    store
        .admit_shared_circuit_computation_v2(
            &digest("group numerical profile"),
            SHARED_REQUEST,
            members,
            /*now_ms*/ 103,
        )
        .await
}

#[tokio::test]
async fn shared_race_grants_one_ticket_and_restart_cannot_rebind_order() {
    let mut fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let members = members(&fixture).await;
    let peer =
        AutomationStore::open_root(fixture.root.clone(), fixture.store.owner_agent_id().clone())
            .await
            .unwrap();
    let (a, b) = tokio::join!(admit(&fixture.store, &members), admit(&peer, &members));
    let (ticket, existing) = match (a.unwrap(), b.unwrap()) {
        (
            CircuitSharedComputationAdmissionV2::New(t),
            CircuitSharedComputationAdmissionV2::Existing(r),
        )
        | (
            CircuitSharedComputationAdmissionV2::Existing(r),
            CircuitSharedComputationAdmissionV2::New(t),
        ) => (t, r),
        _ => panic!("exactly one acknowledged group INSERT grants dispatch"),
    };
    assert_eq!(ticket.record(), &existing);
    assert_eq!(
        existing
            .members
            .iter()
            .map(|m| m.member.clone())
            .collect::<Vec<_>>(),
        members
    );
    let mut reordered = members.clone();
    reordered.reverse();
    assert!(matches!(
        admit(&fixture.store, &reordered).await,
        Err(TaskFlowError::Conflict(_))
    ));
    assert!(matches!(
        fixture
            .store
            .admit_shared_circuit_computation_v2(
                &existing.profile_digest,
                b"a different shared attempt",
                &members,
                /*now_ms*/ 104
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    peer.close().await;
    drop(ticket);
    fixture.reopen().await;
    let replay = fixture
        .store
        .admit_shared_circuit_computation_v2(
            &existing.profile_digest,
            SHARED_REQUEST,
            &members,
            /*now_ms*/ 2_000,
        )
        .await
        .unwrap();
    let CircuitSharedComputationAdmissionV2::Existing(replay) = replay else {
        panic!("cold pending readback must never mint a ticket");
    };
    assert_eq!(replay, existing);
    fixture.store.close().await;
}

#[tokio::test]
async fn bad_last_fence_or_preexisting_single_leaves_whole_group_unwritten() {
    let fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let members = members(&fixture).await;
    let mut wrong = members.clone();
    wrong[1].fence.generation += 1;
    assert!(matches!(
        admit(&fixture.store, &wrong).await,
        Err(TaskFlowError::StaleFence)
    ));
    let work = Sha256Digest::for_bytes(SHARED_REQUEST);
    assert_eq!(
        fixture
            .store
            .shared_circuit_computation_v2(&work)
            .await
            .unwrap(),
        None
    );
    for member in &members {
        assert_eq!(
            fixture
                .store
                .circuit_computation_v2(&member.run_id, member.activation_id)
                .await
                .unwrap(),
            None
        );
    }
    let CircuitComputationAdmissionV2::New(original) = fixture.admit().await else {
        panic!("original single admission");
    };
    assert!(matches!(
        admit(&fixture.store, &members).await,
        Err(TaskFlowError::Conflict(_))
    ));
    assert_eq!(
        fixture.read().await.unwrap().as_ref(),
        Some(original.record())
    );
    assert_eq!(
        fixture
            .store
            .circuit_computation_v2(&members[1].run_id, members[1].activation_id)
            .await
            .unwrap(),
        None
    );
    assert_eq!(
        fixture
            .store
            .shared_circuit_computation_v2(&work)
            .await
            .unwrap(),
        None
    );
    fixture.store.close().await;
}

#[tokio::test]
async fn original_ticket_retains_one_result_while_member_adoption_keeps_its_fence() {
    let mut fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
    let members = members(&fixture).await;
    let CircuitSharedComputationAdmissionV2::New(ticket) =
        admit(&fixture.store, &members).await.unwrap()
    else {
        panic!("original group admission");
    };
    let first = &ticket.record().members[0].computation;
    assert!(matches!(
        fixture
            .store
            .record_circuit_computation_result_v2(
                RUN,
                first.activation_id,
                &first.request_digest,
                b"pretend member result",
                /*now_ms*/ 104
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    let bytes = b"one shared Encoder owner entry; two marginal head outputs";
    let stored = fixture
        .store
        .record_shared_circuit_computation_result_v2(&ticket, bytes, /*now_ms*/ 113)
        .await
        .expect("retain original work after first lease expiry");
    assert_eq!(
        fixture
            .store
            .record_shared_circuit_computation_result_v2(&ticket, bytes, /*now_ms*/ 114)
            .await
            .unwrap(),
        stored
    );
    assert!(matches!(
        fixture
            .store
            .record_shared_circuit_computation_result_v2(
                &ticket,
                b"changed cost or output",
                /*now_ms*/ 114
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    assert_eq!(stored.response_bytes.as_deref(), Some(bytes.as_slice()));
    assert_eq!(
        stored
            .members
            .iter()
            .filter(|m| m.computation.response_bytes.as_deref() == Some(bytes.as_slice()))
            .count(),
        0,
        "members retain references, never another copy of the shared cost/result"
    );
    let mut adopted = completion(Some("finish"));
    adopted.receipt_digest = stored.response_digest.clone().unwrap();
    adopted.output_digest = stored.response_digest.clone().unwrap();
    assert!(matches!(
        fixture
            .store
            .complete_circuit_activation_v2(
                RUN,
                members[0].activation_id,
                &members[0].fence,
                &adopted,
                /*now_ms*/ 114
            )
            .await,
        Err(TaskFlowError::StaleFence)
    ));
    fixture
        .store
        .complete_circuit_activation_v2(
            "peer-run",
            members[1].activation_id,
            &members[1].fence,
            &adopted,
            /*now_ms*/ 114,
        )
        .await
        .expect("independent live member adoption");
    fixture.reopen().await;
    assert_eq!(
        fixture
            .store
            .shared_circuit_computation_v2(&stored.shared_work_digest)
            .await
            .unwrap(),
        Some(stored)
    );
    fixture.store.close().await;
}

#[tokio::test]
async fn split_result_or_corrupted_membership_fails_readback_and_owner_reopen() {
    for corruption in [
        "group response",
        "member response",
        "missing member",
        "reordered members",
    ] {
        let fixture = Fixture::new(/*lease_duration_ms*/ 10).await;
        let members = members(&fixture).await;
        let CircuitSharedComputationAdmissionV2::New(ticket) =
            admit(&fixture.store, &members).await.unwrap()
        else {
            panic!("group ticket");
        };
        let record = fixture
            .store
            .record_shared_circuit_computation_result_v2(
                &ticket,
                b"original complete response",
                /*now_ms*/ 104,
            )
            .await
            .unwrap();
        // Explicitly remove defensive triggers only in this fresh test database
        // to model damaged durable content. These are not supported owner APIs.
        let pool = fixture.store.taskflow_pool();
        let corrupted = b"different bytes with their own correct hash";
        match corruption {
            "group response" => {
                sqlx::query("DROP TRIGGER circuit_v2_shared_immutable")
                    .execute(pool)
                    .await
                    .unwrap();
                sqlx::query("UPDATE circuit_v2_shared_computations SET response_bytes = ?, response_digest = ?")
                    .bind(corrupted.as_slice()).bind(Sha256Digest::for_bytes(corrupted).as_str())
                    .execute(pool).await.unwrap();
            }
            "member response" => {
                sqlx::query("DROP TRIGGER circuit_v2_computations_immutable")
                    .execute(pool)
                    .await
                    .unwrap();
                sqlx::query("UPDATE circuit_v2_computations SET response_bytes = ?, response_digest = ? WHERE run_id = ?")
                    .bind(corrupted.as_slice()).bind(Sha256Digest::for_bytes(corrupted).as_str()).bind(RUN)
                    .execute(pool).await.unwrap();
            }
            "missing member" => {
                sqlx::query("DROP TRIGGER circuit_v2_shared_members_no_delete")
                    .execute(pool)
                    .await
                    .unwrap();
                sqlx::query("DELETE FROM circuit_v2_shared_members WHERE ordinal = 1")
                    .execute(pool)
                    .await
                    .unwrap();
            }
            "reordered members" => {
                sqlx::query("DROP TRIGGER circuit_v2_shared_members_immutable")
                    .execute(pool)
                    .await
                    .unwrap();
                for (from, to) in [(0, 31), (1, 0), (31, 1)] {
                    sqlx::query(
                        "UPDATE circuit_v2_shared_members SET ordinal = ? WHERE ordinal = ?",
                    )
                    .bind(to)
                    .bind(from)
                    .execute(pool)
                    .await
                    .unwrap();
                }
            }
            _ => unreachable!(),
        }
        assert!(
            fixture
                .store
                .shared_circuit_computation_v2(&record.shared_work_digest)
                .await
                .is_err(),
            "{corruption}"
        );
        fixture.store.close().await;
        assert!(
            AutomationStore::open_root(
                fixture.root.clone(),
                fixture.store.owner_agent_id().clone()
            )
            .await
            .is_err(),
            "recovery must reject {corruption} before use"
        );
    }
}
