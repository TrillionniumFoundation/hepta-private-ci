//! Run the unchanged frozen replay callers and current callers over real SQLite.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::observed;
use super::original;
use crate::CognitiveStore;
use crate::local_lease_outbox::EventInsert;
use crate::local_lease_outbox::EventRow;
use crate::local_lease_outbox::GENESIS_EVENT_SHA256;
use crate::local_lease_outbox::LocalLeaseState;
use crate::local_lease_outbox::append_lease;
use crate::local_lease_outbox::current_outcome;
use crate::local_lease_outbox::ensure_no_unresolved_outcomes_except;
use crate::local_lease_outbox::event_digest;
use crate::local_lease_outbox::insert_event;
use crate::local_lease_outbox::verify_event_chain;

#[derive(Clone)]
struct EventSpec {
    sequence: u64,
    kind: &'static str,
    foreign_owner: bool,
    bad_payload: bool,
    fence: &'static str,
}

impl EventSpec {
    fn new(sequence: u64, kind: &'static str) -> Self {
        Self {
            sequence,
            kind,
            foreign_owner: false,
            bad_payload: false,
            fence: "fence-a",
        }
    }

    fn bad_payload(mut self) -> Self {
        self.bad_payload = true;
        self
    }

    fn foreign_owner(mut self) -> Self {
        self.foreign_owner = true;
        self
    }

    fn other_fence(mut self) -> Self {
        self.fence = "fence-b";
        self
    }
}

async fn open_store(temp: &TempDir) -> CognitiveStore {
    let fleet =
        HeptaFleetRoot::parse(temp.path().canonicalize().expect("canonical root")).expect("fleet");
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cee").expect("owner");
    CognitiveStore::open(&fleet.layout().agent(&owner))
        .await
        .expect("real migrated SQLite store")
}

async fn seed(store: &CognitiveStore, lease: &str, specs: &[EventSpec]) {
    let foreign = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cef").expect("foreign");
    let mut transaction = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("fixture writer transaction");
    append_lease(
        &mut transaction,
        lease,
        store.owner_agent_id(),
        /*generation*/ 1,
        "fence-a",
        LocalLeaseState::Active,
        /*previous*/ None,
        /*binding*/ None,
    )
    .await
    .expect("real lease hash and append");
    let mut previous = Sha256Digest::for_bytes(GENESIS_EVENT_SHA256);
    for (index, spec) in specs.iter().enumerate() {
        let event_id = format!("event:{lease}:{index}");
        let payload = "{}";
        let payload_sha = Sha256Digest::for_bytes(if spec.bad_payload {
            b"deliberately different imported payload"
        } else {
            payload.as_bytes()
        });
        let owner = if spec.foreign_owner {
            &foreign
        } else {
            store.owner_agent_id()
        };
        let digest = event_digest(
            lease,
            spec.sequence,
            &event_id,
            "occurrence",
            owner,
            /*generation*/ 1,
            spec.fence,
            spec.kind,
            &payload_sha,
            &previous,
        );
        insert_event(
            &mut transaction,
            EventInsert {
                lease_id: lease,
                sequence: spec.sequence,
                event_id: &event_id,
                occurrence_key: "occurrence",
                owner,
                generation: 1,
                fencing_token: spec.fence,
                kind: spec.kind,
                payload_json: payload,
                payload_sha256: &payload_sha,
                previous_sha256: &previous,
                event_sha256: &digest,
            },
        )
        .await
        .expect("real event append with chosen imported fault");
        previous = digest;
    }
    transaction.commit().await.expect("fixture commit");
}

async fn rows(store: &CognitiveStore, lease: &str) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_array(event_sequence, event_id, occurrence_key, owner_agent_id,
                           generation, fencing_token, event_kind, payload_json,
                           payload_sha256, previous_sha256, event_sha256, recorded_at_unix_seconds)
         FROM cognitive_local_events WHERE lease_id = ? ORDER BY event_sequence",
    )
    .bind(lease)
    .fetch_all(&store.pool)
    .await
    .expect("unchanged imported journal rows")
}

#[tokio::test]
async fn real_sqlite_replay_keeps_per_event_decode_owner_and_transition_error_order() {
    let before_admission = "local lease/outbox journal is corrupt: occurrence occurrence has reconcile_committed transition before admission";
    let terminal = "local lease/outbox journal is corrupt: occurrence occurrence has invalid reconcile_still_indeterminate transition from committed";
    let cases = [
        (
            vec![
                EventSpec::new(/*sequence*/ 1, "reconcile_committed"),
                EventSpec::new(/*sequence*/ 2, "indeterminate").bad_payload(),
            ],
            Err(before_admission),
            Err(before_admission),
        ),
        (
            vec![
                EventSpec::new(/*sequence*/ 1, "reconcile_committed").foreign_owner(),
                EventSpec::new(/*sequence*/ 2, "indeterminate").bad_payload(),
            ],
            Err(
                "local lease/outbox journal is corrupt: occurrence event belongs to a foreign owner",
            ),
            Err("local lease/outbox journal is corrupt: event journal contains a foreign owner"),
        ),
        (
            vec![EventSpec::new(/*sequence*/ 1, "reconcile_committed").bad_payload()],
            Err("local lease/outbox journal is corrupt: incremental event payload digest mismatch"),
            Err("local lease/outbox journal is corrupt: event payload digest mismatch"),
        ),
        (
            vec![
                EventSpec::new(/*sequence*/ 1, "reconcile_committed")
                    .foreign_owner()
                    .bad_payload(),
            ],
            Err("local lease/outbox journal is corrupt: incremental event payload digest mismatch"),
            Err("local lease/outbox journal is corrupt: event journal contains a foreign owner"),
        ),
        (
            vec![
                EventSpec::new(/*sequence*/ 1, "admitted"),
                EventSpec::new(/*sequence*/ 2, "reconcile_committed"),
                EventSpec::new(/*sequence*/ 3, "reconcile_still_indeterminate"),
                EventSpec::new(/*sequence*/ 4, "indeterminate").bad_payload(),
            ],
            Err(terminal),
            Err(terminal),
        ),
        (
            vec![EventSpec::new(/*sequence*/ 2, "admitted")],
            Ok("Queued"),
            Err("local lease/outbox journal is corrupt: event sequence is not contiguous"),
        ),
        (
            vec![EventSpec::new(/*sequence*/ 1, "admitted").other_fence()],
            Ok("Queued"),
            Err(
                "local lease/outbox journal is corrupt: event row references a generation/fencing token never active in the lease history",
            ),
        ),
        (vec![], Ok("Queued"), Ok(())),
        (
            vec![
                EventSpec::new(/*sequence*/ 1, "admitted"),
                EventSpec::new(/*sequence*/ 2, "reconcile_committed"),
            ],
            Ok("Committed"),
            Ok(()),
        ),
        (
            vec![
                EventSpec::new(/*sequence*/ 1, "reconcile_committed"),
                EventSpec::new(/*sequence*/ 3, "indeterminate").bad_payload(),
            ],
            Err(before_admission),
            Err(before_admission),
        ),
    ];
    let temp = TempDir::new().expect("fixture directory");
    let store = open_store(&temp).await;
    for (index, (specs, wanted_current, wanted_verify)) in cases.iter().enumerate() {
        let lease = format!("outcome:{index}");
        seed(&store, &lease, specs).await;
        let before = rows(&store, &lease).await;

        let mut transaction = store.pool.begin().await.expect("frozen read");
        let expected_current = observed(
            original::current(
                &mut transaction,
                &lease,
                "occurrence",
                store.owner_agent_id(),
            )
            .await,
        );
        let expected_verify =
            observed(original::verify(&mut transaction, &lease, store.owner_agent_id()).await);
        transaction.rollback().await.expect("end frozen read");

        let mut transaction = store.pool.begin().await.expect("current read");
        let actual_current = observed(
            current_outcome(
                &mut transaction,
                &lease,
                "occurrence",
                store.owner_agent_id(),
            )
            .await
            .map(|state| format!("{state:?}")),
        );
        let actual_verify = observed(
            verify_event_chain(&mut transaction, &lease, store.owner_agent_id())
                .await
                .map(|_| ()),
        );
        transaction.rollback().await.expect("end current read");

        assert_eq!(
            actual_current, expected_current,
            "SQLite current case {index}"
        );
        assert_eq!(actual_verify, expected_verify, "SQLite verify case {index}");
        assert_eq!(
            actual_current.map_err(|(_, display)| display),
            wanted_current.map(str::to_string).map_err(str::to_string),
        );
        assert_eq!(
            actual_verify.map_err(|(_, display)| display),
            wanted_verify.map_err(str::to_string),
        );
        assert_eq!(rows(&store, &lease).await, before);
    }
    store.pool.close().await;
    eprintln!("MEMORY_OUTCOME_SQLITE cases=10 observations=40 readonly_rows_unchanged=true");
}

fn event(key: &str, kind: &str, generation: u64, fence: &str) -> EventRow {
    let digest = Sha256Digest::for_bytes(b"not-consulted-by-unresolved-replay");
    EventRow {
        sequence: 1,
        event_id: "unused-id".to_string(),
        occurrence_key: key.to_string(),
        owner_agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cee").expect("owner"),
        generation,
        fencing_token: fence.to_string(),
        kind: kind.to_string(),
        payload_json: "{}".to_string(),
        payload_sha256: digest.clone(),
        previous_sha256: digest.clone(),
        event_sha256: digest,
    }
}

#[test]
fn unresolved_replay_keeps_fence_filter_sorted_keys_and_post_replay_exclusion() {
    let events = vec![
        event("a", "unknown", /*generation*/ 1, "fence-a"),
        event("b", "unknown", /*generation*/ 2, "fence-b"),
        event("记忆", "admitted", /*generation*/ 2, "fence-a"),
        event("a", "admitted", /*generation*/ 2, "fence-a"),
    ];
    for excluded in [None, Some("a"), Some("记忆"), Some("missing")] {
        let current = observed(ensure_no_unresolved_outcomes_except(
            &events, /*generation*/ 2, "fence-a", excluded,
        ));
        let frozen = observed(original::unresolved(
            &events, /*generation*/ 2, "fence-a", excluded,
        ));
        assert_eq!(current, frozen);
    }
    assert_eq!(
        ensure_no_unresolved_outcomes_except(
            &events, /*generation*/ 2, "fence-a", /*excluded_occurrence*/ None,
        )
        .expect_err("unresolved ordered keys")
        .to_string(),
        "local lease/outbox transition is invalid: cannot terminalize lease with unresolved local occurrences: a, 记忆",
    );
    let invalid = [event(
        "excluded",
        "reconcile_committed",
        /*generation*/ 2,
        "fence-a",
    )];
    let actual = observed(ensure_no_unresolved_outcomes_except(
        &invalid,
        /*generation*/ 2,
        "fence-a",
        Some("excluded"),
    ));
    assert_eq!(
        actual,
        observed(original::unresolved(
            &invalid,
            /*generation*/ 2,
            "fence-a",
            Some("excluded"),
        )),
    );
    assert!(actual.is_err(), "exclusion cannot skip replay admission");
}

#[cfg(feature = "hia-native")]
#[tokio::test]
async fn real_reopen_keeps_native_boundary_without_repairing_the_store() {
    use crate::CognitiveStoreError;
    use crate::LocalLeaseAcquire;
    use crate::local_lease_outbox::outcome_native::with_rejected_native_replies;

    let temp = TempDir::new().expect("reopen fixture directory");
    let fleet =
        HeptaFleetRoot::parse(temp.path().canonicalize().expect("canonical root")).expect("fleet");
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cee").expect("owner");
    let layout = fleet.layout().agent(&owner);
    let store = CognitiveStore::open(&layout).await.expect("initial open");
    let lease_id = "native-outcome-reopen";
    let lease = match store
        .acquire_local_lease(lease_id, /*generation*/ 1, "fence-a")
        .await
        .expect("real lease acquisition")
    {
        LocalLeaseAcquire::Acquired(lease) => lease,
        LocalLeaseAcquire::Replay(_) => panic!("new fixture cannot replay an existing lease"),
    };
    lease
        .admit("occurrence", "outcome-reopen-fixture", "{}")
        .await
        .expect("real atomic event and outbox admission");
    let path = store.path().to_path_buf();
    let before_rows = rows(&store, lease_id).await;
    let before_anchor = store.recovery_anchor().await.expect("complete owner cut");
    let pointer = layout.cognitive_root().join(".cognitive-active-v1");
    assert!(
        !pointer.exists(),
        "fresh ordinary store has no recovery pointer"
    );
    drop(lease);
    store.close().await;

    // Healthy input is accepted by the actual reopen path before injection.
    let healthy = CognitiveStore::open(&layout).await.expect("healthy reopen");
    assert_eq!(
        healthy.recovery_anchor().await.expect("healthy cut"),
        before_anchor
    );
    healthy.close().await;

    let (rejected, native_calls) =
        with_rejected_native_replies(CognitiveStore::open(&layout)).await;
    let error = match rejected {
        Ok(store) => {
            store.close().await;
            panic!("invalid native reply must reject a real reopen");
        }
        Err(error) => error,
    };
    assert_eq!(
        native_calls, 1,
        "first event must invoke the linked component"
    );
    match error {
        CognitiveStoreError::NativeBoundary(message) => assert_eq!(
            message,
            "Memory outcome native reply length, version or request binding differs",
        ),
        other => panic!("native failure changed classification during reopen: {other:?}"),
    }
    assert!(
        !pointer.exists(),
        "rejection cannot activate a recovery generation"
    );

    // The scoped fault is gone. All registered tables and schema, including the
    // authoritative lease/event/outbox records, must retain their exact cut.
    let reopened = CognitiveStore::open(&layout)
        .await
        .expect("reopen after rejection");
    assert_eq!(reopened.path(), path.as_path());
    assert_eq!(rows(&reopened, lease_id).await, before_rows);
    assert_eq!(
        reopened
            .recovery_anchor()
            .await
            .expect("unchanged complete owner cut"),
        before_anchor,
    );
    reopened.close().await;
    eprintln!(
        "MEMORY_OUTCOME_REOPEN native_calls=1 category=NativeBoundary full_owner_cut_unchanged=true active_pointer_absent=true"
    );
}
