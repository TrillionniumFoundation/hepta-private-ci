//! Settle external loss relative to no purchase. A matching action only
//! unlocks observation. Its text never supplies the economic reward.
use super::*;
use codex_hepta_learning_ledger::LedgerEvent;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

const BATCH: &str = "HEPTA_TEST_QUARTER_GROUP";
const SOCKET: &str = "HEPTA_TEST_QUARTER_SOCKET";
const SIZE: u8 = 16;
const UNIT: &str = "quarterly-net-relative-to-skip-div-2048-v1";

struct Settlement {
    consumed: AtomicBool,
    index: u8,
    route: u8,
    port: Option<UnixStream>,
}

impl Settlement {
    fn settle(&self) -> Result<FixedQ32, String> {
        if self.consumed.swap(true, Ordering::AcqRel) {
            return Err("repeated settlement".to_string());
        }
        let mut data = [0_u8; 38];
        if let Some(mut stream) = self.port.as_ref() {
            stream
                .write_all(&[2, self.index, self.route])
                .map_err(|error| error.to_string())?;
            stream
                .read_exact(&mut data)
                .map_err(|error| error.to_string())?;
        } else {
            // Local fixture for ordinary CI. A paid read can lose 64 points.
            data[0] = self.index;
            data[1] = self.route;
            data[3] = 1;
            data[4] = 1;
            if self.route == 3 {
                data[2] = 8;
                data[36..].copy_from_slice(&(-64_i16).to_le_bytes());
            }
        }
        checked_value(self.index, self.route, &data)
    }
}

fn checked_value(index: u8, route: u8, data: &[u8; 38]) -> Result<FixedQ32, String> {
    let delivery = if route == 3 { 8 } else { 0 };
    if route > 3 || data[..3] != [index, route, delivery] || !(1..=4).contains(&data[3]) {
        return Err("wrong route or delivery".to_string());
    }
    let scale = u128::from_le_bytes(data[4..20].try_into().map_err(|_| "invalid scale width")?);
    let prior = i64::from_le_bytes(data[20..28].try_into().map_err(|_| "invalid prior width")?);
    let actual = i64::from_le_bytes(
        data[28..36]
            .try_into()
            .map_err(|_| "invalid forecast width")?,
    );
    let reported = i16::from_le_bytes(data[36..38].try_into().map_err(|_| "invalid HIA width")?);
    if scale == 0 || (route == 0 && prior != actual) {
        return Err("forecast scale or hold".to_string());
    }
    let loss = |error: i64| -> Result<i64, String> {
        let magnitude = u128::from(error.unsigned_abs());
        if magnitude > (1 << 53) {
            return Err("residual domain".to_string());
        }
        let numerator = magnitude * magnitude * 1024 * u128::from(data[3]);
        i64::try_from((numerator / scale).min(1024))
            .map_err(|_| "loss outside capped domain".to_string())
    };
    let net = loss(prior)? - loss(actual)? - i64::from(delivery) * 8;
    if i64::from(reported) != net {
        return Err("incorrect numerical outcome".to_string());
    }
    Ok(FixedQ32::from_raw(net << 21))
}

#[test]
fn settlement_requires_matching_cost_and_exact_arithmetic() -> TestResult<()> {
    let mut frame = [0_u8; 38];
    frame[..5].copy_from_slice(&[7, 3, 8, 1, 4]);
    frame[20] = 1;
    frame[36..].copy_from_slice(&192_i16.to_le_bytes());
    assert_eq!(checked_value(7, 3, &frame)?, FixedQ32::from_raw(192 << 21));
    for offset in [0, 1, 2, 3, 4, 20, 28, 36] {
        let mut changed = frame;
        changed[offset] = 0;
        if offset == 28 {
            changed[35] = 128;
        }
        assert!(checked_value(7, 3, &changed).is_err());
    }
    let port = Settlement {
        consumed: AtomicBool::new(false),
        route: 3,
        index: 1,
        port: None,
    };
    assert_eq!(port.settle()?, FixedQ32::from_raw(-64 << 21));
    assert!(port.settle().is_err());
    Ok(())
}

async fn replay(path: Option<&std::ffi::OsStr>, offset: u8, rows: u8) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host =
        host::DriverHost::start_configured(&server.uri(), rows + 1, |config, _, _| Ok(config))
            .await?;
    let mut control = DurableInferenceControl::open(host.root.path().join("price"), 128)?;
    let start = trial(
        &mut host,
        &mut control,
        &server,
        "capture-first",
        "read",
        "read",
    )
    .await?;
    let mut previous = start.append.sequence;
    for row in 0..rows {
        let index = offset + row;
        let mut port = path.map(UnixStream::connect).transpose()?;
        let route = if let Some(stream) = &mut port {
            let deadline = Some(Duration::from_secs(5));
            stream.set_write_timeout(deadline)?;
            stream.set_read_timeout(deadline)?;
            stream.write_all(&[1, index])?;
            let mut reply = [0_u8; 2];
            stream.read_exact(&mut reply)?;
            if reply[0] != index || reply[1] > 3 {
                return Err("invalid acquisition input".into());
            }
            reply[1]
        } else {
            row % 2 * 3
        };
        let action = if route == 3 { "read" } else { "abstain" };
        let gate = Arc::new(Settlement {
            consumed: AtomicBool::new(false),
            index,
            route,
            port: port.as_ref().map(UnixStream::try_clone).transpose()?,
        });
        let observer = Arc::clone(&gate);
        let capture = observed_trial(
            &mut host,
            &mut control,
            &server,
            &format!("q-{index}-{route}"),
            action,
            observer::ObserverMode::Priced {
                expected: action,
                settle: Arc::new(move || observer.settle()),
            },
        )
        .await?;
        assert!(gate.consumed.load(Ordering::Acquire));
        assert_eq!(capture.append.sequence, previous.next()?.next()?);
        previous = capture.append.sequence;
        let scored = capture.intent.outcome.value.ok_or("censored")?;
        let records = host.records().await?;
        assert_eq!(records.len(), 2 * (usize::from(row) + 2));
        let last = records.last().ok_or("empty signed ledger")?;
        assert_eq!(last.sequence, capture.append.sequence);
        assert_eq!(last.event_digest, capture.append.event_digest);
        assert_eq!(last.chain_digest, capture.append.chain_digest);
        let LedgerEvent::AuthenticatedOutcomeV2(value) = &last.event else {
            return Err("signed outcome required".into());
        };
        assert_eq!(value.value, Some(scored));
        assert_eq!(value.unit_profile_digest, owners::digest(UNIT));
        assert_eq!(value.episode_id, capture.intent.outcome.episode_id);
        assert_eq!(value.support_digest, capture.intent.outcome.support_digest);
        if let Some(mut stream) = port {
            stream.write_all(&[3, index])?;
            stream.write_all(&scored.raw().to_le_bytes())?;
            stream.shutdown(std::net::Shutdown::Write)?;
            let mut reply = [0; 2];
            stream.read_exact(&mut reply)?;
            assert_eq!(reply, [index, route]);
            assert_eq!(stream.read(&mut [0; 1])?, 0);
        }
    }
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn settle_after_actual_output() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(async {
            let Some(path) = std::env::var_os(SOCKET) else {
                return replay(None, 0, 2).await;
            };
            if let Some(batch) = std::env::var_os(BATCH) {
                let group: u8 = batch.to_str().ok_or("group")?.parse()?;
                assert!(group < 8);
                return replay(Some(&path), group * SIZE, SIZE).await;
            }
            for group in 0..8 {
                let result = std::process::Command::new(std::env::current_exe()?)
                    .env(BATCH, group.to_string())
                    .args([
                        "--exact",
                        "learning_fit::priced::settle_after_actual_output",
                        "--nocapture",
                    ])
                    .status()?;
                assert!(result.success());
            }
            Ok(())
        })
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn wrong_action_or_failed_settlement_cannot_credit_the_decision() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(async {
            let server = responses::start_mock_server().await;
            let host = host::DriverHost::start_configured(
                &server.uri(),
                /*expected_turns*/ 1,
                |config, _, _| Ok(config),
            )
            .await?;
            let mut control = DurableInferenceControl::open(host.root.path().join("refusal"), 128)?;
            let before = host.records().await?;
            let response = responses::mount_sse_once(
                &server,
                responses::sse(vec![
                    responses::ev_response_created("forecast"),
                    responses::ev_message_item_added("forecast", ""),
                    responses::ev_output_text_delta("read"),
                    responses::ev_assistant_message("forecast", "read"),
                    responses::ev_completed("forecast"),
                ]),
            )
            .await;
            for expected in ["abstain", "read"] {
                let observed = Arc::new(AtomicBool::new(false));
                let flag = Arc::clone(&observed);
                let observer = observer::Observer::new(
                    Arc::clone(&host.signing),
                    observer::ObserverMode::Priced {
                        expected,
                        settle: Arc::new(move || {
                            flag.store(true, Ordering::Release);
                            Err("no independent measurement".to_string())
                        }),
                    },
                );
                let monitor = host.learning(Arc::clone(&observer), Duration::from_secs(5))?;
                let result = host
                    .driver
                    .run_intelligence_with_learning(
                        &mut control,
                        host.request(),
                        Some(&monitor),
                        &CancellationToken::new(),
                    )
                    .await?;
                assert!(matches!(
                    result.capture,
                    NativeLearningCaptureV1::Refused { .. }
                ));
                assert_eq!(observer.calls.load(Ordering::Acquire), 1);
                assert_eq!(observed.load(Ordering::Acquire), expected == "read");
                assert!(!observer.signed.load(Ordering::Acquire));
                assert_eq!(host.records().await?, before);
            }
            assert_eq!(response.requests().len(), 1);
            host.shutdown().await;
            Ok(())
        })
        .await
}
