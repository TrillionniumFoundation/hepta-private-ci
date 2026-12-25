//! HIA requests are numeric only. Test SSE confirms action delivery, not the
//! classification outcome. Do not grant a feature on an unconfirmed dispatch.
use super::*;

// A test ledger holds 64 records. Each fresh host starts with one reserved
// decision. Keep the existing budget and use two child processes per source.
const ROWS: u8 = 21;
const BATCH: &str = "HEPTA_TEST_HIA_ORDER_BATCH";

async fn dispatch(path: Option<&std::ffi::OsStr>, offset: u8, rows: u8) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host =
        host::DriverHost::start_configured(&server.uri(), rows + 1, |config, _, _| Ok(config))
            .await?;
    let mut control = DurableInferenceControl::open(host.root.path().join("orders"), 128)?;
    // DriverHost has one pre-admitted decision. It cannot authorize a row.
    let initial = trial(
        &mut host,
        &mut control,
        &server,
        "capture-first",
        "read",
        "read",
    )
    .await?;
    let mut previous = initial.append.sequence;
    for i in 0..rows {
        let index = offset + i;
        let mut peer = path.map(UnixStream::connect).transpose()?;
        let request = if let Some(socket) = &mut peer {
            let bound = Some(Duration::from_secs(5));
            socket.set_write_timeout(bound)?;
            socket.set_read_timeout(bound)?;
            socket.write_all(&[1, index])?;
            let mut reply = [0_u8; 2];
            socket.read_exact(&mut reply)?;
            if reply[0] != index || reply[1] > 1 {
                return Err("invalid purchase request".into());
            }
            reply[1]
        } else {
            i % 2
        };
        let action = if request == 1 { "read" } else { "abstain" };
        let capture = trial(
            &mut host,
            &mut control,
            &server,
            &format!("acquire-{index}"),
            action,
            action,
        )
        .await?;
        assert_eq!(capture.append.sequence, previous.next()?.next()?);
        previous = capture.append.sequence;
        assert_eq!(capture.intent.outcome.value, Some(FixedQ32::ONE));
        assert_eq!(host.records().await?.len(), 2 * (usize::from(i) + 2));
        if let Some(socket) = &mut peer {
            socket.write_all(&[2, index, request])?;
            socket.shutdown(std::net::Shutdown::Write)?;
            let mut answer = [0_u8; 2];
            socket.read_exact(&mut answer)?;
            assert_eq!(answer, [index, request]);
            assert_eq!(socket.read(&mut [0_u8; 1])?, 0);
        }
    }
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn release_only_confirmed_orders() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(async {
            if let Some(path) = std::env::var_os("HEPTA_TEST_HIA_ORDER_SOCKET") {
                if let Some(batch) = std::env::var_os(BATCH) {
                    let group: u8 = batch.to_str().ok_or("batch index")?.parse()?;
                    assert!(group < 4);
                    return dispatch(Some(&path), group * ROWS, ROWS).await;
                }
                for group in 0..4 {
                    let process = std::process::Command::new(std::env::current_exe()?)
                        .env(BATCH, group.to_string())
                        .args([
                            "--exact",
                            "learning_fit::orders::release_only_confirmed_orders",
                            "--nocapture",
                        ])
                        .status()?;
                    assert!(process.success());
                }
                Ok(())
            } else {
                dispatch(None, 0, 2).await
            }
        })
        .await
}
