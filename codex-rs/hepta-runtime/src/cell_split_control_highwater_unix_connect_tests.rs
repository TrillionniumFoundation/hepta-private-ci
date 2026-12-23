use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::net::UnixListener;

#[test]
fn expired_connection_budget_leaves_the_live_endpoint_uncontacted() {
    let directory = tempfile::tempdir().expect("private endpoint directory");
    let socket_path = directory.path().join("observer.sock");
    let listener = UnixListener::bind(&socket_path).expect("bind original endpoint");
    listener
        .set_nonblocking(/*nonblocking*/ true)
        .expect("nonblocking observation");
    let started = Instant::now()
        .checked_sub(Duration::from_secs(/*secs*/ 1))
        .expect("original expired start");

    let error = connect_observer(&socket_path, started, Duration::from_millis(/*millis*/ 1))
        .expect_err("expired budget cannot open a new connection");

    assert_eq!(error, "independent Control RPC deadline exceeded");
    let error = listener
        .accept()
        .expect_err("no connection may have been queued");
    assert_eq!(error.kind(), std::io::ErrorKind::WouldBlock);
}
