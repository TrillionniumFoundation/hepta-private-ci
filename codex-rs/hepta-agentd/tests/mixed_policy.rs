#![cfg(unix)]
//! Controlled App Server emits the chosen canonical set. The ledger scorer
//! compares what it actually received with a separately supplied answer key.
//! This exercises the terminal path, not live model quality or release authority.
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::io::Write;
use std::path::Path;
use std::sync::Arc;
use std::sync::OnceLock;
use std::time::Duration;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeLearningCaptureV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[allow(dead_code)]
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[allow(dead_code)]
#[path = "support/native_capture_observer.rs"]
mod observer;
#[allow(dead_code)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;

const BATCH: &str = "HEPTA_TEST_INTENT_FOLDER";
const BYTES: usize = 18;

#[derive(Clone, Copy)]
struct Case {
    domain: u8,
    stage: u8,
    arm: u8,
    id: u16,
    old: u32,
    chosen: u32,
    truth: u32,
}

impl Case {
    fn decode(raw: &[u8]) -> TestResult<Self> {
        if raw.len() != BYTES || raw[3] != 1 {
            return Err("intent record format".into());
        }
        let row = Case {
            domain: raw[0],
            stage: raw[1],
            arm: raw[2],
            id: u16::from_le_bytes(raw[4..6].try_into()?),
            old: u32::from_le_bytes(raw[6..10].try_into()?),
            chosen: u32::from_le_bytes(raw[10..14].try_into()?),
            truth: u32::from_le_bytes(raw[14..18].try_into()?),
        };
        let (pred_bits, truth_bits, sensitive, rows) = match (row.domain, row.stage) {
            (0, 0) => (17, 17, 0, 759),
            (0, 1) => (17, 18, 0, 828),
            (1, 0) => (7, 7, 2, 2198),
            (1, 1) => (7, 7, 2, 2199),
            _ => return Err("unknown task".into()),
        };
        if row.id >= rows
            || row.arm > 2
            || row.old >= 1 << pred_bits
            || row.chosen >= 1 << pred_bits
            || row.truth >= 1 << truth_bits
            || !(1..=3).contains(&row.truth.count_ones())
            || (row.arm == 0 && row.old != row.chosen)
            || (row.old.count_ones() > 1 && row.old != row.chosen)
            || row.chosen & sensitive & !row.old != 0
        {
            return Err("intent mask or policy".into());
        }
        Ok(row)
    }

    fn action(self) -> &'static str {
        if self.chosen == self.old {
            "abstain"
        } else {
            "read"
        }
    }

    fn identity(self) -> String {
        format!(
            "mi{}{}{}-{}-{:05x}-{:05x}",
            self.domain, self.stage, self.arm, self.id, self.old, self.chosen
        )
    }
}

// The ExactMatch fixture needs a static key. Precompute a small public
// vocabulary of possible outputs, independent of any answers.
fn target(bits: u32) -> TestResult<&'static str> {
    static KEYS: OnceLock<BTreeMap<u32, String>> = OnceLock::new();
    KEYS.get_or_init(|| {
        (0u32..1 << 18)
            .filter(|x| x.count_ones() <= 3)
            .map(|x| (x, format!("set-{x:05x}")))
            .collect()
    })
    .get(&bits)
    .map(String::as_str)
    .ok_or_else(|| "set target outside the fixture vocabulary".into())
}

fn panel(raw: &[u8]) -> TestResult<Vec<Case>> {
    if raw.is_empty() || raw.len() > 32 * BYTES || !raw.len().is_multiple_of(BYTES) {
        return Err("batch length".into());
    }
    let mut seen = BTreeSet::new();
    let mut cases = Vec::new();
    for item in raw.chunks_exact(BYTES) {
        let row = Case::decode(item)?;
        if !seen.insert((row.domain, row.stage, row.arm, row.id)) {
            return Err("duplicate intent".into());
        }
        cases.push(row);
    }
    Ok(cases)
}

fn fixture() -> Vec<u8> {
    let mut data = Vec::new();
    for (i, (d, a, b, y)) in [
        (0u8, 0u32, 1u32, 1u32),
        (1, 5, 5, 1),
        (0, 1, 1, 1 << 17),
        (1, 0, 5, 5),
    ]
    .into_iter()
    .enumerate()
    {
        data.extend([d, 1, 1, 1]);
        data.extend((i as u16).to_le_bytes());
        for value in [a, b, y] {
            data.extend(value.to_le_bytes());
        }
    }
    data
}

#[test]
fn checks_masks_before_request() {
    let valid = fixture();
    assert_eq!(panel(&valid).expect("fixture").len(), 4);
    for (pos, val) in [
        (0, 2),
        (1, 9),
        (2, 3),
        (3, 0),
        (5, 255),
        (6, 3),
        (13, 1),
        (14, 0),
        (17, 4),
        (2, 0),
    ] {
        let mut data = valid.clone();
        data[pos] = val;
        assert!(panel(&data).is_err());
    }
    let mut book = valid.clone();
    book[0] = 1;
    book[10] = 2;
    assert!(panel(&book).is_err());
    assert!(panel(&[valid.clone(), valid.clone()].concat()).is_err());
    assert!(panel(&valid[1..]).is_err());
    assert!(panel(&[]).is_err());
    assert!(target(1 << 18).is_err());
    assert!(target(0b1111).is_err());
}

async fn run(root: Option<&Path>) -> TestResult<()> {
    let raw = match root {
        Some(dir) => std::fs::read(dir.join("cases"))?,
        None => fixture(),
    };
    let rows = panel(&raw)?;
    let server = responses::start_mock_server().await;
    let mut host = host::DriverHost::start_configured(
        &server.uri(),
        u8::try_from(rows.len() + 1)?,
        |config, _, _| Ok(config),
    )
    .await?;
    let mut control = DurableInferenceControl::open(host.root.path().join("intent"), 128)?;
    let mut receipt = Vec::new();
    let mut prior = None;
    for index in 0..=rows.len() {
        // Commit the common initial admission before admitting a numbered case.
        let (name, output, key, action) = if index == 0 {
            (
                "capture-first".to_string(),
                "read".to_string(),
                "read",
                "read",
            )
        } else {
            let row = rows[index - 1];
            let name = row.identity();
            let key = target(row.truth)?;
            host.admit_action(&name, row.action()).await?;
            (name, format!("set-{:05x}", row.chosen), key, row.action())
        };
        assert_eq!(
            host.original.decision.selected_candidate_id.as_str(),
            action
        );
        let physical = responses::mount_sse_once(
            &server,
            responses::sse(vec![
                responses::ev_response_created(&name),
                responses::ev_message_item_added(&name, ""),
                responses::ev_output_text_delta(&output),
                responses::ev_assistant_message(&name, &output),
                responses::ev_completed(&name),
            ]),
        )
        .await;
        let observer = observer::Observer::new(
            Arc::clone(&host.signing),
            observer::ObserverMode::ExactMatch(key),
        );
        let monitor = host.learning(observer, Duration::from_secs(5))?;
        let mut request = host.request();
        request.prompt = format!("Emit the selected payload verbatim {output}");
        let result = host
            .driver
            .run_intelligence_with_learning(
                &mut control,
                request,
                Some(&monitor),
                &CancellationToken::new(),
            )
            .await?;
        assert_eq!(physical.requests().len(), 1);
        assert!(result.output.succeeded());
        assert_eq!(result.output.output.trim(), output);
        let NativeLearningCaptureV1::Acknowledged(ack) = result.capture else {
            return Err("unacknowledged set".into());
        };
        assert_eq!(
            ack.binding.observation.output_digest,
            Digest32::of_bytes(result.output.output.as_bytes())
        );
        if let Some(last) = prior {
            assert_eq!(ack.append.sequence, last);
        }
        prior = Some(ack.append.sequence.next()?.next()?);
        let journal = host.records().await?;
        assert_eq!(journal.len(), 2 * (index + 1));
        let current = journal.last().ok_or("outcome")?;
        assert_eq!(current.sequence, ack.append.sequence);
        assert_eq!(current.event_digest, ack.append.event_digest);
        assert_eq!(current.chain_digest, ack.append.chain_digest);
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &current.event else {
            return Err("missing authenticated outcome".into());
        };
        let value = outcome.value.ok_or("censored")?;
        assert_eq!(Some(value), ack.intent.outcome.value);
        assert_eq!(outcome.unit_profile_digest, owners::digest("capture.units"));
        assert_eq!(outcome.episode_id, ack.intent.outcome.episode_id);
        assert_eq!(outcome.support_digest, ack.intent.outcome.support_digest);
        assert_eq!(value, FixedQ32::from_raw(i64::from(output == key) << 32));
        if index > 0 {
            let start = (index - 1) * BYTES;
            receipt.extend_from_slice(&raw[start..start + BYTES]);
            receipt.extend_from_slice(&value.raw().to_le_bytes());
        }
    }
    host.shutdown().await;
    if let Some(dir) = root {
        let mut file = std::fs::File::create_new(dir.join("receipt"))?;
        file.write_all(&receipt)?;
        file.sync_all()?;
    } else {
        let mut values = Vec::new();
        for row in receipt.chunks_exact(BYTES + 8) {
            values.push(i64::from_le_bytes(row[BYTES..].try_into()?));
        }
        assert_eq!(values, [1_i64 << 32, 0, 0, 1_i64 << 32]);
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_set_outcome() -> TestResult<()> {
    let root = std::env::var_os(BATCH);
    tokio::task::LocalSet::new()
        .run_until(run(root.as_deref().map(Path::new)))
        .await
}
