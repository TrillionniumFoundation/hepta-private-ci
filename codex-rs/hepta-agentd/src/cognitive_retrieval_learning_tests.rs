use super::*;

use std::assert_eq;

use std::fs::File;
use std::fs::OpenOptions;

use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_memory_retrieval::RetrievalAssignmentCompletenessV1;
use codex_hepta_memory_retrieval::RetrievalAssignmentObservationV1;
use codex_hepta_memory_retrieval::RetrievalCandidateIdentityV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000141").expect("owner")
}

fn trusted(
    name: &str,
    controller: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
) -> TrustedLearningSignerV1 {
    let key = SigningKey::from_bytes(&[seed; 32]);
    TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(&format!("{name}-credential")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: digest("scope"),
            authority_epoch: 7,
            authenticated_at: 10,
            expires_at: 100,
        },
        controller_id: id(controller),
        verifying_key: key.verifying_key().to_bytes(),
        roles: vec![role],
        revoked_at: None,
    }
}

pub(crate) fn activated_trust() -> ActivatedLearningTrustV1 {
    let trust = LearningEvidenceTrustV1 {
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        signers: vec![
            trusted(
                "generator",
                "generator-controller",
                /*seed*/ 1,
                LearningEvidenceRoleV1::Generator,
            ),
            trusted(
                "observer",
                "observer-controller",
                /*seed*/ 2,
                LearningEvidenceRoleV1::Observer,
            ),
            trusted(
                "allocator",
                "allocator-controller",
                /*seed*/ 3,
                LearningEvidenceRoleV1::CreditAllocator,
            ),
            trusted(
                "evaluator",
                "evaluator-controller",
                /*seed*/ 4,
                LearningEvidenceRoleV1::Evaluator,
            ),
            trusted(
                "privacy-owner",
                "privacy-controller",
                /*seed*/ 5,
                LearningEvidenceRoleV1::UnlearningAuthority,
            ),
        ],
    };
    let key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("trust-distribution"),
            generation: 1,
            effective_at: 20,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: 15,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = key
        .sign(&signed.signing_bytes().expect("signing bytes"))
        .to_bytes();
    activate_learning_trust(&root, signed, /*previous*/ None, /*now*/ 50).expect("activate trust")
}

pub(crate) fn observation(label: &str) -> RetrievalAssignmentObservationV1 {
    let candidate = RetrievalCandidateIdentityV1 {
        record_id: id("memory:1"),
        record_revision: Revision::new(/*value*/ 1).expect("revision"),
        record_digest: digest("record"),
    };
    let mut value = RetrievalAssignmentObservationV1 {
        cue_digest: digest("cue"),
        policy_digest: digest("policy"),
        source_completeness_digest: digest("source-complete"),
        candidate_union_digest: digest("union"),
        recall_packet_digest: digest(label),
        enumerated_candidates: vec![candidate.clone()],
        legal_candidates: vec![candidate.clone()],
        selected_candidates: vec![candidate],
        omitted_by_policy_limits: 0,
        completeness: RetrievalAssignmentCompletenessV1::Complete,
        assignment_propensity: ProbabilityQ32::ONE,
        observation_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    value.observation_digest = value.compute_observation_digest();
    value.validate().expect("observation");
    value
}

pub(super) fn open_directory_for_sync(path: &std::path::Path) -> std::io::Result<File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;

        const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
        const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
        // LedgerWriter still verifies and synchronizes this actual directory.
        let directory = OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(path)?;
        assert!(directory.metadata()?.is_dir());
        Ok(directory)
    }
    #[cfg(not(windows))]
    {
        File::open(path)
    }
}

pub(crate) fn sink() -> (tempfile::TempDir, CognitiveRetrievalLearningSink) {
    sink_with_capacity(128)
}

pub(crate) fn sink_with_capacity(
    max_records: usize,
) -> (tempfile::TempDir, CognitiveRetrievalLearningSink) {
    sink_with_binding(max_records, digest("agentd-retrieval-learning"))
}

pub(crate) fn sink_with_binding(
    max_records: usize,
    binding: Digest32,
) -> (tempfile::TempDir, CognitiveRetrievalLearningSink) {
    let (directory, sink, _probes) = sink_with_binding_and_file_probes(max_records, binding);
    (directory, sink)
}

pub(crate) fn sink_with_file_probes(
    max_records: usize,
) -> (
    tempfile::TempDir,
    CognitiveRetrievalLearningSink,
    LedgerFileProbes,
) {
    sink_with_binding_and_file_probes(max_records, digest("agentd-retrieval-learning"))
}

fn sink_with_binding_and_file_probes(
    max_records: usize,
    binding: Digest32,
) -> (
    tempfile::TempDir,
    CognitiveRetrievalLearningSink,
    LedgerFileProbes,
) {
    let temp = tempfile::tempdir().expect("temp");
    let ledger_path = temp.path().join("learning.ledger");
    let witness_path = temp.path().join("learning.witness");
    let ledger_file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&ledger_path)
        .expect("ledger file");
    let witness_file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&witness_path)
        .expect("witness file");
    let probes = LedgerFileProbes {
        ledger: ledger_file.try_clone().expect("ledger probe"),
        witness: witness_file.try_clone().expect("witness probe"),
    };
    let ledger =
        DurableLedger::create(ledger_file, binding, /*max_records*/ max_records).expect("ledger");
    let witness = LedgerWitnessStore::create(witness_file, binding).expect("witness");
    let ledger_directory = open_directory_for_sync(temp.path()).expect("ledger directory");
    let witness_directory = open_directory_for_sync(temp.path()).expect("witness directory");
    let writer = LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &ledger_directory,
        &witness_directory,
    )
    .expect("product writer");
    (temp, CognitiveRetrievalLearningSink::new(writer), probes)
}

pub(crate) struct LedgerFileProbes {
    ledger: File,
    witness: File,
}

impl LedgerFileProbes {
    pub(crate) fn bytes(&self, sink: &CognitiveRetrievalLearningSink) -> (Vec<u8>, Vec<u8>) {
        // The probes share the original owners' file positions. Serialize each
        // full read with the writer and restore both positions before release.
        sink.learning
            .with_writer(|_writer| {
                (
                    Self::file_bytes(&self.ledger),
                    Self::file_bytes(&self.witness),
                )
            })
            .expect("test writer")
    }

    fn file_bytes(mut file: &File) -> Vec<u8> {
        use std::io::Read;
        use std::io::Seek;
        use std::io::SeekFrom;

        let offset = file.stream_position().expect("owner position");
        file.rewind().expect("rewind owner probe");
        let mut bytes = Vec::new();
        let result = file.read_to_end(&mut bytes);
        file.seek(SeekFrom::Start(offset))
            .expect("restore owner position");
        result.expect("read original owner bytes");
        bytes
    }
}

impl CognitiveRetrievalLearningSink {
    pub(crate) fn durable_bytes_for_test(&self) -> (Vec<u8>, Vec<u8>) {
        self.learning
            .with_writer(codex_hepta_learning_ledger::LedgerWriter::durable_bytes_for_qualification)
            .expect("original retrieval writer")
            .expect("actual locked retrieval owner bytes")
    }

    pub(crate) fn truncate_witness_for_test(&self, length: u64) {
        self.learning
            .with_writer(|writer| writer.truncate_witness_for_qualification(length))
            .expect("original retrieval writer")
            .expect("inject actual short witness through its owner");
    }

    pub(crate) fn append_attempt_count(&self) -> usize {
        self.append_attempts.load(Ordering::SeqCst)
    }

    pub(crate) fn snapshot_for_test(&self) -> codex_hepta_learning_ledger::LedgerSnapshot {
        self.learning
            .with_writer(|writer| writer.snapshot())
            .expect("test writer")
            .expect("test ledger snapshot")
    }

    pub(crate) fn witness_for_test(&self) -> codex_hepta_learning_ledger::LedgerWitnessFrontier {
        self.learning
            .with_writer(|writer| writer.witness_frontier())
            .expect("test writer")
            .expect("test witness")
    }

    pub(crate) fn pause_next_append(&self) -> RetrievalAppendPauseControl {
        let (entered, enter_receiver) = std::sync::mpsc::sync_channel(1);
        let (release_sender, release) = std::sync::mpsc::sync_channel(1);
        let (completed, complete_receiver) = std::sync::mpsc::sync_channel(1);
        let mut slot = self.append_pause.lock().expect("test append pause");
        assert!(slot.is_none(), "one append pause at a time");
        *slot = Some(RetrievalAppendPause {
            entered,
            release,
            completed,
        });
        RetrievalAppendPauseControl {
            entered: enter_receiver,
            release: release_sender,
            completed: complete_receiver,
        }
    }
}

#[test]
fn same_rpc_and_observation_replays_idempotently() {
    let (_temp, sink) = sink();
    let observation = observation("packet");
    let first = sink
        .append(
            &owner(),
            /*body_generation*/ 1,
            /*request_id*/ 77,
            &observation,
        )
        .expect("first append");
    let second = sink
        .append(
            &owner(),
            /*body_generation*/ 1,
            /*request_id*/ 77,
            &observation,
        )
        .expect("replay");
    assert_eq!(first.disposition, AppendDisposition::Appended);
    assert_eq!(second.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(first.event_digest, second.event_digest);
    let snapshot = sink
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("lock")
        .expect("snapshot");
    assert_eq!(snapshot.records().len(), 1);
}

#[test]
fn same_rpc_with_different_assignment_is_identity_conflict() {
    let (_temp, sink) = sink();
    sink.append(
        &owner(),
        /*body_generation*/ 1,
        /*request_id*/ 88,
        &observation("packet-a"),
    )
    .expect("first append");
    assert!(
        sink.append(
            &owner(),
            /*body_generation*/ 1,
            /*request_id*/ 88,
            &observation("packet-b")
        )
        .is_err()
    );
    let snapshot = sink
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("lock")
        .expect("snapshot");
    assert_eq!(snapshot.records().len(), 1);
}

#[test]
fn different_rpc_ids_create_distinct_assignment_records() {
    let (_temp, sink) = sink();
    let observation = observation("packet");
    sink.append(
        &owner(),
        /*body_generation*/ 1,
        /*request_id*/ 1,
        &observation,
    )
    .expect("first");
    sink.append(
        &owner(),
        /*body_generation*/ 1,
        /*request_id*/ 2,
        &observation,
    )
    .expect("second");
    let snapshot = sink
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("lock")
        .expect("snapshot");
    assert_eq!(snapshot.records().len(), 2);
}

#[test]
fn historical_assignment_retry_keeps_original_predecessor_after_later_appends() {
    let (_temp, sink) = sink();
    let observation = observation("packet");
    let first = sink
        .append(
            &owner(),
            /*body_generation*/ 1,
            /*request_id*/ 1,
            &observation,
        )
        .expect("first");
    for request in 2..=64 {
        sink.append(&owner(), /*body_generation*/ 1, request, &observation)
            .expect("later");
    }
    let before = sink
        .learning
        .with_writer(|writer| writer.witness_frontier())
        .expect("lock")
        .expect("frontier");
    let retry = sink
        .append(
            &owner(),
            /*body_generation*/ 1,
            /*request_id*/ 1,
            &observation,
        )
        .expect("historical retry");
    assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(retry.sequence, first.sequence);
    assert_eq!(retry.event_digest, first.event_digest);
    assert_eq!(retry.chain_digest, first.chain_digest);
    sink.learning
        .with_writer(|writer| {
            assert_eq!(writer.witness_frontier().expect("frontier"), before);
            assert_eq!(writer.snapshot().expect("snapshot").records().len(), 64);
        })
        .expect("lock");
}

#[test]
fn indexed_historical_identity_does_not_accept_changed_assignment() {
    let (_temp, sink) = sink();
    sink.append(
        &owner(),
        /*body_generation*/ 1,
        /*request_id*/ 1,
        &observation("packet-a"),
    )
    .expect("first");
    sink.append(
        &owner(),
        /*body_generation*/ 1,
        /*request_id*/ 2,
        &observation("packet-b"),
    )
    .expect("later");
    let before = sink
        .learning
        .with_writer(|writer| writer.witness_frontier())
        .expect("lock")
        .expect("frontier");
    assert!(
        sink.append(
            &owner(),
            /*body_generation*/ 1,
            /*request_id*/ 1,
            &observation("replacement")
        )
        .is_err()
    );
    sink.learning
        .with_writer(|writer| {
            assert_eq!(writer.witness_frontier().expect("frontier"), before);
            assert_eq!(writer.snapshot().expect("snapshot").records().len(), 2);
        })
        .expect("lock");
}

#[tokio::test]
async fn shared_adapter_replays_exact_assignment_after_signed_owner_progress() {
    use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
    use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
    use crate::intuition_policy::shared_terminal_runtime_tests::support::decision;

    let fixture = Fixture::new(WitnessMode::Writable).await;
    let sink = CognitiveRetrievalLearningSink::from_shared(Arc::clone(&fixture.learning));
    assert!(Arc::ptr_eq(&sink.learning, &fixture.learning));
    let observation = observation("shared-original");
    let first = sink
        .append(&fixture.identity.agent_id, 1, 77, &observation)
        .expect("shared assignment");
    let later = decision("shared-owner-later");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &codex_hepta_learning_ledger::decision_signing_payload_v2(&later).expect("payload"),
    );
    fixture
        .learning
        .with_writer(|writer| {
            writer.append_decision(first.chain_digest, later, &evidence, fixture.signing.now)
        })
        .expect("original sink")
        .expect("original signed Decision");
    let before = fixture
        .learning
        .with_writer(|writer| {
            (
                writer.snapshot().expect("snapshot"),
                writer.witness_frontier().expect("witness"),
            )
        })
        .expect("original writer");
    let bytes_before = ["ledger", "witness"].map(|name| {
        std::fs::read(fixture.root.path().join("learning").join(name)).expect("original bytes")
    });
    let replay = sink
        .append(&fixture.identity.agent_id, 1, 77, &observation)
        .expect("exact replay");
    assert_eq!(
        replay,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..first
        }
    );
    assert!(
        sink.append(
            &fixture.identity.agent_id,
            1,
            77,
            &self::observation("changed")
        )
        .is_err()
    );
    assert_eq!(
        fixture
            .learning
            .with_writer(|writer| (
                writer.snapshot().expect("snapshot"),
                writer.witness_frontier().expect("witness"),
            ))
            .expect("original writer"),
        before
    );
    assert_eq!(
        ["ledger", "witness"].map(|name| std::fs::read(
            fixture.root.path().join("learning").join(name)
        )
        .expect("unchanged bytes")),
        bytes_before
    );
}

#[tokio::test]
async fn shared_adapter_error_does_not_erase_record_after_real_witness_failure() {
    use crate::SharedTerminalRuntimeReplyV1 as Reply;
    use crate::SharedTerminalRuntimeRequestV1 as Request;
    use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
    use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;

    let mut fixture = Fixture::new(WitnessMode::ReadOnly).await;
    let sink = CognitiveRetrievalLearningSink::from_shared(Arc::clone(&fixture.learning));
    let original = observation("witness-failure");
    let witness_before =
        std::fs::read(fixture.root.path().join("learning/witness")).expect("original witness");
    // The legacy String deliberately remains an error, not a no-commit claim
    // or a structured ACK. Inspect the original writer and actual files below.
    assert!(
        sink.append(&fixture.identity.agent_id, 1, 78, &original)
            .is_err()
    );
    let stored = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("original writer")
        .expect("actual durable record");
    assert_eq!(stored.records().len(), 1);
    assert!(matches!(
        &stored.records()[0].event,
        LedgerEvent::RetrievalAssignment(_)
    ));
    assert!(
        fixture
            .learning
            .with_writer(|writer| writer.witness_frontier())
            .expect("original writer")
            .is_err()
    );
    let ledger_after =
        std::fs::read(fixture.root.path().join("learning/ledger")).expect("committed ledger bytes");
    assert_eq!(
        std::fs::read(fixture.root.path().join("learning/witness")).expect("unadvanced witness"),
        witness_before
    );
    assert!(
        sink.append(&fixture.identity.agent_id, 1, 78, &original)
            .is_err()
    );
    assert_eq!(
        std::fs::read(fixture.root.path().join("learning/ledger")).expect("no second record"),
        ledger_after
    );
    fixture
        .state
        .mark_app_server_ready()
        .expect("fixture readiness");
    let task = fixture.start();
    let Reply::Snapshot(observed) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("same native owner readback")
    else {
        panic!("snapshot");
    };
    assert_eq!(*observed, stored);
    fixture.cancellation.cancel();
    task.await.expect("join owner").expect("clean exit");
}

// Used by the legacy-format coexistence regression. Read the actual writer
// snapshot; no fixture callback stands in for a durable ledger append.
pub(crate) fn only_assignment(
    sink: &CognitiveRetrievalLearningSink,
) -> codex_hepta_learning_ledger::RetrievalAssignmentFact {
    let writer = sink.learning.lock_writer_for_test().expect("writer lock");
    let snapshot = writer.snapshot().expect("durable snapshot");
    pretty_assertions::assert_eq!(snapshot.records().len(), 1);
    let LedgerEvent::RetrievalAssignment(assignment) = &snapshot.records()[0].event else {
        panic!("expected one actual retrieval assignment");
    };
    assignment.clone()
}

#[path = "cognitive_retrieval_recording_tests.rs"]
mod recording;
