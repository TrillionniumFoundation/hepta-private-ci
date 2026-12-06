use std::io::ErrorKind;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

use ed25519_dalek::SigningKey;
use socket2::Domain;
use socket2::SockAddr;
use socket2::Socket;
use socket2::Type;

use super::CellSplitControlHighwaterUnixPortV1;
use crate::cell_split_cns_runtime_port::CellSplitIndependentControlObserverV1;

#[test]
fn saturated_accept_queue_cannot_stall_observer_or_advance_ratchet() {
    let directory = tempfile::tempdir().expect("private test directory");
    let path = directory.path().join("observer.sock");
    let address = SockAddr::unix(&path).expect("owned Unix address");
    let listener =
        Socket::new(Domain::UNIX, Type::STREAM, /*protocol*/ None).expect("owned Unix listener");
    listener.bind(&address).expect("bind private socket");
    listener
        .listen(/*backlog*/ 0)
        .expect("small accept backlog");
    listener
        .set_nonblocking(/*nonblocking*/ true)
        .expect("bounded setup and cleanup accepts");

    let mut queued = Vec::new();
    let mut saturated = false;
    for _ in 0..16 {
        let connection =
            Socket::new(Domain::UNIX, Type::STREAM, /*protocol*/ None).expect("filler socket");
        connection
            .set_nonblocking(/*nonblocking*/ true)
            .expect("bounded backlog probe");
        match connection.connect(&address) {
            Ok(()) => queued.push(connection),
            Err(error) if error.kind() == ErrorKind::WouldBlock => {
                saturated = true;
                break;
            }
            Err(error) => panic!("unexpected queue probe error: {error}"),
        }
    }
    assert!(
        saturated,
        "observe WouldBlock, never guess saturation from a sleep"
    );
    assert!(!queued.is_empty());

    // The address works after releasing one queue slot.
    let (accepted, _) = listener.accept().expect("one queued connection");
    drop(accepted);
    let reachable = Socket::new(Domain::UNIX, Type::STREAM, /*protocol*/ None)
        .expect("positive-control socket");
    reachable
        .set_nonblocking(/*nonblocking*/ true)
        .expect("bounded positive control");
    reachable
        .connect(&address)
        .expect("same endpoint accepts after freeing a slot");
    queued.push(reachable);
    let still_full =
        Socket::new(Domain::UNIX, Type::STREAM, /*protocol*/ None).expect("fresh full-queue probe");
    still_full
        .set_nonblocking(/*nonblocking*/ true)
        .expect("bounded full-queue probe");
    assert_eq!(
        still_full
            .connect(&address)
            .expect_err("queue remains full")
            .kind(),
        ErrorKind::WouldBlock
    );
    drop(still_full);

    let signer = SigningKey::from_bytes(&[81; 32]);
    let mut observer = CellSplitControlHighwaterUnixPortV1::new(
        path,
        signer.verifying_key(),
        "independent-control-observer".to_owned(),
        Duration::from_millis(20),
    )
    .expect("valid independently pinned observer");
    let before = observer.seen.clone();
    let (started_tx, started_rx) = mpsc::sync_channel(/*bound*/ 1);
    let (result_tx, result_rx) = mpsc::sync_channel(/*bound*/ 1);
    let worker = thread::spawn(move || {
        started_tx.send(()).expect("report worker start");
        let result = observer.read_signed_highwater("split-1", "scope-1", &"ab".repeat(32));
        let unchanged = observer.seen == before;
        let _ = result_tx.send((result, unchanged));
    });

    // This is a test observation/cleanup bound, not a larger client RPC budget.
    let outcome = started_rx
        .recv_timeout(Duration::from_secs(2))
        .and_then(|()| result_rx.recv_timeout(Duration::from_millis(250)));

    // Close before asserting, so the old blocking connect cannot leak a worker.
    drop(listener);
    drop(queued);
    worker.join().expect("owned observer worker");
    let (result, unchanged) =
        outcome.expect("query must finish before the saturated listener is released");
    assert!(
        result.is_err(),
        "a full queue cannot produce signed evidence"
    );
    assert!(unchanged, "failed connection cannot advance the ratchet");
}
