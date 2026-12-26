//! Exercise the owner read boundary against real ledger and witness files.
//! Fixture keys and private administrative event seeding are test-only.

use super::*;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::ProbabilityQ32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use crate::AuthenticatedPrincipalV1;
use crate::CandidateSetCompleteness;
use crate::DurableLedger;
use crate::LearningEvidenceRoleV1;
use crate::LearningEvidenceTrustV1;
use crate::LearningTrustDistributionV1;
use crate::LearningTrustRootV1;
use crate::LedgerRecovery;
use crate::LedgerWitnessStore;
use crate::Revocation;
use crate::SignedLearningTrustDistributionV1;
use crate::TrustedLearningSignerV1;
use crate::UnlearningLineageEventV1;
use crate::activate_learning_trust;
use crate::production::LedgerBackend;

#[track_caller]
fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn trust() -> crate::ActivatedLearningTrustV1 {
    let root_key = SigningKey::from_bytes(&[91; 32]);
    let signer_key = SigningKey::from_bytes(&[92; 32]);
    let scope = digest("retrieval-projection-scope");
    let root = LearningTrustRootV1 {
        root_id: id("retrieval-projection-root"),
        scope_digest: scope,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("retrieval-projection-trust"),
            generation: 1,
            effective_at: 20,
            trust: LearningEvidenceTrustV1 {
                scope_digest: scope,
                objective_digest: digest("objective"),
                authority_epoch: 7,
                signers: vec![TrustedLearningSignerV1 {
                    principal: AuthenticatedPrincipalV1 {
                        principal_id: id("retrieval-projection-generator"),
                        credential_chain_digest: digest("credential"),
                        signing_key_digest: Digest32::of_bytes(
                            &signer_key.verifying_key().to_bytes(),
                        ),
                        scope_digest: scope,
                        authority_epoch: 7,
                        authenticated_at: 10,
                        expires_at: 100,
                    },
                    controller_id: id("retrieval-projection-controller"),
                    verifying_key: signer_key.verifying_key().to_bytes(),
                    roles: vec![LearningEvidenceRoleV1::Generator],
                    revoked_at: None,
                }],
            },
        },
        root_id: root.root_id.clone(),
        issued_at: 15,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();
    must(activate_learning_trust(
        &root, signed, /*previous*/ None, /*now*/ 50,
    ))
}

static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture {
    root: PathBuf,
    binding: Digest32,
}

impl Fixture {
    fn new(binding_name: &str) -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-retrieval-projection-{}-{serial}",
            std::process::id()
        ));
        must(fs::create_dir(&root));
        must(File::create(root.join("ledger")));
        must(File::create(root.join("witness")));
        Self {
            root,
            binding: digest(binding_name),
        }
    }

    fn file(&self, name: &str) -> File {
        must(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(self.root.join(name)),
        )
    }

    fn directory(&self) -> File {
        #[cfg(windows)]
        {
            use std::os::windows::fs::OpenOptionsExt;
            must(
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .custom_flags(0x0200_0000)
                    .open(&self.root),
            )
        }
        #[cfg(not(windows))]
        must(File::open(&self.root))
    }

    fn writer(&self) -> LedgerWriter {
        let ledger = must(DurableLedger::create(
            self.file("ledger"),
            self.binding,
            /*max_records*/ 64,
        ));
        let witness = must(LedgerWitnessStore::create(
            self.file("witness"),
            self.binding,
        ));
        let directory = self.directory();
        must(LedgerWriter::from_durable(
            ledger,
            witness,
            trust(),
            &directory,
            &directory,
        ))
    }

    fn reopen(&self, witness_file: File) -> LedgerWriter {
        let witness = must(LedgerWitnessStore::recover(witness_file, self.binding));
        let frontier = must(witness.frontier());
        let recovery = if frontier.anchor.sequence == 0 {
            LedgerRecovery::Unacknowledged
        } else {
            LedgerRecovery::Acknowledged(frontier.anchor)
        };
        let ledger = must(DurableLedger::recover(
            self.file("ledger"),
            self.binding,
            /*max_records*/ 64,
            recovery,
        ));
        let directory = self.directory();
        must(LedgerWriter::from_durable(
            ledger,
            witness,
            trust(),
            &directory,
            &directory,
        ))
    }

    fn bytes(&self, writer: &mut LedgerWriter) -> (Vec<u8>, Vec<u8>) {
        let LedgerBackend::Durable(ledger) = &mut writer.backend else {
            panic!("retrieval projection fixture requires a durable ledger");
        };
        (
            must(ledger.bytes_for_test()),
            must(writer.witness.bytes_for_test()),
        )
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

fn assignment() -> RetrievalAssignmentFact {
    RetrievalAssignmentFact {
        record_id: id("retrieval-projection-assignment"),
        episode_id: id("retrieval-projection-episode"),
        cue_digest: digest("cue"),
        policy_digest: digest("policy"),
        source_completeness_digest: digest("source-completeness"),
        candidate_union_digest: digest("candidate-union"),
        recall_packet_digest: digest("recall-packet"),
        enumerated_candidate_digests: vec![digest("memory-candidate")],
        legal_candidate_indices: vec![0],
        selected_candidate_indices: vec![0],
        delivered_candidate_indices: vec![0],
        context_exposed: true,
        published_context_digest: Some(digest("published-context")),
        omitted_by_policy_limits: 0,
        assignment_propensity: ProbabilityQ32::ONE,
        downstream_policy_digest: None,
        delivery_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: digest("retrieval-support"),
    }
}

#[test]
fn witnessed_projection_is_read_only_and_survives_owner_reopen() {
    let fixture = Fixture::new("owner");
    let mut writer = fixture.writer();
    let assignment = assignment();
    let append = must(writer.append_retrieval_assignment_current(assignment.clone()));
    let records = must(writer.records());
    let witness = must(writer.witness_frontier());
    let before = fixture.bytes(&mut writer);
    for _ in 0..3 {
        let view = must(writer.current_retrieval_assignment(
            fixture.binding,
            &assignment.record_id,
            append.event_digest,
        ));
        assert_eq!(
            (
                view.ledger_binding_digest(),
                view.record(),
                view.assignment(),
                view.witness()
            ),
            (fixture.binding, &records[0], &assignment, witness),
        );
    }
    assert_eq!(fixture.bytes(&mut writer), before);
    assert!(
        writer
            .verify_active_decision_binding(&assignment.record_id, &assignment.episode_id)
            .is_err()
    );
    drop(writer);
    let mut writer = fixture.reopen(fixture.file("witness"));
    let view = must(writer.current_retrieval_assignment(
        fixture.binding,
        &assignment.record_id,
        append.event_digest,
    ));
    assert_eq!((view.record(), view.witness()), (&records[0], witness));
    assert_eq!(fixture.bytes(&mut writer), before);
}

#[test]
fn foreign_binding_refuses_even_identical_durable_assignment_events() {
    let first = Fixture::new("first-owner");
    let second = Fixture::new("second-owner");
    let mut a = first.writer();
    let mut b = second.writer();
    let assignment = assignment();
    let aa = must(a.append_retrieval_assignment_current(assignment.clone()));
    let bb = must(b.append_retrieval_assignment_current(assignment.clone()));
    assert_eq!(aa.event_digest, bb.event_digest);
    let before = second.bytes(&mut b);
    assert!(
        b.current_retrieval_assignment(first.binding, &assignment.record_id, aa.event_digest)
            .is_err()
    );
    let view = must(b.current_retrieval_assignment(
        second.binding,
        &assignment.record_id,
        bb.event_digest,
    ));
    assert_eq!(view.ledger_binding_digest(), second.binding);
    assert_eq!(second.bytes(&mut b), before);
}

#[test]
fn wrong_digest_missing_record_and_wrong_event_kind_do_not_write() {
    let fixture = Fixture::new("selectors");
    let mut writer = fixture.writer();
    let assignment = assignment();
    let append = must(writer.append_retrieval_assignment_current(assignment.clone()));
    let before = fixture.bytes(&mut writer);
    for (binding, record, event) in [
        (
            Digest32::ZERO,
            assignment.record_id.clone(),
            append.event_digest,
        ),
        (
            fixture.binding,
            assignment.record_id.clone(),
            Digest32::ZERO,
        ),
        (
            fixture.binding,
            assignment.record_id.clone(),
            digest("wrong-event"),
        ),
        (fixture.binding, id("absent-record"), append.event_digest),
    ] {
        assert!(
            writer
                .current_retrieval_assignment(binding, &record, event)
                .is_err()
        );
        assert_eq!(fixture.bytes(&mut writer), before);
    }
    // Seed a real administrative event through the existing private owner commit.
    // No untyped production append entry point is added by this test.
    let revoked = must(writer.commit(
        append.chain_digest,
        LedgerEvent::Revocation(Revocation {
            record_id: id("selector-revocation"),
            target_record_id: assignment.record_id,
            authority_id: id("fixture-administrator"),
            reason_digest: digest("withdrawal"),
        }),
    ));
    let before = fixture.bytes(&mut writer);
    assert!(matches!(
        writer.current_retrieval_assignment(
            fixture.binding,
            &id("selector-revocation"),
            revoked.event_digest,
        ),
        Err(ProductionLedgerError::Binding(
            "retrieval assignment record kind"
        )),
    ));
    assert_eq!(fixture.bytes(&mut writer), before);
}

#[derive(Clone, Copy)]
enum Withdrawal {
    Revocation,
    Unlearning,
}

#[test]
fn revocation_and_unlearning_refuse_fresh_views_but_keep_historical_bytes() {
    for withdrawal in [Withdrawal::Revocation, Withdrawal::Unlearning] {
        let fixture = Fixture::new("withdrawal");
        let mut writer = fixture.writer();
        let assignment = assignment();
        let append = must(writer.append_retrieval_assignment_current(assignment.clone()));
        let historical = {
            let view = must(writer.current_retrieval_assignment(
                fixture.binding,
                &assignment.record_id,
                append.event_digest,
            ));
            view.record().clone()
        };
        let event = match withdrawal {
            Withdrawal::Revocation => LedgerEvent::Revocation(Revocation {
                record_id: id("revoke-assignment"),
                target_record_id: assignment.record_id.clone(),
                authority_id: id("fixture-administrator"),
                reason_digest: digest("withdrawal"),
            }),
            Withdrawal::Unlearning => LedgerEvent::UnlearningLineageV1(UnlearningLineageEventV1 {
                record_id: id("withdraw-assignment"),
                lineage_id: id("withdrawal-lineage"),
                source_record_id: assignment.record_id.clone(),
                source_event_digest: append.event_digest,
                dataset_snapshot_id: id("fixture-dataset"),
                dataset_digest: digest("fixture-dataset"),
                artifact_id: id("fixture-artifact"),
                authority_id: id("fixture-administrator"),
                reason_digest: digest("withdrawal"),
                authentication_digest: digest("fixture-authentication"),
            }),
        };
        // Administrative admission is tested by the existing writer suite.
        // Here its real durable/core state transition precedes the read boundary.
        must(writer.commit(append.chain_digest, event));
        let before = fixture.bytes(&mut writer);
        assert!(
            writer
                .current_retrieval_assignment_from_receipt(&assignment.record_id, &append)
                .is_err()
        );
        assert!(
            writer
                .current_retrieval_assignment(
                    fixture.binding,
                    &assignment.record_id,
                    append.event_digest,
                )
                .is_err()
        );
        assert_eq!(must(writer.records())[0], historical);
        assert_eq!(fixture.bytes(&mut writer), before);
        drop(writer);
        let mut writer = fixture.reopen(fixture.file("witness"));
        assert!(
            writer
                .current_retrieval_assignment(
                    fixture.binding,
                    &assignment.record_id,
                    append.event_digest,
                )
                .is_err()
        );
        assert_eq!(fixture.bytes(&mut writer), before);
    }
}

#[test]
fn real_witness_failure_is_never_repaired_by_projection_or_recovery_read() {
    let fixture = Fixture::new("unacknowledged");
    drop(fixture.writer());
    let mut writer = fixture.reopen(fixture.file("witness"));
    // Recover and sync through the writable owner before injecting the real
    // read-only append failure. Windows requires write access for recovery sync.
    writer
        .witness
        .use_append_file_for_test(must(File::open(fixture.root.join("witness"))));
    let assignment = assignment();
    let append = match writer.append_retrieval_assignment_current(assignment.clone()) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("expected real read-only witness failure: {other:?}"),
    };
    let before = fixture.bytes(&mut writer);
    assert!(
        writer
            .current_retrieval_assignment_from_receipt(&assignment.record_id, &append)
            .is_err()
    );
    assert!(
        writer
            .current_retrieval_assignment(
                fixture.binding,
                &assignment.record_id,
                append.event_digest,
            )
            .is_err()
    );
    assert_eq!(fixture.bytes(&mut writer), before);
    drop(writer);
    let mut writer = fixture.reopen(fixture.file("witness"));
    writer
        .witness
        .use_append_file_for_test(must(File::open(fixture.root.join("witness"))));
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 0);
    assert!(matches!(
        writer.current_retrieval_assignment_from_receipt(&assignment.record_id, &append),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert!(matches!(
        writer.current_retrieval_assignment(
            fixture.binding,
            &assignment.record_id,
            append.event_digest
        ),
        Err(ProductionLedgerError::WitnessLag),
    ));
    assert_eq!(fixture.bytes(&mut writer), before);
}

#[test]
fn empty_ack_remains_an_unexposed_assignment_without_decision_or_reward() {
    let fixture = Fixture::new("empty-ack");
    let mut writer = fixture.writer();
    let mut assignment = assignment();
    assignment.delivered_candidate_indices.clear();
    assignment.context_exposed = false;
    assignment.published_context_digest = None;
    let append = must(writer.append_retrieval_assignment_current(assignment.clone()));
    let before = fixture.bytes(&mut writer);
    let view = must(writer.current_retrieval_assignment(
        fixture.binding,
        &assignment.record_id,
        append.event_digest,
    ));
    assert_eq!(view.assignment(), &assignment);
    assert!(
        writer
            .verify_active_decision_binding(&assignment.record_id, &assignment.episode_id)
            .is_err()
    );
    assert_eq!(must(writer.records()).len(), 1);
    assert_eq!(fixture.bytes(&mut writer), before);
}

#[test]
fn original_append_receipt_selects_its_row_and_never_substitutes_the_current_tail() {
    let fixture = Fixture::new("original-append-selector");
    let mut writer = fixture.writer();
    let first = assignment();
    let receipt = must(writer.append_retrieval_assignment_current(first.clone()));
    let mut second = assignment();
    second.record_id = id("another-assignment");
    second.episode_id = id("another-episode");
    let later = must(writer.append_retrieval_assignment_current(second));
    let before = fixture.bytes(&mut writer);
    let view = must(writer.current_retrieval_assignment_from_receipt(&first.record_id, &receipt));
    assert_eq!(view.record().sequence, receipt.sequence);
    assert_eq!(view.record().chain_digest, receipt.chain_digest);
    assert_eq!(view.witness().anchor.sequence, later.sequence.get());
    let mut wrong_sequence = receipt.clone();
    wrong_sequence.sequence = later.sequence;
    assert!(
        writer
            .current_retrieval_assignment_from_receipt(&first.record_id, &wrong_sequence)
            .is_err()
    );
    let mut wrong_chain = receipt.clone();
    wrong_chain.chain_digest = later.chain_digest;
    assert!(
        writer
            .current_retrieval_assignment_from_receipt(&first.record_id, &wrong_chain)
            .is_err()
    );
    assert_eq!(fixture.bytes(&mut writer), before);
}
