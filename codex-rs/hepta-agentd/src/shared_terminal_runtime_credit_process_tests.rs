//! A fresh libtest process reconciles an admitted Credit with no learning signer.
use super::*;
use std::io::Write;
use std::path::Path;
use std::process::Command;

use crate::NativeTerminalSignedOutcomeWireV1;

const SELECTOR: &str =
    "shared_terminal_runtime::credit_tests::process::lost_credit_reply_reopens_in_a_new_process";
const CHILD: &str = "HEPTA_TEST_CREDIT_READER_PIN";
const DONE: &str = "B04_CREDIT_READER historical=3 acknowledged=3 read_only=true";

#[derive(serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Proof {
    id: String,
    principal: String,
    trust: String,
    scope: String,
    objective: String,
    epoch: u64,
    issued: u64,
    expires: u64,
    payload: String,
    signature: Vec<u8>,
}

impl Proof {
    fn from_signed(s: &SignedLearningEvidenceV1) -> Self {
        Self {
            id: s.evidence_id.to_string(),
            principal: s.principal_id.to_string(),
            trust: s.trust_digest.to_string(),
            scope: s.scope_digest.to_string(),
            objective: s.objective_digest.to_string(),
            epoch: s.authority_epoch,
            issued: s.issued_at,
            expires: s.expires_at,
            payload: s.payload_digest.to_string(),
            signature: s.signature.to_vec(),
        }
    }

    fn signed(self, role: LearningEvidenceRoleV1) -> SignedLearningEvidenceV1 {
        SignedLearningEvidenceV1 {
            evidence_id: id(&self.id),
            principal_id: id(&self.principal),
            role,
            trust_digest: self.trust.parse().expect("trust"),
            scope_digest: self.scope.parse().expect("scope"),
            objective_digest: self.objective.parse().expect("objective"),
            authority_epoch: self.epoch,
            issued_at: self.issued,
            expires_at: self.expires,
            payload_digest: self.payload.parse().expect("payload"),
            signature: self
                .signature
                .as_slice()
                .try_into()
                .expect("signature length"),
        }
    }
}

// The qualification Decision has a fixed, already authenticated generator payload.
// Store the exact bytes and reject any drift in the fixture before reading the ledger.
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Intent {
    public: owners::QualificationTrust,
    trust_digest: String,
    decision_payload: Vec<u8>,
    generator: Proof,
    outcome_parent: String,
    signed: NativeTerminalSignedOutcomeWireV1,
    credit_parent: String,
    batch_id: String,
    target: String,
    credit: i64,
    allocator: Proof,
}

impl Intent {
    fn freeze(case: &Case) -> Self {
        assert_eq!(case.original.predecessor, Digest32::ZERO);
        assert_eq!(case.batch.allocations.len(), 1);
        assert!(case.batch.finalized);
        assert_eq!(case.batch.conservation_residual, FixedQ32::ZERO);
        assert_eq!(case.batch.episode_id, case.signed.outcome.episode_id);
        assert_eq!(case.batch.outcome_id, case.signed.outcome.outcome_id);
        assert_eq!(
            case.batch.support_digest,
            case.signed.outcome.support_digest
        );
        assert_eq!(Some(case.batch.terminal_outcome), case.signed.outcome.value);
        Self {
            public: case.public.clone(),
            trust_digest: case.trust.distribution_digest().to_string(),
            decision_payload: decision_signing_payload_v2(&case.original.decision)
                .expect("Decision"),
            generator: Proof::from_signed(&case.original.evidence),
            outcome_parent: case.outcome_parent.to_string(),
            signed: NativeTerminalSignedOutcomeWireV1::from_signed(&case.signed),
            credit_parent: case.predecessor.to_string(),
            batch_id: case.batch.batch_id.to_string(),
            target: case.batch.allocations[0].target_id.to_string(),
            credit: case.batch.allocations[0].credit.raw(),
            allocator: Proof::from_signed(&case.evidence),
        }
    }

    fn queries(self, signing: &Signing) -> [Request; 3] {
        let decision = owners::decision("native-capture").expect("qualification Decision");
        assert!(decision_signing_payload_v2(&decision).expect("payload") == self.decision_payload);
        let signed = self.signed.into_signed().expect("original Observer");
        let batch = CreditAllocationBatchV1 {
            batch_id: id(&self.batch_id),
            episode_id: signed.outcome.episode_id.clone(),
            outcome_id: signed.outcome.outcome_id.clone(),
            allocator: signing.principals[3].clone(),
            terminal_outcome: signed.outcome.value.expect("actual terminal value"),
            allocations: vec![CreditAllocationV1 {
                target_id: id(&self.target),
                credit: FixedQ32::from_raw(self.credit),
            }],
            conservation_residual: FixedQ32::ZERO,
            support_digest: signed.outcome.support_digest,
            finalized: true,
        };
        [
            Request::HistoricalDecision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision),
                evidence: Box::new(self.generator.signed(LearningEvidenceRoleV1::Generator)),
            },
            Request::HistoricalOutcome {
                predecessor: self.outcome_parent.parse().expect("Decision head"),
                outcome: Box::new(signed.outcome),
                evidence: Box::new(signed.outcome_evidence),
            },
            Request::HistoricalCredit {
                predecessor: self.credit_parent.parse().expect("Outcome head"),
                batch: Box::new(batch),
                evidence: Box::new(
                    self.allocator
                        .signed(LearningEvidenceRoleV1::CreditAllocator),
                ),
            },
        ]
    }
}

fn record_pin(records: impl IntoIterator<Item = (u64, Digest32, Digest32)>) -> String {
    let mut buf = Vec::new();
    for (sequence, event, chain) in records {
        buf.extend_from_slice(&sequence.to_be_bytes());
        buf.extend_from_slice(event.as_array());
        buf.extend_from_slice(chain.as_array());
    }
    Digest32::of_bytes(&buf).to_string()
}

async fn reader(pins: &str) {
    let mut fields = pins.split('/');
    let parent: u32 = fields.next().expect("parent").parse().expect("process");
    assert_ne!(parent, std::process::id());
    let input_pin = fields.next().expect("input pin");
    let head_pin = fields.next().expect("record pin");
    assert!(fields.next().is_none());
    let raw = std::fs::read("intent.json").expect("public intent");
    assert_eq!(Digest32::of_bytes(&raw).to_string(), input_pin);
    let intent: Intent = serde_json::from_slice(&raw).expect("qualification intent");
    let (trust, verifier) = intent
        .public
        .activate(owners::now_ms().expect("clock"))
        .expect("current trust admission");
    assert_eq!(trust.distribution_digest().to_string(), intent.trust_digest);
    let signing = Signing(verifier);
    let queries = intent.queries(&signing);
    let path = Path::new("learning");
    let binding = digest("native-ledger-binding");
    let witness = LedgerWitnessStore::recover(
        File::open(path.join("witness")).expect("witness file"),
        binding,
    )
    .expect("uncopied witness");
    let frontier = witness.frontier().expect("frontier");
    assert_eq!(frontier.anchor.sequence, 3);
    let ledger = DurableLedger::recover(
        File::open(path.join("ledger")).expect("ledger file"),
        binding,
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(frontier.anchor),
    )
    .expect("clean ledger");
    let dir = owners::open_directory(path).expect("directory");
    let writer = LedgerWriter::from_durable(ledger, witness, trust, &dir, &dir).expect("owner");
    let mut f = fixture(writer, signing).await;
    f.state.mark_app_server_ready().expect("ready");
    let task = f.start();
    let mut seen = Vec::new();
    for request in queries {
        let ack = historical(&f, request).await;
        assert_eq!(ack.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(ack.ledger_binding_digest, binding);
        assert_eq!(ack.witness, frontier);
        let r = ack.append;
        assert_eq!(r.disposition, AppendDisposition::IdempotentReplay);
        seen.push((r.sequence.get(), r.event_digest, r.chain_digest));
    }
    assert_eq!(record_pin(seen), head_pin);
    stop(f, task).await;
    eprintln!("{DONE}");
}

#[tokio::test]
async fn lost_credit_reply_reopens_in_a_new_process() {
    if let Some(pins) = std::env::var_os(CHILD) {
        reader(pins.to_str().expect("public pins")).await;
        return;
    }
    let (case, f, task) = setup().await;
    let bytes = serde_json::to_vec(&Intent::freeze(&case)).expect("public handoff");
    let path = case.files.path().join("intent.json");
    let mut file = File::create_new(&path).expect("new intent");
    file.write_all(&bytes).expect("intent");
    file.sync_all().expect("sync intent");
    drop(file);
    owners::open_directory(case.files.path())
        .expect("intent parent")
        .sync_all()
        .expect("sync parent");

    let snapshot = drop_credit_response(&case, &f).await;
    assert_eq!(snapshot.records().len(), 3);
    let head = record_pin(
        snapshot
            .records()
            .iter()
            .map(|r| (r.sequence.get(), r.event_digest, r.chain_digest)),
    );
    let parent = std::process::id();
    let pin = Digest32::of_bytes(&bytes);
    let pins = format!("{parent}/{pin}/{head}");
    drop(snapshot);
    drop(stop(f, task).await);
    let before = case.bytes();
    let files = into_files(case);
    for _ in 0..2 {
        // Keep the reader isolated while honoring the parent's choice of scratch filesystem.
        let scratch = tempfile::tempdir().expect("reader scratch");
        let tmp = scratch.path().canonicalize().expect("absolute scratch");
        let out = Command::new(std::env::current_exe().expect("same libtest binary"))
            .args(["--exact", SELECTOR, "--nocapture", "--test-threads", "1"])
            .current_dir(files.path())
            .env_clear()
            .env("TMPDIR", &tmp)
            .env("HEPTA_TEST_SOCKET_TMPDIR", &tmp)
            .env(CHILD, &pins)
            .output()
            .expect("native test reader");
        assert!(
            out.status.success(),
            "reader process did not complete: status={} stdout={} stderr={}",
            out.status,
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
        assert_eq!(
            String::from_utf8_lossy(&out.stderr)
                .lines()
                .filter(|s| *s == DONE)
                .count(),
            1
        );
        for (name, original) in ["ledger", "witness"].into_iter().zip(&before) {
            let data =
                std::fs::read(files.path().join("learning").join(name)).expect("original file");
            assert!(&data == original, "ledger or witness bytes changed");
        }
        assert!(
            std::fs::read(&path).expect("original intent") == bytes,
            "public intent changed"
        );
    }
    eprintln!(
        "B04_CREDIT_COLD readers=2 historical_per_reader=3 original_sink_closed=true files_unchanged=true"
    );
}

fn into_files(case: Case) -> tempfile::TempDir {
    case.files
}
