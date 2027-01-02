use super::*;
use pretty_assertions::assert_eq;

#[test]
fn complete_buffered_frame_survives_the_original_peer_closing() {
    let (mut stream, mut peer) = UnixStream::pair().expect("original connected pair");
    let expected = serde_json::json!({"complete": true});
    let bytes = serde_json::to_vec(&expected).expect("bounded original frame");
    let size = u32::try_from(bytes.len()).expect("bounded frame length");
    peer.write_all(&size.to_be_bytes())
        .expect("original frame header");
    peer.write_all(&bytes).expect("original frame body");
    drop(peer);

    let observed: serde_json::Value =
        read_frame(&mut stream, Instant::now(), Duration::from_secs(/*secs*/ 1))
            .expect("complete buffered frame remains readable after original peer close");

    assert_eq!(observed, expected);
}

#[test]
fn truncated_buffered_frame_is_refused_after_the_original_peer_closes() {
    let (mut stream, mut peer) = UnixStream::pair().expect("original connected pair");
    peer.write_all(&8_u32.to_be_bytes())
        .expect("original claimed frame length");
    peer.write_all(b"{").expect("original incomplete body");
    drop(peer);

    let error = read_frame::<serde_json::Value>(
        &mut stream,
        Instant::now(),
        Duration::from_secs(/*secs*/ 1),
    )
    .expect_err("peer close cannot complete a truncated frame");

    assert_eq!(error, "independent Control RPC ended before full frame");
}
