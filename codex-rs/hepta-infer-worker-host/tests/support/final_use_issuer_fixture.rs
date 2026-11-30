//! Small process fixture for the Unix final-use protocol; contains no signer.
#![forbid(unsafe_code)]

#[cfg(unix)]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    use std::io::Read;
    use std::io::Write;
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::net::UnixListener;
    use std::path::PathBuf;

    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 3 {
        return Err("expected socket, exact request file, and signed response file".into());
    }
    let socket = PathBuf::from(&args[0]);
    let expected = std::fs::read(&args[1])?;
    let response = std::fs::read(&args[2])?;
    if expected.is_empty()
        || expected.len() > 16 * 1024
        || response.is_empty()
        || response.len() > 64 * 1024
    {
        return Err("fixture frame bounds".into());
    }
    // This process must create the listener itself so SO_PEERCRED pins this
    // executable, rather than a listener inherited from the large test runner.
    let listener = UnixListener::bind(socket)?;
    std::fs::set_permissions(&args[0], std::fs::Permissions::from_mode(0o660))?;
    std::io::stdout().write_all(b"ready\n")?;
    std::io::stdout().flush()?;
    let (mut stream, _) = listener.accept()?;
    stream.set_read_timeout(Some(std::time::Duration::from_secs(30)))?;
    stream.set_write_timeout(Some(std::time::Duration::from_secs(30)))?;
    let mut length = [0_u8; 4];
    stream.read_exact(&mut length)?;
    let length = usize::try_from(u32::from_be_bytes(length))?;
    if length == 0 || length > 16 * 1024 {
        return Err("fixture request frame bound".into());
    }
    let mut request = vec![0_u8; length];
    stream.read_exact(&mut request)?;
    if request != expected {
        return Err("fixture request did not match the exact prepared binding".into());
    }
    stream.write_all(&u32::try_from(response.len())?.to_be_bytes())?;
    stream.write_all(&response)?;
    stream.flush()?;

    // The parent releases this process only after the real authorizer's post-read
    // peer check and token entry have completed. Early parent exit closes stdin.
    let mut release = [0_u8; 1];
    match std::io::stdin().read(&mut release)? {
        0 => Ok(()),
        1 if release[0] == b'x' => Ok(()),
        _ => Err("unexpected fixture release".into()),
    }
}

#[cfg(not(unix))]
fn main() {
    eprintln!("the final-use process fixture requires Unix");
    std::process::exit(1);
}
