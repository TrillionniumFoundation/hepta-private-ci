use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use crate::AppendDisposition;
use crate::AppendReceipt;
use crate::CellSplitLearningLedgerV1;
use crate::CellSplitLifecycleRecordV1;
use crate::LedgerAnchor;
use crate::LedgerWitnessFrontier;
use crate::LedgerWitnessStore;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture {
    root: PathBuf,
}

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-cell-split-ledger-{}-{serial}",
            std::process::id()
        ));
        fs::create_dir(&root).expect("fixture directory");
        File::create(root.join("ledger")).expect("ledger file");
        File::create(root.join("witness")).expect("witness file");
        Self { root }
    }

    fn ledger_file(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(self.root.join("ledger"))
            .expect("ledger handle")
    }

    fn witness_file(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(self.root.join("witness"))
            .expect("witness handle")
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn event(sequence: u64) -> CellSplitLifecycleRecordV1 {
    CellSplitLifecycleRecordV1 {
        record_id: id(&format!("cell-split-record-{sequence}")),
        split_id: id("cell-split-test"),
        lifecycle_sequence: sequence,
        from_state: (sequence - 1) as u8,
        to_state: sequence as u8,
        evidence_digest: digest(&format!("evidence-{sequence}")),
        state_digest: digest(&format!("state-{sequence}")),
        taskflow_event_digest: digest(&format!("taskflow-{sequence}")),
        support_digest: digest(&format!("support-{sequence}")),
        role_qualification_payload: Vec::new(),
    }
}

#[test]
fn append_reopen_and_exact_retry_are_witnessed() {
    let fixture = Fixture::new();
    let binding = digest("cell-split-binding");
    let first = event(/*sequence*/ 1);
    let mut ledger = CellSplitLearningLedgerV1::create(
        fixture.ledger_file(),
        fixture.witness_file(),
        binding,
        /*max_records*/ 8,
    )
    .expect("create");

    let appended = ledger
        .append(Digest32::ZERO, first.clone())
        .expect("append");
    assert_eq!(appended.disposition, AppendDisposition::Appended);
    assert_eq!(appended.sequence.get(), 1);
    assert_eq!(ledger.records().expect("records"), vec![first.clone()]);

    let retry = ledger
        .append(Digest32::ZERO, first.clone())
        .expect("idempotent retry");
    assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(retry.sequence, appended.sequence);
    assert_eq!(retry.event_digest, appended.event_digest);
    assert_eq!(retry.chain_digest, appended.chain_digest);
    let head = ledger.anchor().expect("anchor");
    assert_eq!(ledger.witness_frontier().expect("witness").anchor, head);
    drop(ledger);

    let recovered = CellSplitLearningLedgerV1::recover(
        fixture.ledger_file(),
        fixture.witness_file(),
        binding,
        /*max_records*/ 8,
    )
    .expect("recover");
    assert_eq!(recovered.records().expect("recovered records"), vec![first]);
    assert_eq!(
        recovered
            .witness_frontier()
            .expect("recovered witness")
            .anchor,
        head
    );
}

#[test]
fn predecessor_conflict_and_tampered_reopen_fail_closed() {
    let fixture = Fixture::new();
    let binding = digest("cell-split-binding-conflict");
    let first = event(/*sequence*/ 1);
    let second = event(/*sequence*/ 2);
    let mut ledger = CellSplitLearningLedgerV1::create(
        fixture.ledger_file(),
        fixture.witness_file(),
        binding,
        /*max_records*/ 8,
    )
    .expect("create");
    let receipt = ledger.append(Digest32::ZERO, first).expect("append");
    assert!(
        ledger.append(Digest32::ZERO, second).is_err(),
        "stale predecessor must be rejected"
    );
    drop(ledger);

    let path = fixture.root.join("ledger");
    let mut bytes = fs::read(&path).expect("read ledger");
    let last = bytes.len() - 1;
    bytes[last] ^= 0x01;
    fs::write(&path, bytes).expect("tamper ledger");
    assert!(
        CellSplitLearningLedgerV1::recover(
            fixture.ledger_file(),
            fixture.witness_file(),
            binding,
            /*max_records*/ 8,
        )
        .is_err()
    );
    assert_ne!(receipt.chain_digest, Digest32::ZERO);
}

#[test]
fn legacy_empty_payload_retry_preserves_original_witness_and_frame() {
    use std::io::Seek;
    use std::io::SeekFrom;
    use std::io::Write;
    let fixture = Fixture::new();
    let binding = digest("cell-split-legacy");
    let first = event(/*sequence*/ 1);
    drop(
        CellSplitLearningLedgerV1::create(
            fixture.ledger_file(),
            fixture.witness_file(),
            binding,
            /*max_records*/ 8,
        )
        .expect("create"),
    );
    // Build the original wire format independently, with no payload length.
    let domain = b"hepta.learning-ledger.cell-split.event.v1";
    let mut canonical = domain.to_vec();
    for value in [&first.record_id, &first.split_id] {
        let bytes = value.as_str().as_bytes();
        canonical.extend_from_slice(&u32::try_from(bytes.len()).expect("length").to_be_bytes());
        canonical.extend_from_slice(bytes);
    }
    canonical.extend_from_slice(&first.lifecycle_sequence.to_be_bytes());
    canonical.extend_from_slice(&[first.from_state, first.to_state]);
    for value in [
        first.evidence_digest,
        first.state_digest,
        first.taskflow_event_digest,
        first.support_digest,
    ] {
        canonical.extend_from_slice(value.as_array());
    }
    let event_digest = Digest32::of_bytes(&canonical);
    let mut chain = b"hepta.learning-ledger.cell-split.chain.v1".to_vec();
    chain.extend_from_slice(Digest32::ZERO.as_array());
    chain.extend_from_slice(&1_u64.to_be_bytes());
    chain.extend_from_slice(event_digest.as_array());
    let chain_digest = Digest32::of_bytes(&chain);
    let mut body = 1_u64.to_be_bytes().to_vec();
    for value in [Digest32::ZERO, event_digest, chain_digest] {
        body.extend_from_slice(value.as_array());
    }
    body.extend_from_slice(&canonical[domain.len()..]);
    let checksum = Digest32::of_bytes(&body);
    body.extend_from_slice(checksum.as_array());
    let mut file = fixture.ledger_file();
    file.seek(SeekFrom::End(0)).expect("seek");
    file.write_all(&u32::try_from(body.len()).expect("length").to_be_bytes())
        .expect("frame length");
    file.write_all(&body).expect("frame");
    file.sync_all().expect("durable frame");
    drop(file);
    let mut witness =
        crate::LedgerWitnessStore::recover(fixture.witness_file(), binding).expect("witness");
    let previous = witness.frontier().expect("frontier");
    let next = crate::LedgerWitnessFrontier {
        anchor: crate::LedgerAnchor {
            sequence: 1,
            chain_digest,
        },
        segment: previous.segment,
        sealed: previous.sealed,
    };
    witness
        .advance(previous, next)
        .expect("witness original frame");
    drop(witness);
    let ledger_before = fs::read(fixture.root.join("ledger")).expect("ledger bytes");
    let witness_before = fs::read(fixture.root.join("witness")).expect("witness bytes");
    let mut ledger = CellSplitLearningLedgerV1::recover(
        fixture.ledger_file(),
        fixture.witness_file(),
        binding,
        /*max_records*/ 8,
    )
    .expect("legacy recovery");
    let retry = ledger
        .append(Digest32::ZERO, first.clone())
        .expect("legacy exact retry");
    assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(retry.event_digest, event_digest);
    assert_eq!(retry.chain_digest, chain_digest);
    assert_eq!(ledger.records().expect("records"), vec![first.clone()]);
    assert_eq!(
        ledger.witness_frontier().expect("frontier").anchor,
        ledger.anchor().expect("anchor")
    );
    let mut changed = first;
    changed.role_qualification_payload = vec![1];
    assert!(matches!(
        ledger.append(Digest32::ZERO, changed),
        Err(crate::DurableLedgerError::Conflict)
    ));
    drop(ledger);
    assert_eq!(
        fs::read(fixture.root.join("ledger")).expect("unchanged ledger"),
        ledger_before
    );
    assert_eq!(
        fs::read(fixture.root.join("witness")).expect("unchanged witness"),
        witness_before
    );
}

#[test]
fn create_uses_the_start_of_an_empty_ledger_handle() {
    let fixture = Fixture::new();
    let binding = digest("cell-split-positioned-empty-binding");
    let mut file = fixture.ledger_file();
    file.seek(SeekFrom::Start(97))
        .expect("position empty ledger handle");
    assert_eq!(file.metadata().expect("empty metadata").len(), 0);
    let first = event(/*sequence*/ 1);
    let mut ledger = CellSplitLearningLedgerV1::create(
        file,
        fixture.witness_file(),
        binding,
        /*max_records*/ 8,
    )
    .expect("create at file start");
    let receipt = ledger
        .append(Digest32::ZERO, first.clone())
        .expect("append to positioned empty file");
    let expected_anchor = LedgerAnchor {
        sequence: receipt.sequence.get(),
        chain_digest: receipt.chain_digest,
    };
    drop(ledger);

    let recovered = CellSplitLearningLedgerV1::recover(
        fixture.ledger_file(),
        fixture.witness_file(),
        binding,
        /*max_records*/ 8,
    )
    .expect("recover complete header and frame");
    assert_eq!(recovered.records().expect("recovered records"), vec![first]);
    assert_eq!(
        recovered.anchor().expect("recovered anchor"),
        expected_anchor
    );
    assert_eq!(
        recovered.witness_frontier().expect("witness").anchor,
        expected_anchor
    );
}

#[test]
fn legacy_empty_payload_retry_keeps_the_witnessed_identity_and_bytes() {
    let fixture = Fixture::new();
    let binding = digest("cell-split-legacy-binding");
    let first = event(/*sequence*/ 1);

    // Construct the previously published HEPTCSL1 wire format independently of
    // the current encoder: it has no role-payload length marker.
    let domain = b"hepta.learning-ledger.cell-split.event.v1";
    let mut legacy_event = domain.to_vec();
    for id in [&first.record_id, &first.split_id] {
        let bytes = id.as_str().as_bytes();
        legacy_event.extend_from_slice(
            &u32::try_from(bytes.len())
                .expect("fixture ID length")
                .to_be_bytes(),
        );
        legacy_event.extend_from_slice(bytes);
    }
    legacy_event.extend_from_slice(&first.lifecycle_sequence.to_be_bytes());
    legacy_event.push(first.from_state);
    legacy_event.push(first.to_state);
    for digest in [
        first.evidence_digest,
        first.state_digest,
        first.taskflow_event_digest,
        first.support_digest,
    ] {
        legacy_event.extend_from_slice(digest.as_array());
    }
    let event_digest = Digest32::of_bytes(&legacy_event);
    let sequence = 1_u64;
    let mut chain = b"hepta.learning-ledger.cell-split.chain.v1".to_vec();
    chain.extend_from_slice(Digest32::ZERO.as_array());
    chain.extend_from_slice(&sequence.to_be_bytes());
    chain.extend_from_slice(event_digest.as_array());
    let chain_digest = Digest32::of_bytes(&chain);
    let anchor = LedgerAnchor {
        sequence,
        chain_digest,
    };

    let mut frame_body = sequence.to_be_bytes().to_vec();
    frame_body.extend_from_slice(Digest32::ZERO.as_array());
    frame_body.extend_from_slice(event_digest.as_array());
    frame_body.extend_from_slice(chain_digest.as_array());
    frame_body.extend_from_slice(&legacy_event[domain.len()..]);
    let frame_checksum = Digest32::of_bytes(&frame_body);
    frame_body.extend_from_slice(frame_checksum.as_array());
    let mut bytes = b"HEPTCSL1".to_vec();
    bytes.extend_from_slice(binding.as_array());
    let header_checksum = Digest32::of_bytes(&bytes);
    bytes.extend_from_slice(header_checksum.as_array());
    bytes.extend_from_slice(
        &u32::try_from(frame_body.len())
            .expect("fixture frame length")
            .to_be_bytes(),
    );
    bytes.extend_from_slice(&frame_body);
    let mut file = fixture.ledger_file();
    file.write_all(&bytes).expect("write valid legacy frame");
    file.sync_all().expect("sync legacy ledger");
    drop(file);

    let mut witness =
        LedgerWitnessStore::create(fixture.witness_file(), binding).expect("create witness");
    let initial = witness.frontier().expect("initial witness");
    let expected_frontier = LedgerWitnessFrontier { anchor, ..initial };
    witness
        .advance(initial, expected_frontier)
        .expect("independently witness the legacy frame");
    drop(witness);
    let witness_before = fs::read(fixture.root.join("witness")).expect("original witness bytes");

    let mut recovered = CellSplitLearningLedgerV1::recover(
        fixture.ledger_file(),
        fixture.witness_file(),
        binding,
        /*max_records*/ 8,
    )
    .expect("recover original format");
    let retry = recovered
        .append(Digest32::ZERO, first.clone())
        .expect("exact legacy retry");
    assert_eq!(
        retry,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: LogicalSequence::new(/*value*/ 1).expect("first sequence"),
            event_digest,
            chain_digest,
        }
    );
    assert_eq!(recovered.records().expect("records"), vec![first]);
    assert_eq!(recovered.anchor().expect("anchor"), anchor);
    assert_eq!(
        recovered.witness_frontier().expect("witness frontier"),
        expected_frontier
    );
    drop(recovered);
    assert_eq!(
        fs::read(fixture.root.join("ledger")).expect("ledger after retry"),
        bytes
    );
    assert_eq!(
        fs::read(fixture.root.join("witness")).expect("witness after retry"),
        witness_before
    );
}
