use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;
use serde_json::json;

use super::read_owner_only_json;

#[test]
fn owner_document_reads_and_rejects_permissions_links_and_size() -> super::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("authority.json");
    std::fs::write(&path, br#"{"revision":7}"#)?;
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))?;
    let value: serde_json::Value = read_owner_only_json(&path, "authority", 64)?;
    assert_eq!(value, json!({"revision": 7}));

    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o640))?;
    assert!(read_owner_only_json::<serde_json::Value>(&path, "authority", 64).is_err());
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))?;
    let link = directory.path().join("linked.json");
    std::fs::hard_link(&path, &link)?;
    assert!(read_owner_only_json::<serde_json::Value>(&path, "authority", 64).is_err());
    std::fs::remove_file(&link)?;
    std::os::unix::fs::symlink(&path, &link)?;
    assert!(read_owner_only_json::<serde_json::Value>(&link, "authority", 64).is_err());
    assert!(read_owner_only_json::<serde_json::Value>(&path, "authority", 4).is_err());
    assert!(
        read_owner_only_json::<serde_json::Value>(
            std::path::Path::new("authority.json"),
            "authority",
            64
        )
        .is_err()
    );
    std::fs::write(&path, b"")?;
    assert!(read_owner_only_json::<serde_json::Value>(&path, "authority", 64).is_err());
    directory.close()?;
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn authority_readers_reject_fifo_without_waiting_for_a_writer() -> super::Result<()> {
    use std::os::unix::fs::OpenOptionsExt;
    use std::path::Path;
    use std::time::Duration;

    type Reader = fn(&Path) -> bool;
    let readers: [(&str, Reader); 3] = [
        ("document", |path| {
            read_owner_only_json::<serde_json::Value>(path, "authority", 64).is_err()
        }),
        ("final-use", |path| {
            crate::final_use_authorizer::UnixFinalUseAuthorizer::open(path).is_err()
        }),
        ("output-vault", |path| {
            crate::unix_output_protector::UnixOutputProtector::open(path).is_err()
        }),
    ];
    for (name, read) in readers {
        let directory = tempfile::tempdir()?;
        let fifo = directory.path().join("authority.fifo");
        assert!(
            std::process::Command::new("mkfifo")
                .arg(&fifo)
                .status()?
                .success()
        );
        let reader_path = fifo.clone();
        let (sender, receiver) = std::sync::mpsc::channel();
        let reader = std::thread::spawn(move || {
            let rejected = read(&reader_path);
            let _ = sender.send(rejected);
        });
        let observed = receiver.recv_timeout(Duration::from_secs(5));
        // If a blocking-open regression occurs, a Linux nonblocking O_RDWR
        // rescue handle releases the reader before failing the original oracle.
        let rescue = if observed.is_err() {
            Some(
                std::fs::OpenOptions::new()
                    .read(true)
                    .write(true)
                    .custom_flags(libc::O_NONBLOCK)
                    .open(&fifo)?,
            )
        } else {
            None
        };
        reader.join().map_err(|_| "authority reader panicked")?;
        drop(rescue);
        assert!(observed.is_ok(), "{name} waited for a FIFO writer");
        assert!(observed?, "{name} accepted a FIFO document");
        directory.close()?;
    }
    Ok(())
}
