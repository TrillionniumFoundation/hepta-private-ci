use std::io;
use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::net::TcpStream;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use super::PROTOCOL_VERSION_TLS_ALERT;

const MAX_TRAILING_CLIENT_BYTES: usize = 65_536;

pub(super) fn send_protocol_version_alert(stream: &mut TcpStream) -> io::Result<()> {
    let timeout = stream.read_timeout()?.ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "TLS fixture requires a read timeout",
        )
    })?;
    let deadline = Instant::now() + timeout;
    let mut header = [0_u8; 5];
    read_exact_before(stream, &mut header, deadline)?;
    let length = usize::from(u16::from_be_bytes([header[3], header[4]]));
    if header[0] != 22 || length == 0 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "expected a nonempty TLS handshake record",
        ));
    }
    // The wire length bounds this allocation to 65,535 bytes. A TCP read is not a
    // record boundary; leaving part of the ClientHello unread can cause a reset.
    let mut payload = vec![0_u8; length];
    read_exact_before(stream, &mut payload, deadline)?;
    stream.set_write_timeout(Some(time_left(deadline)?))?;
    stream.write_all(PROTOCOL_VERSION_TLS_ALERT)?;
    stream.flush()?;

    // Deliver the alert before retiring the receive side. In particular, a TLS
    // 1.3 peer may already have sent a compatibility record after its ClientHello.
    // Set nonblocking mode before shutdown: Darwin rejects socket timeout changes
    // once both directions have closed, even when a read can still return EOF.
    stream.set_nonblocking(true)?;
    if let Err(error) = stream.shutdown(Shutdown::Write)
        && !matches!(
            error.kind(),
            io::ErrorKind::NotConnected | io::ErrorKind::ConnectionReset
        )
    {
        return Err(error);
    }
    let mut trailing = 0;
    let mut buffer = [0_u8; 4_096];
    loop {
        let remaining = time_left(deadline)?;
        match stream.read(&mut buffer) {
            Ok(0) => return Ok(()),
            Ok(count) => {
                trailing += count;
                if trailing > MAX_TRAILING_CLIENT_BYTES {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidData,
                        "TLS fixture peer exceeded the bounded close drain",
                    ));
                }
            }
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::ConnectionReset | io::ErrorKind::NotConnected
                ) =>
            {
                // The peer may abort after receiving the fatal alert.
                return Ok(());
            }
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                thread::sleep(remaining.min(Duration::from_millis(1)));
            }
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(error),
        }
    }
}

fn read_exact_before(
    stream: &mut TcpStream,
    mut buffer: &mut [u8],
    deadline: Instant,
) -> io::Result<()> {
    while !buffer.is_empty() {
        let count = read_before(stream, buffer, deadline)?;
        if count == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "TLS peer closed within its handshake record",
            ));
        }
        buffer = &mut buffer[count..];
    }
    Ok(())
}

fn read_before(stream: &mut TcpStream, buffer: &mut [u8], deadline: Instant) -> io::Result<usize> {
    loop {
        stream.set_read_timeout(Some(time_left(deadline)?))?;
        match stream.read(buffer) {
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            result => return result,
        }
    }
}

fn time_left(deadline: Instant) -> io::Result<Duration> {
    deadline
        .checked_duration_since(Instant::now())
        .filter(|duration| !duration.is_zero())
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::TimedOut,
                "TLS fixture close deadline elapsed",
            )
        })
}
