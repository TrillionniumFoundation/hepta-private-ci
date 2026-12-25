//! Small process-identity fixture that relays the real signed authority protocol.
//! Signing remains in the shared test fixture; this peer only transfers frames.

#![forbid(unsafe_code)]

#[cfg(target_os = "linux")]
fn copy_frame(
    reader: &mut impl std::io::Read,
    writer: &mut impl std::io::Write,
) -> std::io::Result<()> {
    let mut length = [0_u8; 4];
    reader.read_exact(&mut length)?;
    let size = usize::try_from(u32::from_be_bytes(length)).map_err(std::io::Error::other)?;
    if size == 0 || size > 64 * 1024 {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "invalid fixture frame length",
        ));
    }
    let mut frame = vec![0_u8; size];
    reader.read_exact(&mut frame)?;
    writer.write_all(&length)?;
    writer.write_all(&frame)?;
    writer.flush()
}

#[cfg(target_os = "linux")]
fn main() -> std::io::Result<()> {
    use std::io::Read;
    use std::io::Write;
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::net::UnixListener;

    let mut arguments = std::env::args_os().skip(1);
    let socket = arguments.next().ok_or_else(|| {
        std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "missing fixture socket path",
        )
    })?;
    let exchanges = match arguments.next() {
        Some(value) => value
            .to_str()
            .and_then(|value| value.parse::<usize>().ok())
            .ok_or_else(|| {
                std::io::Error::new(
                    std::io::ErrorKind::InvalidInput,
                    "invalid fixture exchange count",
                )
            })?,
        None => 1,
    };
    if !(1..=3).contains(&exchanges) || arguments.next().is_some() {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "fixture exchange count must be 1..=3",
        ));
    }
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    output.write_all(b"ready\n")?;
    output.flush()?;
    for _ in 0..exchanges {
        let (mut stream, _) = listener.accept()?;
        copy_frame(&mut stream, &mut output)?;
        copy_frame(&mut input, &mut stream)?;
    }
    // Remain alive until the test has completed the client's post-exchange pin check.
    let mut trailing = [0_u8; 1];
    if input.read(&mut trailing)? != 0 {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "unexpected fixture control byte",
        ));
    }
    Ok(())
}

#[cfg(not(target_os = "linux"))]
fn main() -> std::io::Result<()> {
    Err(std::io::Error::other(
        "the process-identity fixture is Linux-only",
    ))
}
