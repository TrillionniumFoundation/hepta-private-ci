//! Isolated functional handoff fixtures. The append receipts come from the
//! real journal; these fixture records do not establish production authority.

use std::fs::OpenOptions;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use tempfile::TempDir;

use super::*;
use crate::objective_runtime::test_run_start_record;

struct Fixture {
    journal: DurableRunStartJournal,
    identity: AgentdIdentity,
    // Close the journal before removing its directory on every platform.
    _temp: TempDir,
}

fn fixture() -> Fixture {
    let temp = tempfile::tempdir().expect("temporary owner files");
    let root = temp.path().canonicalize().expect("canonical root");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet.clone()).expect("fixture registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent");
    let registered = registry
        .register(
            AgentManifest::new(
                agent.clone(),
                WorkspaceBinding::new(&workspace, &fleet).expect("workspace binding"),
                ResourceBudget::local_default(),
            )
            .expect("manifest"),
        )
        .expect("fixture registration");
    let identity = AgentdIdentity {
        agent_id: agent,
        spawn_generation: 1,
        fleet_root: fleet.as_path().to_path_buf(),
        workspace,
        resources: registered.manifest.resources,
        home_root: registered.layout.home_root().to_path_buf(),
        run_root: registered.layout.run_root().to_path_buf(),
        control_socket: registered.layout.agentd_control_socket().to_path_buf(),
        app_server_socket: registered.layout.app_server_socket().to_path_buf(),
        layout: registered.layout,
    };
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(root.join("run-start"))
        .expect("journal file");
    let journal = DurableRunStartJournal::create(
        file,
        Digest32::of_bytes(b"published-run-start-view-fixture"),
        /*max_records*/ 8,
    )
    .expect("journal owner");
    Fixture {
        journal,
        identity,
        _temp: temp,
    }
}

fn record(identity: &AgentdIdentity, run_id: &str, sequence: u64) -> RunStartRecordV1 {
    let mut record =
        test_run_start_record(run_id, sequence, RunStartObjectiveDispositionV1::Compiled);
    record.authentication.scope_digest = crate::objective_runtime::objective_scope(identity);
    record.snapshot.generation = identity.spawn_generation + 1;
    record.snapshot.fence_digest =
        crate::objective_runtime::objective_fence(identity, record.snapshot.generation);
    record
}

#[test]
fn view_retains_the_original_publication_when_replay_follows_a_later_append() {
    let mut fixture = fixture();
    let first = record(&fixture.identity, "run.view.first", /*sequence*/ 1);
    let original = fixture
        .journal
        .append(Digest32::ZERO, first.clone())
        .expect("original publication");
    let later = record(&fixture.identity, "run.view.later", /*sequence*/ 2);
    let head = fixture.journal.head_digest();
    fixture
        .journal
        .append(head, later)
        .expect("later publication");
    let head = fixture.journal.head_digest();
    let replay = fixture
        .journal
        .append(head, first.clone())
        .expect("original idempotent replay");
    let stored = fixture
        .journal
        .get(&first.snapshot.run_id)
        .expect("read journal")
        .expect("original record");
    let subject = StableId::new(fixture.identity.agent_id.as_str()).expect("subject");
    let view = AgentdPublishedRunStartV1::from_authenticated_publication(
        &fixture.identity,
        &subject,
        &first.snapshot.run_id,
        first.snapshot.generation,
        stored,
        &replay,
    )
    .expect("published view");
    assert_eq!(view.identity(), &fixture.identity);
    assert_eq!(view.record(), &first);
    assert_eq!(view.publication(), &replay);
    assert_eq!(
        replay.disposition,
        RunStartAppendDisposition::IdempotentReplay
    );
    assert_eq!(replay.sequence, original.sequence);
    assert_eq!(replay.record_digest, original.record_digest);
    assert_eq!(replay.chain_digest, original.chain_digest);
    assert_ne!(view.publication().chain_digest, head);
    let owned = view.owned_for_worker();
    let owned_view = owned.as_view();
    assert_eq!(owned_view.identity(), view.identity());
    assert_eq!(owned_view.record(), view.record());
    assert_eq!(owned_view.publication(), &replay);
}

#[test]
fn view_rejects_subject_generation_and_run_identity_mismatch() {
    let mut fixture = fixture();
    let first = record(&fixture.identity, "run.view.binding", /*sequence*/ 1);
    let publication = fixture
        .journal
        .append(Digest32::ZERO, first.clone())
        .expect("real publication");
    let subject = StableId::new(fixture.identity.agent_id.as_str()).expect("subject");
    let other_subject = StableId::new("different.subject").expect("other subject");
    let other_run = StableId::new("different.run").expect("other run");
    let other_generation = first.snapshot.generation + 1;
    for (subject, run_id, generation) in [
        (
            &other_subject,
            &first.snapshot.run_id,
            first.snapshot.generation,
        ),
        (&subject, &other_run, first.snapshot.generation),
        (&subject, &first.snapshot.run_id, other_generation),
    ] {
        assert!(
            AgentdPublishedRunStartV1::from_authenticated_publication(
                &fixture.identity,
                subject,
                run_id,
                generation,
                &first,
                &publication,
            )
            .is_err()
        );
    }
}
