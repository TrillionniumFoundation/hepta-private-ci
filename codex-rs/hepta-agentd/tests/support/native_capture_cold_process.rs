//! Probe a cold owner in a different address space. Only the original trust
//! issuance time and a private fixture directory are handed to the process.
//! No request payload, operation pin, signature or append receipt is passed.
use std::fs::File;
use std::path::Path;
use std::process::Command;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeObserverResponseStateV1;
use codex_hepta_infer_worker_host::native_app_server::NativeObserverResponseV1;
use codex_hepta_infer_worker_host::native_app_server::OrdinaryLearningHostV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;

use crate::TestResult;
use crate::owners;

const ISSUED: &str = "HEPTA_CAPTURE_TEST_ISSUED_MS";
const DONE: &str = "verified two cold Decisions and exactly one Outcome";

fn snapshot(root: &Path) -> TestResult<Vec<Vec<u8>>> {
    [
        "ordinary-decision",
        "ordinary-decision.index",
        "second-decision",
        "second-decision.index",
        "learning/ledger",
        "learning/witness",
        "durable-native.journal",
    ]
    .into_iter()
    .map(|name| Ok(std::fs::read(root.join(name))?))
    .collect()
}

pub(super) fn check(root: &Path, issued: u64) -> TestResult<()> {
    let before = snapshot(root)?;
    let result = Command::new(std::env::current_exe()?)
        .args([
            "--ignored",
            "--exact",
            "cold::read_only_probe",
            "--nocapture",
        ])
        .current_dir(root)
        .env(ISSUED, issued.to_string())
        .output()?;
    assert_eq!(snapshot(root)?, before);
    let out = String::from_utf8_lossy(&result.stdout);
    if !result.status.success() || !out.contains(DONE) {
        return Err(format!(
            "fresh reader {:?} {out} {}",
            result.status,
            String::from_utf8_lossy(&result.stderr)
        )
        .into());
    }
    Ok(())
}

#[test]
#[ignore = "invoked by actual_driver after both fixture owners close"]
fn read_only_probe() -> TestResult<()> {
    let issued: u64 = std::env::var(ISSUED)?.parse()?;
    let path = Path::new("learning");
    let binding = owners::digest("native-ledger-binding");
    let witness = LedgerWitnessStore::recover(File::open(path.join("witness"))?, binding)?;
    let anchor = witness.frontier()?.anchor;
    assert_eq!(anchor.sequence, 3);
    let ledger = DurableLedger::recover(
        File::open(path.join("ledger"))?,
        binding,
        64,
        LedgerRecovery::Acknowledged(anchor),
    )?;
    let (trust, _) = owners::learning_identity(issued, owners::now_ms()?)?;
    let dir = owners::open_directory(path)?;
    let writer = LedgerWriter::from_durable(ledger, witness, trust, &dir, &dir)?;
    let control = DurableInferenceControl::open(Path::new("durable-native.journal"), 8)?;
    let first = "capture-first.episode.physical";
    let second = "capture-recovery.episode.physical";
    let recover = |id: &str, owner, base: &str| -> TestResult<_> {
        OrdinaryLearningHostV1::inspect_saved_decision(
            &control,
            id,
            owner,
            File::open(base)?,
            File::open(format!("{base}.index"))?,
        )
    };
    assert!(recover(first, binding, "second-decision").is_err());
    assert!(recover(second, binding, "ordinary-decision").is_err());
    assert!(recover(first, owners::digest("another-owner"), "ordinary-decision").is_err());
    assert!(recover("missing", binding, "second-decision").is_err());
    for (id, base, seq) in [
        (first, "ordinary-decision", 1),
        (second, "second-decision", 3),
    ] {
        let history = recover(id, binding, base)?.inspect_owner(&writer)?;
        assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(history.append.sequence.get(), seq);
        let capture = control.native_capture_record(id)?.ok_or("lost request")?;
        let response = capture.response.as_ref().ok_or("lost response")?;
        let msg: NativeObserverResponseV1 = serde_json::from_str(&response.response_json)?;
        assert_eq!(msg.request_digest, capture.request.request_digest);
        assert_eq!(msg.attempt_id, capture.request.attempt_id);
        let NativeObserverResponseStateV1::Signed { signed } = msg.result else {
            return Err("missing signed intent".into());
        };
        let intent = (*signed).into_signed()?;
        let observed = writer.historical_outcome_receipt(
            capture.request.expected_predecessor.parse()?,
            &intent.outcome,
            &intent.outcome_evidence,
        )?;
        if id == first {
            let receipt = observed.ok_or("committed result missing")?;
            assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
            assert_eq!(receipt.append.sequence.get(), 2);
            assert_eq!(intent.outcome.value, None);
        } else {
            assert!(observed.is_none());
        }
    }
    println!("{DONE}");
    Ok(())
}
