use super::*;
use pretty_assertions::assert_eq;
use std::os::fd::AsRawFd;
use std::os::fd::IntoRawFd;

fn arguments(handoff: i32, control: i32, notes: i32) -> Vec<OsString> {
    [
        ("--root-production-profile", "notes-organ-v1".to_owned()),
        ("--root-production-handoff-fd", handoff.to_string()),
        ("--root-production-uid", "12345".to_owned()),
        ("--root-production-gid", "12346".to_owned()),
        ("--root-production-control-fd", control.to_string()),
        ("--notes-production-handoff-fd", notes.to_string()),
        ("--notes-objective-profile-digest", "1".repeat(/*n*/ 64)),
        ("--root-production-lifetime-ms", "300000".to_owned()),
        ("--authbus-trust-file", "authbus-trust".to_owned()),
        ("--authbus-checkpoint-file", "authbus-checkpoint".to_owned()),
        ("--objective-profile-file", "objective-profile".to_owned()),
    ]
    .into_iter()
    .flat_map(|(flag, value)| [OsString::from(flag), OsString::from(value)])
    .collect()
}

#[test]
fn finite_root_inputs_keep_real_descriptors_and_one_session_end()
-> Result<(), Box<dyn std::error::Error>> {
    let (handoff, root) = UnixDatagram::pair()?;
    let (notes, application) = UnixDatagram::pair()?;
    let directory = tempfile::tempdir()?;
    let control =
        std::os::unix::net::UnixListener::bind(directory.path().join("notes-control.sock"))?;
    let mut input = arguments(
        handoff.into_raw_fd(),
        control.into_raw_fd(),
        notes.into_raw_fd(),
    );
    input.extend([
        OsString::from("--evidence-recovery-frontier-file"),
        OsString::from("recovery-frontier"),
        OsString::from("--evidence-recovery-frontier-trust-file"),
        OsString::from("recovery-trust"),
    ]);
    let expected = input[16..].to_vec();
    let (launch, ordinary) = parse(input)?;
    let launch = launch.ok_or("finite Root profile was not selected")?;
    assert_eq!(ordinary, expected);
    assert_eq!(
        launch.session_end.duration_since(launch.deadline),
        Duration::from_secs(/*secs*/ 270)
    );
    assert_eq!(launch.uid, 12345);
    assert_eq!(launch.gid, 12346);
    root.send(b"root")?;
    application.send(b"notes")?;
    let mut bytes = [0_u8; 8];
    assert_eq!(launch.handoff.recv(&mut bytes)?, 4);
    assert_eq!(&bytes[..4], b"root");
    assert_eq!(launch.notes.recv(&mut bytes)?, 5);
    assert_eq!(&bytes[..5], b"notes");
    for fd in [
        launch.handoff.as_raw_fd(),
        launch.control.as_raw_fd(),
        launch.notes.as_raw_fd(),
    ] {
        // SAFETY: each live descriptor remains held by the parsed launch.
        let flags = unsafe { libc::fcntl(fd, libc::F_GETFD) };
        assert!(flags >= 0 && flags & libc::FD_CLOEXEC != 0);
    }
    Ok(())
}

#[test]
fn partial_recovery_trust_is_rejected_before_descriptor_adoption() {
    for flag in RECOVERY_FLAGS {
        let mut input = arguments(i32::MAX, i32::MAX - 1, i32::MAX - 2);
        input.extend([OsString::from(flag), OsString::from("one-input")]);
        let error = parse(input)
            .err()
            .expect("partial recovery trust must be refused");
        assert!(
            matches!(error, AgentdError::Invalid(ref message) if message.contains("must be supplied together"))
        );
    }
    let ordinary = vec![OsString::from("--unchanged"), OsString::from("value")];
    let (launch, returned) = parse(ordinary.clone()).expect("ordinary arguments stay untouched");
    assert!(launch.is_none());
    assert_eq!(returned, ordinary);
}
