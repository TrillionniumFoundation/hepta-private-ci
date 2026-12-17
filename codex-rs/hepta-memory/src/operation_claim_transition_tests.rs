//! Execute the complete frozen claim module and current consumer against separate
//! real migrated SQLite stores. No external effect or authoritative database is shared.

use super::ClaimState;
use super::DurableDispatchClaim;
use crate::CognitiveStore;
use crate::LocalLeaseOutboxError;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

mod original {
    include!("../../../hia/tests/fixtures/memory_claim_transition_original.rs");

    pub(super) async fn invalid_target(
        store: &CognitiveStore,
        claim: &DurableDispatchClaim,
        now: u64,
        renewed: bool,
    ) -> Result<DurableDispatchClaim, LocalLeaseOutboxError> {
        transition_claim(
            store,
            claim,
            now,
            if renewed {
                ClaimState::Renewed
            } else {
                ClaimState::Claimed
            },
        )
        .await
    }
}

#[derive(Clone)]
struct Head {
    sequence: i64,
    attempt: i64,
    generation: i64,
    fence: String,
    state: &'static str,
    expiry: i64,
    eligible: i64,
}

#[derive(Clone)]
struct Case {
    action: u8,
    head: Option<Head>,
    ledger: bool,
    foreign_owner: bool,
    lease_generation: i64,
    lease_fence: String,
    lease_state: &'static str,
    request: DurableDispatchClaim,
    now: u64,
    duration: u64,
}

impl Case {
    fn new(action: u8) -> Self {
        Self {
            action,
            head: Some(Head {
                sequence: 1,
                attempt: 1,
                generation: 7,
                fence: "fence-a".to_string(),
                state: "claimed",
                expiry: 1000,
                eligible: 1200,
            }),
            ledger: true,
            foreign_owner: false,
            lease_generation: 7,
            lease_fence: "fence-a".to_string(),
            lease_state: "active",
            request: DurableDispatchClaim {
                operation_id: String::new(),
                claim_sequence: 99,
                attempt: 1,
                owner_generation: 7,
                fencing_token: "fence-a".to_string(),
                lease_expires_at_unix_ms: 456,
                next_eligible_at_unix_ms: 789,
                claim_sha256: Sha256Digest::for_bytes(b"head-a"),
            },
            now: 900,
            duration: 200,
        }
    }
}

type Observation = Result<DurableDispatchClaim, (String, String)>;

fn observed(result: Result<DurableDispatchClaim, LocalLeaseOutboxError>) -> Observation {
    result.map_err(|error| (format!("{error:?}"), error.to_string()))
}

fn original_receipt(value: &DurableDispatchClaim) -> original::DurableDispatchClaim {
    original::DurableDispatchClaim {
        operation_id: value.operation_id.clone(),
        claim_sequence: value.claim_sequence,
        attempt: value.attempt,
        owner_generation: value.owner_generation,
        fencing_token: value.fencing_token.clone(),
        lease_expires_at_unix_ms: value.lease_expires_at_unix_ms,
        next_eligible_at_unix_ms: value.next_eligible_at_unix_ms,
        claim_sha256: value.claim_sha256.clone(),
    }
}

async fn invoke_original(store: &CognitiveStore, case: &Case) -> Observation {
    let claim = original_receipt(&case.request);
    let result = match case.action {
        0 => {
            original::claim(
                store,
                &claim.operation_id,
                claim.owner_generation,
                &claim.fencing_token,
                case.now,
                case.duration,
            )
            .await
        }
        1 => original::renew(store, &claim, case.now, case.duration).await,
        2 => original::mark_entered(store, &claim, case.now).await,
        3 => original::mark_settled(store, &claim, case.now).await,
        4 | 5 => original::invalid_target(store, &claim, case.now, case.action == 5).await,
        _ => unreachable!("test action"),
    };
    observed(result.map(|value| DurableDispatchClaim {
        operation_id: value.operation_id,
        claim_sequence: value.claim_sequence,
        attempt: value.attempt,
        owner_generation: value.owner_generation,
        fencing_token: value.fencing_token,
        lease_expires_at_unix_ms: value.lease_expires_at_unix_ms,
        next_eligible_at_unix_ms: value.next_eligible_at_unix_ms,
        claim_sha256: value.claim_sha256,
    }))
}

async fn invoke_current(store: &CognitiveStore, case: &Case) -> Observation {
    observed(match case.action {
        0 => {
            super::claim(
                store,
                &case.request.operation_id,
                case.request.owner_generation,
                &case.request.fencing_token,
                case.now,
                case.duration,
            )
            .await
        }
        1 => super::renew(store, &case.request, case.now, case.duration).await,
        2 => super::mark_entered(store, &case.request, case.now).await,
        3 => super::mark_settled(store, &case.request, case.now).await,
        4 | 5 => {
            super::transition_claim(
                store,
                &case.request,
                case.now,
                if case.action == 5 {
                    ClaimState::Renewed
                } else {
                    ClaimState::Claimed
                },
            )
            .await
        }
        _ => unreachable!("test action"),
    })
}

async fn store(temp: &TempDir, name: &str) -> CognitiveStore {
    let root = temp.path().join(name);
    std::fs::create_dir_all(&root).expect("fixture root");
    let fleet =
        HeptaFleetRoot::parse(root.canonicalize().expect("canonical fixture")).expect("fleet");
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cee").expect("owner");
    CognitiveStore::open(&fleet.layout().agent(&owner))
        .await
        .expect("migrated SQLite store")
}

async fn seed(store: &CognitiveStore, operation: &str, case: &Case) {
    if !case.ledger {
        return;
    }
    let lease = format!("lease:{operation}");
    let event = format!("event:{operation}");
    let outbox = format!("outbox:{operation}");
    let hash = Sha256Digest::for_bytes(operation.as_bytes());
    let zero = Sha256Digest::for_bytes(b"seed-genesis");
    let ledger_owner = if case.foreign_owner {
        "018f4f72-5f8f-7cc1-8f55-df9fb3aa2cef"
    } else {
        store.owner_agent_id().as_str()
    };
    let mut transaction = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("fixture transaction");
    sqlx::query(
        "INSERT INTO cognitive_local_leases
         (lease_id, lease_sequence, owner_agent_id, generation, fencing_token, state,
          previous_sha256, lease_sha256, recorded_at_unix_seconds)
         VALUES (?, 1, ?, ?, ?, ?, ?, ?, 1)",
    )
    .bind(&lease)
    .bind(store.owner_agent_id().as_str())
    .bind(case.lease_generation)
    .bind(&case.lease_fence)
    .bind(case.lease_state)
    .bind(zero.as_str())
    .bind(hash.as_str())
    .execute(&mut *transaction)
    .await
    .expect("lease fixture");
    sqlx::query(
        "INSERT INTO cognitive_local_events
         (lease_id, event_sequence, event_id, occurrence_key, owner_agent_id, generation,
          fencing_token, event_kind, payload_json, payload_sha256, previous_sha256,
          event_sha256, recorded_at_unix_seconds)
         VALUES (?, 1, ?, ?, ?, 7, 'fence-a', 'admitted', '{}', ?, ?, ?, 1)",
    )
    .bind(&lease)
    .bind(&event)
    .bind(operation)
    .bind(store.owner_agent_id().as_str())
    .bind(hash.as_str())
    .bind(zero.as_str())
    .bind(hash.as_str())
    .execute(&mut *transaction)
    .await
    .expect("event fixture");
    sqlx::query(
        "INSERT INTO cognitive_local_outbox
         (lease_id, outbox_sequence, outbox_id, event_id, occurrence_key, owner_agent_id,
          generation, fencing_token, topic, payload_json, payload_sha256, previous_sha256,
          outbox_sha256, dispatch_state, recorded_at_unix_seconds)
         VALUES (?, 1, ?, ?, ?, ?, 7, 'fence-a', 'memory.claim.fixture', '{}', ?, ?, ?, 'queued', 1)",
    )
    .bind(&lease).bind(&outbox).bind(&event).bind(operation).bind(store.owner_agent_id().as_str())
    .bind(hash.as_str()).bind(zero.as_str()).bind(hash.as_str())
    .execute(&mut *transaction).await.expect("outbox fixture");
    sqlx::query(
        "INSERT INTO cognitive_operation_ledger
         (operation_id, semantic_sha256, subject_id, destination_id, payload_sha256,
          scope_sha256, policy_generation, lease_id, event_id, outbox_id, owner_agent_id,
          generation, fencing_token, authority_epoch, owner_epoch, prepared_at_unix_seconds)
         VALUES (?, ?, 'subject', 'destination', ?, ?, 1, ?, ?, ?, ?, 7, 'fence-a', 1, 1, 1)",
    )
    .bind(operation)
    .bind(hash.as_str())
    .bind(hash.as_str())
    .bind(hash.as_str())
    .bind(&lease)
    .bind(&event)
    .bind(&outbox)
    .bind(ledger_owner)
    .execute(&mut *transaction)
    .await
    .expect("operation fixture");
    if let Some(head) = &case.head {
        sqlx::query(
            "INSERT INTO cognitive_operation_dispatch_claims
             (operation_id, claim_sequence, attempt, owner_generation, fencing_token,
              claim_state, lease_expires_at_unix_ms, next_eligible_at_unix_ms,
              previous_sha256, claim_sha256, recorded_at_unix_ms)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
        )
        .bind(operation)
        .bind(head.sequence)
        .bind(head.attempt)
        .bind(head.generation)
        .bind(&head.fence)
        .bind(head.state)
        .bind(head.expiry)
        .bind(head.eligible)
        .bind(zero.as_str())
        .bind(Sha256Digest::for_bytes(b"head-a").as_str())
        .execute(&mut *transaction)
        .await
        .expect("previous claim fixture");
    }
    transaction.commit().await.expect("fixture commit");
}

async fn rows(store: &CognitiveStore, operation: &str) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_object(
             'operation_id', operation_id, 'sequence', claim_sequence, 'attempt', attempt,
             'generation', owner_generation, 'fence', fencing_token, 'state', claim_state,
             'expiry', lease_expires_at_unix_ms, 'eligible', next_eligible_at_unix_ms,
             'previous', previous_sha256, 'digest', claim_sha256, 'recorded', recorded_at_unix_ms)
         FROM cognitive_operation_dispatch_claims
         WHERE operation_id = ? ORDER BY claim_sequence",
    )
    .bind(operation)
    .fetch_all(&store.pool)
    .await
    .expect("claim rows")
}

async fn authority_rows(store: &CognitiveStore, operation: &str) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_object('operation', o.operation_id, 'owner', o.owner_agent_id,
                            'lease', l.lease_id, 'sequence', l.lease_sequence,
                            'generation', l.generation, 'fence', l.fencing_token, 'state', l.state,
                            'event', o.event_id, 'outbox', o.outbox_id)
         FROM cognitive_operation_ledger o JOIN cognitive_local_leases l ON o.lease_id = l.lease_id
         WHERE o.operation_id = ? ORDER BY l.lease_sequence",
    )
    .bind(operation)
    .fetch_all(&store.pool)
    .await
    .expect("authority rows")
}

async fn compare(cases: Vec<Case>, label: &str) {
    assert_eq!(
        Sha256Digest::for_bytes(include_bytes!(
            "../../../hia/tests/fixtures/memory_claim_transition_original.rs"
        ))
        .as_str(),
        "bfd74ed21dcf3276d5eb4327ff7e0d9b37f87256764df356b3625b36afbff556",
    );
    let temp = TempDir::new().expect("fixture directory");
    let old = store(&temp, "original").await;
    let current = store(&temp, "native").await;
    let count = cases.len();
    for (index, mut case) in cases.into_iter().enumerate() {
        let operation = format!("claim:{label}:{index}:记忆");
        if case.request.operation_id.is_empty() {
            case.request.operation_id.clone_from(&operation);
        } else if case.request.operation_id == "<empty>" {
            case.request.operation_id.clear();
        }
        seed(&old, &operation, &case).await;
        seed(&current, &operation, &case).await;
        let before = rows(&current, &operation).await;
        let authority = authority_rows(&current, &operation).await;
        assert_eq!(before, rows(&old, &operation).await);
        let expected = invoke_original(&old, &case).await;
        let actual = invoke_current(&current, &case).await;
        assert_eq!(
            actual, expected,
            "{label} case {index}, action {}",
            case.action
        );
        assert_eq!(
            rows(&current, &operation).await,
            rows(&old, &operation).await,
            "{label} case {index}: committed rows and digest framing"
        );
        assert_eq!(authority_rows(&current, &operation).await, authority);
        assert_eq!(authority_rows(&old, &operation).await, authority);
        if actual.is_err() {
            assert_eq!(
                rows(&current, &operation).await,
                before,
                "{label} case {index}: rejected call mutated the journal"
            );
        }
    }
    println!("MEMORY_CLAIM_FULL_TYPED_ORACLE label={label} cases={count} passed={count}");
    old.pool.close().await;
    current.pool.close().await;
}

#[tokio::test]
async fn full_original_claim_module_matches_native_states_fences_and_replays() {
    let mut cases = Vec::new();
    for action in 0..6 {
        for state in [
            None,
            Some("claimed"),
            Some("renewed"),
            Some("entered"),
            Some("settled"),
        ] {
            for (same_fence, same_digest) in [(true, true), (false, true), (true, false)] {
                for now in [900, 1200] {
                    let mut case = Case::new(action);
                    if let Some(state) = state {
                        case.head.as_mut().expect("head").state = state;
                    } else {
                        case.head = None;
                    }
                    if !same_fence {
                        case.request.fencing_token = "fence-b".to_string();
                        case.lease_fence.clone_from(&case.request.fencing_token);
                    }
                    if !same_digest {
                        case.request.claim_sha256 = Sha256Digest::for_bytes(b"different-digest");
                    }
                    case.now = now;
                    cases.push(case);
                }
            }
        }
    }
    compare(cases, "states").await;
}

#[tokio::test]
async fn full_original_claim_module_matches_attempts_and_unsigned_to_sqlite_boundaries() {
    let mut cases = Vec::new();
    for attempt in 1..=64 {
        let mut takeover = Case::new(/*action*/ 0);
        takeover.head.as_mut().expect("head").attempt = attempt;
        takeover.request.owner_generation = 8;
        takeover.lease_generation = 8;
        takeover.now = 1200;
        cases.push(takeover);
        let mut renew = Case::new(/*action*/ 1);
        renew.head.as_mut().expect("head").attempt = attempt;
        renew.request.attempt = attempt as u32;
        cases.push(renew);
    }
    for now in [999, 1000, 1199, 1200] {
        let mut case = Case::new(/*action*/ 0);
        case.request.owner_generation = 8;
        case.lease_generation = 8;
        case.now = now;
        cases.push(case);
    }
    for action in 0..4 {
        for now in [
            (i64::MAX as u64) - 250,
            (i64::MAX as u64) - 200,
            i64::MAX as u64,
            (i64::MAX as u64) + 1,
            u64::MAX - 1,
            u64::MAX,
        ] {
            let mut case = Case::new(action);
            case.now = now;
            if action == 0 {
                case.head = None;
            } else {
                let head = case.head.as_mut().expect("head");
                head.expiry = i64::MAX;
                head.eligible = i64::MAX;
                if action == 3 {
                    head.state = "entered";
                }
            }
            cases.push(case);
        }
        let mut sequence = Case::new(action);
        sequence.head.as_mut().expect("head").sequence = i64::MAX;
        if action == 0 {
            sequence.request.owner_generation = 8;
            sequence.lease_generation = 8;
            sequence.now = 1200;
        } else if action == 3 {
            sequence.head.as_mut().expect("head").state = "entered";
        }
        cases.push(sequence);
    }
    compare(cases, "integer").await;
}

#[tokio::test]
async fn full_original_claim_module_keeps_admission_and_authority_error_order() {
    let mut cases = Vec::new();
    for action in 0..6 {
        for fault in 0..12 {
            let mut case = Case::new(action);
            match fault {
                0 => case.ledger = false,
                1 => case.foreign_owner = true,
                2 => case.lease_generation = 8,
                3 => case.lease_fence = "different-current-fence".to_string(),
                4 => case.lease_state = "released",
                5 => case.request.owner_generation = 0,
                6 => case.request.owner_generation = u64::MAX,
                7 => case.request.fencing_token = " \u{2003}".to_string(),
                8 => case.request.fencing_token = "x".repeat(257),
                9 => case.now = 0,
                10 => case.duration = 0,
                11 => case.duration = 60001,
                _ => unreachable!(),
            }
            case.head.as_mut().expect("head").state = "settled";
            cases.push(case);
        }
    }
    for action in [0, 1] {
        for id in [
            "<empty>".to_string(),
            " \u{2003}".to_string(),
            "x".repeat(129),
            "a\0b".to_string(),
        ] {
            let mut case = Case::new(action);
            case.request.operation_id = id;
            case.request.owner_generation = 0;
            case.now = 0;
            case.duration = 0;
            cases.push(case);
        }
        for (fence, previous_fence) in [
            ("é".repeat(128), "é".repeat(128)),
            ("é".to_string(), "e\u{301}".to_string()),
            ("a\0b".to_string(), "fence-a".to_string()),
        ] {
            let mut case = Case::new(action);
            case.request.fencing_token = fence;
            if !case.request.fencing_token.contains('\0') {
                case.lease_fence.clone_from(&case.request.fencing_token);
            }
            case.head.as_mut().expect("head").fence = previous_fence;
            cases.push(case);
        }
    }
    compare(cases, "admission").await;
}

#[tokio::test]
async fn full_original_claim_module_keeps_frontdoor_errors_before_closed_database() {
    let temp = TempDir::new().expect("fixture directory");
    let old = store(&temp, "closed-original").await;
    let current = store(&temp, "closed-native").await;
    old.pool.close().await;
    current.pool.close().await;
    for action in 0..6 {
        let mut case = Case::new(action);
        case.request.operation_id = "operation".to_string();
        for zero_time in [false, true] {
            case.now = if zero_time { 0 } else { 900 };
            let expected = invoke_original(&old, &case).await;
            let actual = invoke_current(&current, &case).await;
            assert_eq!(
                actual, expected,
                "closed database action={action} now={}",
                case.now
            );
            assert!(actual.is_err());
        }
    }
}
