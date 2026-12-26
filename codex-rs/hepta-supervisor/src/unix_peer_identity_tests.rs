#![cfg(any(target_os = "linux", target_os = "macos"))]

use std::io;
use std::os::unix::net::UnixListener;
use std::os::unix::net::UnixStream;
use std::process::Child;
use std::process::Command;
use std::time::Duration;

use pretty_assertions::assert_eq;

use super::AgentHealthProbeIdentity;
use super::peer_identity;
use super::process_ref::ProcessRef;
use super::read_agent_drain_frame;
use super::socket_fixture_io::FixtureIo;
use super::socket_fixture_io::FrameEnd;

struct OwnedChild(Child);

impl OwnedChild {
    fn spawn() -> Self {
        Self(
            Command::new("/bin/sleep")
                .arg("30")
                .spawn()
                .expect("spawn owned identity fixture"),
        )
    }
}

impl Drop for OwnedChild {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[test]
fn socket_pair_accepts_its_actual_process_identity() -> io::Result<()> {
    let (first, second) = UnixStream::pair()?;
    peer_identity::ensure_process_peer(&first, std::process::id())?;
    peer_identity::ensure_process_peer(&second, std::process::id())
}

#[test]
fn socket_pair_rejects_another_owned_child_and_invalid_identity() -> io::Result<()> {
    let child = OwnedChild::spawn();
    let (stream, _peer) = UnixStream::pair()?;
    assert_eq!(
        peer_identity::ensure_process_peer(&stream, child.0.id())
            .expect_err("different process")
            .kind(),
        io::ErrorKind::PermissionDenied
    );
    for pid in [0, u32::MAX] {
        assert_eq!(
            peer_identity::ensure_process_peer(&stream, pid)
                .expect_err("invalid PID")
                .kind(),
            io::ErrorKind::InvalidInput
        );
    }
    Ok(())
}

#[test]
fn retired_lifetime_prevents_a_control_frame_write() -> Result<(), Box<dyn std::error::Error>> {
    let mut child = OwnedChild::spawn();
    let reference = ProcessRef::open(child.0.id())?.expect("owned fixture is live");
    child.0.kill()?;
    child.0.wait()?;
    assert!(reference.exited()?);
    let temp = tempfile::Builder::new()
        .prefix("hsup-peer-")
        .tempdir_in("/tmp")?;
    let identity = AgentHealthProbeIdentity {
        agent_id: codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        spawn_generation: 1,
        process_id: std::process::id(),
        workspace: temp.path().to_path_buf(),
        home_root: temp.path().join("home"),
        run_root: temp.path().join("run"),
        control_socket: temp.path().join("control.sock"),
    };
    let listener = UnixListener::bind(&identity.control_socket)?;
    let (closed, wait_for_close) = std::sync::mpsc::sync_channel::<()>(/*bound*/ 1);
    let server = std::thread::spawn(move || -> io::Result<Vec<u8>> {
        let (stream, _) = listener.accept()?;
        wait_for_close
            .recv_timeout(Duration::from_secs(/*secs*/ 2))
            .expect("rejected client closes before accepted-peer I/O setup");
        FixtureIo::new(stream, Duration::from_secs(/*secs*/ 2))?.read_frame(FrameEnd::Eof)
    });
    let error = read_agent_drain_frame(&identity, Some(&reference), b"control fixture\n")
        .expect_err("ended lifetime");
    closed
        .send(())
        .expect("release accepted peer after client rejection");
    assert_eq!(error.kind(), io::ErrorKind::NotFound);
    assert_eq!(
        server.join().expect("owned server completes")?,
        Vec::<u8>::new()
    );
    Ok(())
}
