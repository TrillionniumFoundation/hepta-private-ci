#![cfg(unix)]
use super::*;
use pretty_assertions::assert_eq;
#[path = "production_replay_grant_test_support.rs"]
mod support;
use support::Fixture;
use support::new_ticket;

#[tokio::test]
async fn signed_grant_survives_lost_response_and_owner_handoff_without_renewing_policy() {
    let mut fixture = Fixture::new(201).await;
    let capability = fixture.capability();
    let proposal = capability.propose(&fixture.request, 0).await.unwrap();
    let id = proposal.operation_id().unwrap();
    let ticket = new_ticket(capability.prepare(&proposal).await.unwrap());
    let signed = fixture.signed(ticket.binding(), "committed-once");
    let original = capability.dispatch(ticket, &signed).await.unwrap();
    let ReplayGrantReadbackV1::Committed { effect, .. } = &original else {
        panic!("actual target did not commit")
    };
    let live = fixture
        .store
        .read_shared_experience(
            &fixture.request.consumer,
            effect.policy_id(),
            &fixture.request.purpose,
        )
        .await
        .unwrap();
    // Drop the response/capability; recovery must obtain history from SQLite.
    drop(capability);
    fixture.handoff().await;
    let capability = fixture.capability();
    assert_eq!(capability.readback(&id).await.unwrap(), original);
    assert!(matches!(
        capability.prepare(&proposal).await.unwrap(),
        ReplayGrantPreparationV1::Existing(ReplayGrantReadbackV1::Committed { .. })
    ));
    assert_eq!(
        fixture
            .final_use
            .as_ref()
            .unwrap()
            .capacity()
            .unwrap()
            .used_nonces,
        1
    );
    fixture
        .store
        .revoke_shared_experience(&fixture.access, &live)
        .await
        .unwrap();
    assert!(
        fixture
            .store
            .revalidate_shared_experience(&live)
            .await
            .is_err()
    );
    assert_eq!(capability.readback(&id).await.unwrap(), original);
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM replay_grant_effect_v1")
        .fetch_one(&fixture.store.pool)
        .await
        .unwrap();
    assert_eq!(count, 1);
}

#[tokio::test]
async fn concurrent_first_prepare_has_one_ticket_and_pending_restart_never_redispatches() {
    let mut fixture = Fixture::new(202).await;
    let capability = fixture.capability();
    let proposal = capability.propose(&fixture.request, 0).await.unwrap();
    let (a, b) = tokio::join!(capability.prepare(&proposal), capability.prepare(&proposal));
    let outcomes = [a.unwrap(), b.unwrap()];
    assert_eq!(
        outcomes
            .iter()
            .filter(|v| matches!(v, ReplayGrantPreparationV1::New(_)))
            .count(),
        1
    );
    assert_eq!(
        outcomes
            .iter()
            .filter(|v| matches!(v, ReplayGrantPreparationV1::Existing(_)))
            .count(),
        1
    );
    // The new ticket/prepare ACK is lost before dispatch. No new ticket is
    // minted after restart, even though the journal still says Queued.
    drop(outcomes);
    drop(capability);
    fixture.restart_pending().await;
    let capability = fixture.capability();
    assert!(matches!(
        capability.prepare(&proposal).await.unwrap(),
        ReplayGrantPreparationV1::Existing(ReplayGrantReadbackV1::Unconfirmed {
            journal_state: LocalOutcomeState::Queued,
            ..
        })
    ));
    assert_eq!(
        fixture
            .final_use
            .as_ref()
            .unwrap()
            .capacity()
            .unwrap()
            .used_nonces,
        0
    );
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM shared_experience_use_events")
        .fetch_one(&fixture.store.pool)
        .await
        .unwrap();
    assert_eq!(count, 0);
}

#[tokio::test]
async fn consumed_nonce_with_failed_atomic_commit_stays_indeterminate_after_restart() {
    let mut fixture = Fixture::new(203).await;
    let capability = fixture.capability();
    let proposal = capability.propose(&fixture.request, 0).await.unwrap();
    let ticket = new_ticket(capability.prepare(&proposal).await.unwrap());
    let signed = fixture.signed(ticket.binding(), "entered-without-effect");
    // Exact transaction failure injection: the production target has entered
    // and consumed FinalUse, but policy+effect+journal must all roll back.
    sqlx::query("CREATE TRIGGER fixture_block_effect BEFORE INSERT ON replay_grant_effect_v1 BEGIN SELECT RAISE(ABORT,'fixture interrupted transaction'); END").execute(&fixture.store.pool).await.unwrap();
    let result = capability.dispatch(ticket, &signed).await.unwrap();
    assert!(matches!(
        result,
        ReplayGrantReadbackV1::Unconfirmed {
            journal_state: LocalOutcomeState::Indeterminate,
            ..
        }
    ));
    sqlx::query("DROP TRIGGER fixture_block_effect")
        .execute(&fixture.store.pool)
        .await
        .unwrap();
    let counts: (i64,i64) = sqlx::query_as("SELECT (SELECT COUNT(*) FROM replay_grant_effect_v1),(SELECT COUNT(*) FROM shared_experience_use_events)").fetch_one(&fixture.store.pool).await.unwrap();
    assert_eq!(counts, (0, 0));
    drop(capability);
    fixture.restart_pending().await;
    assert_eq!(
        fixture
            .capability()
            .readback(&proposal.operation_id().unwrap())
            .await
            .unwrap(),
        result
    );
    assert!(matches!(
        fixture.capability().prepare(&proposal).await.unwrap(),
        ReplayGrantPreparationV1::Existing(_)
    ));
    assert_eq!(
        fixture
            .final_use
            .as_ref()
            .unwrap()
            .capacity()
            .unwrap()
            .used_nonces,
        1
    );
}

#[tokio::test]
async fn forged_generic_success_with_old_policy_is_unconfirmed_and_cannot_create_effect() {
    let fixture = Fixture::new(204).await;
    let capability = fixture.capability();
    let proposal = capability.propose(&fixture.request, 0).await.unwrap();
    let policy = fixture
        .store
        .grant_shared_experience(&fixture.access, &fixture.request, 0)
        .await
        .unwrap();
    let id = proposal.operation_id().unwrap();
    let writer = fixture.writer.as_ref().unwrap();
    writer
        .prepare_operation(
            proposal.intent().unwrap(),
            PROFILE,
            serde_json::to_string(&proposal).unwrap(),
        )
        .await
        .unwrap();
    writer
        .apply(
            &id,
            format!(
                "{{\"policy_id\":\"{}\",\"committed\":true}}",
                policy.policy_id().as_str()
            ),
        )
        .await
        .unwrap();
    let expected = ReplayGrantReadbackV1::Unconfirmed {
        operation_id: id.clone(),
        journal_state: LocalOutcomeState::Committed,
    };
    assert_eq!(capability.readback(&id).await.unwrap(), expected);
    assert!(matches!(
        capability.prepare(&proposal).await.unwrap(),
        ReplayGrantPreparationV1::Existing(ReplayGrantReadbackV1::Unconfirmed { .. })
    ));
    assert_eq!(
        fixture
            .final_use
            .as_ref()
            .unwrap()
            .capacity()
            .unwrap()
            .used_nonces,
        0
    );
}

#[tokio::test]
async fn altered_proposal_and_wrong_signature_cannot_authorize_replay() {
    let fixture = Fixture::new(205).await;
    let capability = fixture.capability();
    let proposal = capability.propose(&fixture.request, 0).await.unwrap();
    for changed in ["owner", "content", "source_scope"] {
        let mut forged = proposal.clone();
        match changed {
            "owner" => forged.owner_agent_id = crate::cognitive_test_support::agent_id(250),
            "content" => forged.content_sha256 = Sha256Digest::for_bytes(b"different material"),
            "source_scope" => {
                forged.source_scope_kind = "workspace_private".into();
                forged.source_workspace_sha256 = Some(Sha256Digest::for_bytes(b"other workspace"));
            }
            _ => unreachable!(),
        }
        assert!(capability.prepare(&forged).await.is_err());
    }
    let ticket = new_ticket(capability.prepare(&proposal).await.unwrap());
    let mut signed = fixture.signed(ticket.binding(), "invalid-signature");
    signed.signature[0] ^= 1;
    assert!(capability.dispatch(ticket, &signed).await.is_err());
    assert!(matches!(
        capability
            .readback(&proposal.operation_id().unwrap())
            .await
            .unwrap(),
        ReplayGrantReadbackV1::Unconfirmed {
            journal_state: LocalOutcomeState::Rejected,
            ..
        }
    ));
    assert_eq!(
        fixture
            .final_use
            .as_ref()
            .unwrap()
            .capacity()
            .unwrap()
            .used_nonces,
        0
    );
}

#[tokio::test]
async fn ticket_from_another_actual_writer_never_reaches_target() {
    let owner = Fixture::new(206).await;
    let other = Fixture::new(207).await;
    let capability = owner.capability();
    let proposal = capability.propose(&owner.request, 0).await.unwrap();
    let ticket = new_ticket(capability.prepare(&proposal).await.unwrap());
    let signed = owner.signed(ticket.binding(), "wrong-writer");
    assert!(other.capability().dispatch(ticket, &signed).await.is_err());
    for fixture in [&owner, &other] {
        let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM replay_grant_effect_v1")
            .fetch_one(&fixture.store.pool)
            .await
            .unwrap();
        assert_eq!(count, 0);
        assert_eq!(
            fixture
                .final_use
                .as_ref()
                .unwrap()
                .capacity()
                .unwrap()
                .used_nonces,
            0
        );
    }
}

#[tokio::test]
async fn source_revision_drift_after_prepare_cannot_create_a_policy() {
    let fixture = Fixture::new(208).await;
    let capability = fixture.capability();
    let proposal = capability.propose(&fixture.request, 0).await.unwrap();
    let ticket = new_ticket(capability.prepare(&proposal).await.unwrap());
    let signed = fixture.signed(ticket.binding(), "changed-source");
    let memory = fixture
        .store
        .latest_memory(&fixture.access, &fixture.request.memory_id)
        .await
        .unwrap();
    fixture
        .store
        .correct_memory(
            &fixture.access,
            &fixture.request.memory_id,
            1,
            &crate::cognitive_test_support::memory_revision(
                memory.scope,
                "corrected fixture material",
                memory.citations[0].clone(),
            ),
        )
        .await
        .unwrap();
    assert!(matches!(
        capability.dispatch(ticket, &signed).await.unwrap(),
        ReplayGrantReadbackV1::Unconfirmed {
            journal_state: LocalOutcomeState::Indeterminate,
            ..
        }
    ));
    let counts: (i64,i64) = sqlx::query_as("SELECT (SELECT COUNT(*) FROM replay_grant_effect_v1),(SELECT COUNT(*) FROM shared_experience_use_events)").fetch_one(&fixture.store.pool).await.unwrap();
    assert_eq!(counts, (0, 0));
    assert!(matches!(
        capability.prepare(&proposal).await.unwrap(),
        ReplayGrantPreparationV1::Existing(_)
    ));
}

#[path = "production_replay_grant_cancellation_tests.rs"]
mod cancellation;
