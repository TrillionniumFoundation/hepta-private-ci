use std::io::ErrorKind;

use pretty_assertions::assert_eq;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

use super::*;

#[tokio::test]
async fn prepare_private_socket_directory_creates_directory() {
    let temp_dir = tempfile::TempDir::new().expect("temp dir");
    let socket_dir = temp_dir.path().join("app-server-control");

    prepare_private_socket_directory(&socket_dir)
        .await
        .expect("socket dir should be created");

    assert!(socket_dir.is_dir());
}

#[cfg(unix)]
#[tokio::test]
async fn prepare_private_socket_directory_sets_existing_permissions_to_owner_only() {
    use std::os::unix::fs::PermissionsExt;

    let temp_dir = tempfile::TempDir::new().expect("temp dir");
    for mode in [0o755, 0o600] {
        let socket_dir = temp_dir.path().join(format!("app-server-control-{mode:o}"));
        std::fs::create_dir(&socket_dir).expect("socket dir should be created");
        std::fs::set_permissions(&socket_dir, std::fs::Permissions::from_mode(mode))
            .expect("socket dir permissions should be changed");

        prepare_private_socket_directory(&socket_dir)
            .await
            .expect("socket dir permissions should be set exactly");

        let mode = std::fs::metadata(&socket_dir)
            .expect("socket dir metadata")
            .permissions()
            .mode();
        assert_eq!(mode & 0o777, 0o700);
    }
}

#[tokio::test]
async fn absent_rendezvous_is_not_stale_socket_path() {
    let temp_dir = tempfile::TempDir::new().expect("temp dir");
    let missing_socket = temp_dir.path().join("already-unlinked");

    assert!(
        !is_stale_socket_path(&missing_socket)
            .await
            .expect("a missing rendezvous must be treated as absent, not a hard failure")
    );
    assert!(!missing_socket.exists());
}

#[cfg(unix)]
#[tokio::test]
async fn regular_file_path_is_not_stale_socket_path() {
    let temp_dir = tempfile::TempDir::new().expect("temp dir");
    let regular_file = temp_dir.path().join("not-a-socket");
    std::fs::write(&regular_file, b"not a socket").expect("regular file should be created");

    assert!(
        !is_stale_socket_path(&regular_file)
            .await
            .expect("stale socket check should succeed")
    );
}

#[tokio::test]
async fn bound_listener_path_is_stale_socket_path() {
    let temp_dir = tempfile::TempDir::new().expect("temp dir");
    let socket_path = temp_dir.path().join("socket");
    let _listener = match UnixListener::bind(&socket_path).await {
        Ok(listener) => listener,
        Err(err) if err.kind() == ErrorKind::PermissionDenied => {
            eprintln!("skipping test: failed to bind unix socket: {err}");
            return;
        }
        Err(err) => panic!("failed to bind test socket: {err}"),
    };

    assert!(
        is_stale_socket_path(&socket_path)
            .await
            .expect("stale socket check should succeed")
    );
}

#[tokio::test]
async fn stream_round_trips_data_between_listener_and_client() {
    let temp_dir = tempfile::TempDir::new().expect("temp dir");
    let socket_path = temp_dir.path().join("socket");
    let mut listener = match UnixListener::bind(&socket_path).await {
        Ok(listener) => listener,
        Err(err) if err.kind() == ErrorKind::PermissionDenied => {
            eprintln!("skipping test: failed to bind unix socket: {err}");
            return;
        }
        Err(err) => panic!("failed to bind test socket: {err}"),
    };

    let server_task = tokio::spawn(async move {
        let mut server_stream = listener.accept().await.expect("connection should accept");
        let mut request = [0; 7];
        server_stream
            .read_exact(&mut request)
            .await
            .expect("server should read request");
        assert_eq!(&request, b"request");
        server_stream
            .write_all(b"response")
            .await
            .expect("server should write response");
    });

    let mut client_stream = UnixStream::connect(&socket_path)
        .await
        .expect("client should connect");
    client_stream
        .write_all(b"request")
        .await
        .expect("client should write request");
    let mut response = [0; 8];
    client_stream
        .read_exact(&mut response)
        .await
        .expect("client should read response");
    assert_eq!(&response, b"response");

    server_task.await.expect("server task should join");
}

async fn connected_streams() -> std::io::Result<(tempfile::TempDir, UnixStream, UnixStream)> {
    let temp_dir = tempfile::TempDir::new()?;
    let socket_path = temp_dir.path().join("socket");
    let mut listener = UnixListener::bind(&socket_path).await?;
    let (server_stream, client_stream) =
        tokio::try_join!(listener.accept(), UnixStream::connect(&socket_path))?;
    Ok((temp_dir, server_stream, client_stream))
}

#[cfg(any(
    target_os = "linux",
    target_os = "android",
    target_os = "macos",
    target_os = "ios",
    target_os = "freebsd",
    target_os = "openbsd",
    target_os = "netbsd",
    target_os = "dragonfly"
))]
#[tokio::test]
async fn peer_identity_gate_accepts_same_user_on_supported_platforms() -> std::io::Result<()> {
    let (_temp_dir, server_stream, client_stream) = connected_streams().await?;
    server_stream.ensure_current_user_peer()?;
    ensure_current_user_peer(&client_stream)?;
    Ok(())
}

#[cfg(not(any(
    target_os = "linux",
    target_os = "android",
    target_os = "macos",
    target_os = "ios",
    target_os = "freebsd",
    target_os = "openbsd",
    target_os = "netbsd",
    target_os = "dragonfly"
)))]
#[tokio::test]
async fn peer_identity_gate_rejects_on_unsupported_platforms() -> std::io::Result<()> {
    let (_temp_dir, server_stream, client_stream) = connected_streams().await?;
    for result in [
        server_stream.ensure_current_user_peer(),
        ensure_current_user_peer(&client_stream),
    ] {
        assert!(matches!(result, Err(error) if error.kind() == ErrorKind::Unsupported));
    }
    Ok(())
}

#[tokio::test]
async fn stopped_listener_path_can_be_cleaned_and_rebound() {
    let temp_dir = tempfile::TempDir::new().expect("temp dir");
    let socket_path = temp_dir.path().join("rebind");
    let listener = UnixListener::bind(&socket_path)
        .await
        .expect("first listener should bind");
    drop(listener);

    assert!(
        is_stale_socket_path(&socket_path)
            .await
            .expect("inspect the rendezvous entry itself")
    );
    tokio::fs::remove_file(&socket_path)
        .await
        .expect("remove stopped listener rendezvous");
    let _rebound = UnixListener::bind(&socket_path)
        .await
        .expect("the same owned path should bind again");
}
