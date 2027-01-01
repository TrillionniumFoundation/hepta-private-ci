use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::net::TcpStream;
use std::time::Duration;

use pretty_assertions::assert_eq;

use super::PROTOCOL_VERSION_TLS_ALERT;
use super::spawn_protocol_version_rejection_server;

#[test]
fn protocol_alert_survives_a_large_client_hello_without_tcp_reset() {
    let (url, attempts, stop_server) =
        spawn_protocol_version_rejection_server(/*maximum_attempts*/ 1)
            .expect("start TLS rejection fixture");
    let destination = reqwest::Url::parse(&url).expect("valid fixture URL");
    let mut stream = TcpStream::connect((
        destination.host_str().expect("fixture host"),
        destination.port().expect("fixture port"),
    ))
    .expect("connect to TLS rejection fixture");
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .expect("set client read timeout");
    stream
        .set_write_timeout(Some(Duration::from_secs(5)))
        .expect("set client write timeout");

    // One complete plaintext handshake record exceeds the old single-read buffer.
    // The fixture only rejects negotiation; it does not parse a ClientHello body.
    let mut record = vec![22, 3, 3, 0x20, 0];
    record.extend_from_slice(&[1, 0, 0x1f, 0xfc]);
    record.resize(8_197, 0);
    stream
        .write_all(&record)
        .expect("send the large ClientHello");
    stream
        .shutdown(Shutdown::Write)
        .expect("half-close client writes before reading the alert");

    let mut response = Vec::new();
    let read_result = stream.read_to_end(&mut response);
    let _ = stop_server.send(());
    assert!(
        read_result.is_ok(),
        "the fixture must deliver a TLS alert and clean EOF, not a TCP reset: {read_result:?}"
    );
    assert_eq!(response, PROTOCOL_VERSION_TLS_ALERT);
    let observed_attempts = attempts
        .recv_timeout(Duration::from_secs(5))
        .expect("fixture server should finish")
        .expect("fixture server should send the alert and drain to EOF");
    assert_eq!(observed_attempts, 1);
}
