//! Private storage fixtures exercise the actual two journal owners. The
//! separate signed Objective/Core HTTP test exercises the production mint.

use std::fs::OpenOptions;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use pretty_assertions::assert_eq;
use crate::AgentRunCoordinator;
use crate::RuntimeComposition;
use super::*;

fn digest(value: &str) -> Digest32 { Digest32::of_bytes(value.as_bytes()) }
fn id(value: &str) -> StableId { StableId::new(value).expect("fixture identity") }

struct Fixture {
    directory: tempfile::TempDir,
    journal: DurableRunStartJournal,
    record: RunStartRecordV1,
    publication: RunStartAppendReceipt,
    checkpoint: CanonicalRunCheckpoint,
    attachment: PromptRuntimeAttachmentV1,
}

impl Fixture {
    fn new() -> Self {
        let directory = tempfile::tempdir().expect("private recovery directory");
        let file = OpenOptions::new().create_new(true).read(true).write(true)
            .open(directory.path().join("run-start.bin")).expect("actual journal file");
        let mut journal = DurableRunStartJournal::create(file, digest("recovery-journal"), 16)
            .expect("original durable publication writer");
        let record = crate::objective_runtime::test_run_start_record(
            "run.recovery", 1, RunStartObjectiveDispositionV1::Compiled,
        );
        let publication = journal.append(Digest32::ZERO, record.clone()).expect("actual publication");
        let attachment = PromptRuntimeAttachmentV1::new(id("compilation.recovery"),
            digest("attachment"), digest("payload"), "gpt-test", 10_000,
            vec![PromptRuntimeDeveloperFragmentV1::new("Qualification developer fixture.")
                .expect("fragment")]).expect("original runtime attachment");
        let checkpoint = CanonicalRunCheckpoint {
            thread_id: "thread:one".to_owned(), turn_id: "turn:one".to_owned(),
            publication_sequence: publication.sequence,
            publication_record_digest: *publication.record_digest.as_array(),
            publication_chain_digest: *publication.chain_digest.as_array(),
            run: StoredRunSnapshot {
                run_id: record.snapshot.run_id.to_string(), request_digest: digest("trace").to_string(),
                objective_digest: record.snapshot.objective_digest.to_string(), body_digest: digest("body").to_string(),
                artifact_set_digest: digest("canonical-snapshot").to_string(),
                authority_epoch: record.snapshot.authority_epoch, generation: record.snapshot.generation,
                fence_digest: record.snapshot.fence_digest.to_string(), deadline_ms: 10_000,
            },
            context_attached_revision: 2, context_digest: digest("context").to_string(),
            compilation_receipt_digest: digest("compilation").to_string(),
            prompt_compilation_id: attachment.compilation_id.to_string(),
            prompt_attachment_digest: *attachment.context_attachment_digest.as_array(),
            prompt_payload_digest: *attachment.context_payload_digest.as_array(),
            prompt_source_binding_digest: *attachment.source_binding_digest.as_array(),
            model: attachment.model.clone(), stage_deadline_ms: attachment.deadline_ms,
        };
        Self { directory, journal, record, publication, checkpoint, attachment }
    }

    fn open(&self) -> AgentdPromptRuntimeOwner {
        AgentdPromptRuntimeOwner::open_state_dir(&self.directory.path().join("prompt"))
            .expect("actual original Prompt owner")
    }

    fn state_bytes(&self) -> Vec<u8> {
        std::fs::read(self.directory.path().join("prompt").join(STATE_FILE)).expect("durable bytes")
    }

    fn stage(&self, owner: &AgentdPromptRuntimeOwner, canonical: bool) {
        owner.commit_state(|state| {
            let key = self.checkpoint.key();
            state.staged.insert(key.clone(), self.attachment.clone());
            if canonical {
                state.canonical_schema = true;
                state.canonical_runs.insert(key, self.checkpoint.clone());
            }
            Ok(())
        }).expect("original atomic stage transaction");
    }

    fn dispatch(&self) -> PromptRuntimeDispatchRecordV1 {
        PromptRuntimeDispatchRecordV1 {
            compilation_id: self.attachment.compilation_id.clone(),
            context_attachment_digest: self.attachment.context_attachment_digest,
            context_payload_digest: self.attachment.context_payload_digest,
            source_binding_digest: self.attachment.source_binding_digest,
            thread_id: "thread:one".to_owned(), turn_id: "turn:one".to_owned(),
            attempt_id: "attempt:one".to_owned(), request_binding_id: "request:one".to_owned(),
            provider_request_digest: digest("wire-semantic-only"), dispatched_unix_ms: 5,
        }
    }

    fn recovery(&self, owner: &AgentdPromptRuntimeOwner) -> RunRecovery {
        let mut history = owner.canonical_dispatched_runs().expect("read original runtime state");
        assert_eq!(history.len(), 1);
        let observed = history.pop().expect("one original run");
        let publication = self.journal.publication_receipt(&self.record.snapshot.run_id)
            .expect("original publication read").expect("same actual record");
        observed.verified_checkpoint(&self.record, &publication).expect("two original owners agree")
    }
}

fn coordinator() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.recovery".to_owned(), supervisor_generation: 9, agentd_generation: 9,
        configuration_digest: digest("configuration").to_string(), ports_digest: digest("ports").to_string(),
        max_active_runs: 8,
    }).expect("actual successor coordinator")
}

#[test]
fn original_v1_state_reopens_with_identical_bytes_and_no_invented_canonical_history() {
    let expected = br#"{"schema":1,"staged":[],"dispatches":[],"terminals":[]}"#;
    assert_eq!(serde_json::to_vec(&stored_state(&PromptRuntimeState::default())).expect("old state"), expected.to_vec());
    let fixture = Fixture::new();
    let owner = fixture.open();
    fixture.stage(&owner, false);
    let before = fixture.state_bytes();
    assert!(!String::from_utf8_lossy(&before).contains("canonical_runs"));
    drop(owner);
    let reopened = fixture.open();
    assert!(reopened.canonical_dispatched_runs().expect("old history").is_empty());
    assert_eq!(fixture.state_bytes(), before);
}

#[test]
fn a_checkpoint_without_dispatch_cannot_recover_and_clearing_it_never_downgrades_schema() {
    let fixture = Fixture::new();
    let owner = fixture.open();
    fixture.stage(&owner, true);
    assert!(owner.canonical_dispatched_runs().expect("no dispatch").is_empty());
    owner.clear_turn("thread:one", "turn:one").expect("original safe cleanup");
    let state: serde_json::Value = serde_json::from_slice(&fixture.state_bytes()).expect("stored state");
    assert_eq!(state["schema"], 2);
    assert!(state.get("canonical_runs").is_none());
    drop(owner);
    assert!(fixture.open().canonical_dispatched_runs().expect("reopened stage").is_empty());
}

#[test]
fn actual_durable_attempt_reopens_indeterminate_with_checkpoint_provenance_and_no_redispatch() {
    let fixture = Fixture::new();
    let owner = fixture.open();
    fixture.stage(&owner, true);
    owner.record_dispatch(fixture.dispatch()).expect("original dispatch writer");
    drop(owner);
    let reopened = fixture.open();
    let before = fixture.state_bytes();
    let checkpoint = fixture.recovery(&reopened);
    assert_eq!(checkpoint.revision, 2, "this is the durable ContextAttached checkpoint");
    let mut runs = coordinator();
    let recovered = runs.recover_canonical_checkpoint(checkpoint.clone()).expect("cold recovery");
    assert_eq!(recovered.phase, RunPhase::Indeterminate);
    assert_eq!(recovered.revision, 3, "one new recovery transition, not a lost-dispatch revision claim");
    assert_eq!(recovered.generation, fixture.record.snapshot.generation);
    assert!(!recovered.terminal_observed);
    let again = runs.recover_canonical_checkpoint(checkpoint).expect("idempotent reconciliation");
    assert!(again.idempotent);
    assert_eq!(again.phase, recovered.phase);
    assert_eq!(again.revision, recovered.revision);
    assert!(runs.mark_dispatched(6, &recovered.run_id, recovered.revision).is_err());
    assert_eq!(fixture.state_bytes(), before, "recovery is observational");
    assert!(reopened.clear_turn("thread:one", "turn:one").is_err());
}

#[test]
fn post_rename_dispatch_ack_loss_reopens_the_canonical_link_instead_of_inventing_absence() {
    let fixture = Fixture::new();
    let owner = fixture.open();
    fixture.stage(&owner, true);
    owner.fail_directory_sync_after_rename_once();
    assert!(owner.record_dispatch(fixture.dispatch()).is_err());
    assert!(owner.requires_reopen());
    assert!(owner.canonical_dispatched_runs().is_err());
    drop(owner);
    let reopened = fixture.open();
    let recovered = coordinator().recover_canonical_checkpoint(fixture.recovery(&reopened))
        .expect("unknown commit recovered from actual original bytes");
    assert_eq!(recovered.phase, RunPhase::Indeterminate);
    assert!(reopened.dispatch_record("attempt:one").expect("actual write-ahead record").is_some());
}

#[test]
fn recovery_rejects_changed_publication_chain_record_and_canonical_snapshot() {
    let fixture = Fixture::new();
    let owner = fixture.open();
    fixture.stage(&owner, true);
    owner.record_dispatch(fixture.dispatch()).expect("actual attempt");
    let observed = owner.canonical_dispatched_runs().expect("history").pop().expect("one run");
    for field in 0..3 {
        let mut publication = fixture.publication.clone();
        match field {
            0 => publication.sequence += 1,
            1 => publication.record_digest = digest("another record"),
            _ => publication.chain_digest = digest("another chain"),
        }
        assert!(observed.verified_checkpoint(&fixture.record, &publication).is_err());
    }
    let mut record = fixture.record.clone();
    record.snapshot.fence_digest = digest("another generation fence");
    assert!(observed.verified_checkpoint(&record, &fixture.publication).is_err());
    let checkpoint = fixture.recovery(&owner);
    let mut runs = coordinator();
    runs.recover_canonical_checkpoint(checkpoint.clone()).expect("first original projection");
    let mut changed = checkpoint;
    changed.snapshot.body_digest = digest("another canonical body").to_string();
    assert!(runs.recover_canonical_checkpoint(changed).is_err());
}

#[test]
fn reconciliation_preserves_a_live_context_or_dispatch_revision() {
    let fixture = Fixture::new();
    let checkpoint = fixture.checkpoint.recovery();
    let mut runs = coordinator();
    let snapshot = checkpoint.snapshot.clone();
    let admitted = runs.start_run(1, snapshot.clone()).expect("original run admission");
    let attached = runs.attach_context(2, admitted.revision, crate::ContextAttachment {
        run_id: snapshot.run_id.clone(), request_digest: snapshot.request_digest,
        objective_digest: snapshot.objective_digest, body_digest: snapshot.body_digest,
        artifact_set_digest: snapshot.artifact_set_digest, authority_epoch: snapshot.authority_epoch,
        generation: snapshot.generation, fence_digest: snapshot.fence_digest, deadline_ms: snapshot.deadline_ms,
        context_digest: checkpoint.context_digest.clone(),
        compilation_receipt_digest: checkpoint.compilation_receipt_digest.clone(),
    }).expect("original Context owner");
    let observed = runs.recover_canonical_checkpoint(checkpoint.clone()).expect("still-live observation");
    assert_eq!(observed.phase, RunPhase::ContextAttached);
    assert_eq!(observed.revision, attached.revision);
    assert!(observed.idempotent);
    let dispatched = runs.mark_dispatched(3, &attached.run_id, attached.revision).expect("original dispatch boundary");
    let observed = runs.recover_canonical_checkpoint(checkpoint).expect("live dispatch observation");
    assert_eq!(observed.phase, RunPhase::Dispatched);
    assert_eq!(observed.revision, dispatched.revision);
}

#[test]
fn actual_provider_delivery_does_not_turn_cold_objective_recovery_into_task_success() {
    let fixture = Fixture::new();
    let owner = fixture.open();
    fixture.stage(&owner, true);
    let dispatch = fixture.dispatch();
    owner.record_dispatch(dispatch.clone()).expect("actual attempt");
    owner.record(PromptRuntimeTerminalRecordV1 {
        compilation_id: dispatch.compilation_id.clone(), context_attachment_digest: dispatch.context_attachment_digest,
        context_payload_digest: dispatch.context_payload_digest, source_binding_digest: dispatch.source_binding_digest,
        thread_id: dispatch.thread_id.clone(), turn_id: dispatch.turn_id.clone(), attempt_id: dispatch.attempt_id.clone(),
        request_binding_id: dispatch.request_binding_id.clone(), provider_request_digest: dispatch.provider_request_digest,
        outcome: PromptRuntimeTerminalOutcomeV1::Delivered, end_turn: Some(true), terminal_reason_code: None,
        delivery_observation: Some(PromptDeliveryObservationV1 {
            compilation_id: dispatch.compilation_id, provider_request_digest: dispatch.provider_request_digest,
            delivered: true, rejected_reason: None, observed_token_positions: None, truncation_observed: false,
        }), observed_unix_ms: 10,
    }).expect("original actual terminal writer");
    assert_eq!(owner.staged_count().expect("completed original stage"), 0);
    drop(owner);
    let reopened = fixture.open();
    let recovered = coordinator().recover_canonical_checkpoint(fixture.recovery(&reopened)).expect("historical join");
    assert_eq!(recovered.phase, RunPhase::Indeterminate);
    assert!(!recovered.terminal_observed);
    assert_eq!(reopened.terminal_record("attempt:one").expect("unchanged original evidence")
        .expect("terminal retained").outcome, PromptRuntimeTerminalOutcomeV1::Delivered);
}
