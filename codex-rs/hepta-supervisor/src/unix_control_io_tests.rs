use std::io;
use std::io::Read;
use std::io::Write;
use std::os::unix::net::UnixStream;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::super::HEALTH_PROBE_IO_TIMEOUT;
use super::ControlStream;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[test]
fn expired_exchange_neither_consumes_ready_bytes_nor_writes_a_request() -> TestResult {
    let (stream, mut peer) = UnixStream::pair()?;
    stream.set_nonblocking(/*nonblocking*/ true)?;
    peer.set_nonblocking(/*nonblocking*/ true)?;
    peer.write_all(b"reply\n")?;
    let mut control = ControlStream {
        stream,
        deadline: Instant::now(),
    };
    let mut received = [0_u8; 6];
    assert!(
        matches!(control.read(&mut received), Err(error) if error.kind() == io::ErrorKind::TimedOut)
    );
    assert!(
        matches!(control.write_all(b"request\n"), Err(error) if error.kind() == io::ErrorKind::TimedOut)
    );
    assert_eq!(received, [0; 6]);
    control.stream.read_exact(&mut received)?;
    assert_eq!(&received, b"reply\n");
    assert!(
        matches!(peer.read(&mut received), Err(error) if error.kind() == io::ErrorKind::WouldBlock)
    );
    Ok(())
}

#[test]
fn saturated_send_queue_consumes_the_existing_exchange_deadline() -> TestResult {
    let (stream, _peer) = UnixStream::pair()?;
    stream.set_nonblocking(/*nonblocking*/ true)?;
    let mut control = ControlStream {
        stream,
        deadline: Instant::now() + HEALTH_PROBE_IO_TIMEOUT,
    };
    let mut saturated = false;
    for _ in 0..4096 {
        match control.stream.write(&[0x5a; 8192]) {
            Ok(0) => return Err(io::Error::new(io::ErrorKind::WriteZero, "fill send queue").into()),
            Ok(_) => {}
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                saturated = true;
                break;
            }
            Err(error) => return Err(error.into()),
        }
    }
    assert!(saturated, "the real Unix send queue was not exhausted");
    assert!(
        Instant::now() < control.deadline,
        "the fixture consumed the exchange budget before waiting for writable readiness"
    );
    assert!(
        matches!(control.write_all(&[0x42; 8192]), Err(error) if error.kind() == io::ErrorKind::TimedOut)
    );
    Ok(())
}

#[test]
fn deadline_stream_keeps_a_complete_reply_from_a_normally_closed_peer() -> TestResult {
    let (stream, mut peer) = UnixStream::pair()?;
    stream.set_nonblocking(/*nonblocking*/ true)?;
    peer.write_all(b"complete\n")?;
    drop(peer);
    let control = ControlStream {
        stream,
        deadline: Instant::now() + HEALTH_PROBE_IO_TIMEOUT,
    };
    let response = super::super::read_agent_drain_response(control)?;
    assert_eq!(response, b"complete\n");
    Ok(())
}
