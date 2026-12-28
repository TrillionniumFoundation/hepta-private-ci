use super::*;
use pretty_assertions::assert_eq;

#[test]
fn complete_queued_frame_survives_the_peer_closing_before_read() -> Result<()> {
    let (stream, mut peer) = UnixStream::pair()?;
    peer.write_all(b"{\"ready\":true}\n")?;
    drop(peer);

    let (stream, request) = read_fixture_request::<serde_json::Value>(stream)?
        .context("the complete queued frame remains readable")?;
    assert_eq!(request, serde_json::json!({"ready": true}));
    write_fixture_response(stream, &request)?;
    Ok(())
}

#[test]
fn an_open_idle_peer_waits_for_the_original_read_budget() -> Result<()> {
    let (stream, peer) = UnixStream::pair()?;
    let started = Instant::now();
    assert!(read_fixture_request::<serde_json::Value>(stream)?.is_none());
    let elapsed = started.elapsed();
    assert!(elapsed >= Duration::from_millis(/*millis*/ 200));
    assert!(elapsed < Duration::from_secs(/*secs*/ 2), "{elapsed:?}");
    drop(peer);
    Ok(())
}

#[test]
fn a_peer_that_does_not_read_cannot_renew_the_original_write_budget() -> Result<()> {
    let (stream, peer) = UnixStream::pair()?;
    let response = serde_json::json!({"payload": "x".repeat(/*n*/ 2 * 1024 * 1024)});
    let started = Instant::now();
    let error = write_fixture_response(stream, &response)
        .expect_err("the real socket cannot buffer an unread two-MiB response");
    assert_eq!(
        error
            .downcast_ref::<std::io::Error>()
            .context("write failure remains a real I/O error")?
            .kind(),
        std::io::ErrorKind::TimedOut
    );
    let elapsed = started.elapsed();
    assert!(elapsed >= Duration::from_millis(/*millis*/ 200));
    assert!(elapsed < Duration::from_secs(/*secs*/ 2), "{elapsed:?}");
    drop(peer);
    Ok(())
}
