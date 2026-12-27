//! Publish the exact compiled objective and reload it from a closed journal.
//! The issuer and scoring materials are fixtures. No live AuthBus admission is claimed.
use super::*;
use codex_hepta_intelligence::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::compile_and_publish_objective_run_v1;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAnchor;
use codex_hepta_learning_ledger::RunStartRecovery;
use sqlx::Connection;
use std::fs::OpenOptions;
use std::path::Path;

pub(super) async fn current_fixture(owners: Vec<OwnerBindingV1>) -> Fixture {
    // Format both UTC timestamps from the same sampled clock. Authenticate and
    // compile them with the original objective owner, including the deadline.
    let now = wall_clock_ms().expect("clock");
    let mut db = sqlx::SqliteConnection::connect("sqlite::memory:")
        .await
        .expect("in-memory date conversion");
    let (observed_at, deadline): (String, String) = sqlx::query_as(
        "SELECT strftime('%Y-%m-%dT%H:%M:%SZ', ?1, 'unixepoch'), \
                strftime('%Y-%m-%dT%H:%M:%SZ', ?1, 'unixepoch', '+2 minutes')",
    )
    .bind(i64::try_from(now / 1000).expect("UTC seconds"))
    .fetch_one(&mut db)
    .await
    .expect("UTC times");
    let profile = objective_profile();
    let mut envelope = objective_envelope();
    envelope.observed_at = observed_at;
    envelope.deadline = Some(deadline);
    envelope.intent_digest =
        canonical_objective_intent_digest_v1(&envelope).expect("current intent");
    let mut context = objective_context(&profile, &envelope);
    context.now_unix_micros = now * 1000;
    fixture_for_objective(owners, profile, envelope, context)
}

pub(super) fn publish_and_reopen(
    root: &Path,
    fixture: &Fixture,
    template: RunStartRecordV1,
) -> RunStartRecordV1 {
    let path = root.join("run-start.journal");
    let binding = digest("host-test-publisher");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)
        .expect("fresh journal");
    let mut journal =
        DurableRunStartJournal::create(file, binding, /*max_records*/ 4).expect("open publisher");
    let snapshot = template.snapshot;
    let published = compile_and_publish_objective_run_v1(
        &fixture.inputs.objective_envelope,
        &fixture.inputs.objective_profile,
        &fixture.inputs.objective_context,
        ObjectiveRunBindingsV1 {
            authentication: template.authentication,
            run_id: snapshot.run_id,
            runtime_body_digest: template.runtime_body_digest,
            preference_state_digest: snapshot.preference_state_digest,
            model_tuple_digest: snapshot.model_tuple_digest,
            prompt_registry_digest: snapshot.prompt_registry_digest,
            artifact_set_digest: snapshot.artifact_set_digest,
            authority_epoch: snapshot.authority_epoch,
            generation: snapshot.generation,
            fence_digest: snapshot.fence_digest,
            expected_run_start_head: journal.head_digest(),
        },
        &mut journal,
    )
    .expect("publish objective");
    let anchor = RunStartAnchor {
        sequence: published.publication.sequence,
        chain_digest: published.publication.chain_digest,
    };
    drop(journal);
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .expect("reopen journal");
    let recovered = DurableRunStartJournal::recover(
        file,
        binding,
        /*max_records*/ 4,
        RunStartRecovery::Acknowledged(anchor),
    )
    .expect("recover acknowledged record");
    let record = recovered
        .get(&fixture.request.run_id)
        .expect("read journal")
        .expect("published record");
    assert_eq!(record.snapshot, published.run_start);
    assert_eq!(
        Digest32::of_bytes(&record.objective_semantic_bytes),
        fixture.request.snapshot.objective_digest()
    );
    assert_eq!(
        Digest32::of_bytes(&record.objective_function_v1_bytes),
        published.objective_function_v1_digest
    );
    record.clone()
}

type Entry = (
    AgentdIdentity,
    RunStartRecordV1,
    crate::AgentdCommittedRunV1,
);

/// Only the test owner stores staged resources. Both real invocations must be
/// outstanding together before either is prepared.
pub(super) struct Batch {
    waiting: Arc<Mutex<Vec<Entry>>>,
    source: InvocationSource,
    barrier: tokio::sync::Barrier,
}

impl Batch {
    pub(super) fn new(size: usize) -> Self {
        let waiting = Arc::new(Mutex::new(Vec::<Entry>::new()));
        let entries = Arc::clone(&waiting);
        let source = InvocationSource::Committed(Arc::new(move |identity, record| {
            let mut entries = entries.lock().expect("test owner");
            let index = entries
                .iter()
                .position(|(owner, run, _)| owner == identity && run == record)
                .ok_or_else(|| AgentdError::Invalid("unavailable run".to_string()))?;
            Ok(entries.swap_remove(index).2)
        }));
        Self {
            waiting,
            source,
            barrier: tokio::sync::Barrier::new(size),
        }
    }

    pub(super) fn stage(&self, entry: Entry) -> InvocationSource {
        self.waiting.lock().expect("test owner").push(entry);
        self.source.clone()
    }

    pub(super) async fn after_build(&self, identity: &AgentdIdentity, record: &RunStartRecordV1) {
        self.barrier.wait().await;
        // The factory has already transferred both handles. A new open without
        // available material must fail before either outstanding run proceeds.
        assert!(matches!(
            self.source.build(identity, record),
            Err(AgentdError::Invalid(message)) if message == "unavailable run"
        ));
        self.barrier.wait().await;
    }
}
