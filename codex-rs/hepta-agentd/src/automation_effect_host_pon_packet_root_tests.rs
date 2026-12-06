use super::super::tests::Fixture;
use super::*;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;
use std::time::Duration;

#[tokio::test]
async fn packet_root_reads_exact_relative_material_and_rejects_filesystem_aliases()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let directory = tempfile::tempdir()?;
    let root_path = directory.path().canonicalize()?;
    let nested = root_path.join("nested");
    fs::create_dir(&nested)?;
    fs::set_permissions(&nested, fs::Permissions::from_mode(0o700))?;
    let path = nested.join("accept.packet");
    let wire = vec![0xa5; 49_733];
    fs::write(&path, &wire)?;
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600))?;
    let packet = AutomationPonPacketV1 {
        relative_path: "nested/accept.packet".to_string(),
        byte_length: wire.len() as u64,
        payload_sha256: Sha256Digest::for_bytes(&wire),
    };
    let root = PonPacketRoot::open(&root_path, &fixture.identity)?;
    let read =
        |packet: &AutomationPonPacketV1| root.read(packet, Instant::now() + Duration::from_secs(2));
    assert_eq!(read(&packet)?, wire);
    let mut changed = packet.clone();
    changed.byte_length -= 1;
    assert!(read(&changed).is_err());
    changed = packet.clone();
    changed.payload_sha256 = Sha256Digest::for_bytes(b"other");
    assert!(read(&changed).is_err());
    fs::write(&path, vec![0xa4; wire.len()])?;
    assert!(read(&packet).is_err());
    fs::write(&path, &wire)?;
    let alias = nested.join("alias");
    symlink(&path, &alias)?;
    changed = packet.clone();
    changed.relative_path = "nested/alias".to_string();
    assert!(read(&changed).is_err());
    fs::remove_file(&alias)?;
    fs::hard_link(&path, &alias)?;
    assert!(read(&packet).is_err());
    fs::remove_file(&alias)?;
    fs::set_permissions(&path, fs::Permissions::from_mode(0o620))?;
    assert!(read(&packet).is_err());
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600))?;
    symlink(&nested, root_path.join("link"))?;
    changed = packet.clone();
    changed.relative_path = "link/accept.packet".to_string();
    assert!(read(&changed).is_err());
    let fifo = nested.join("fifo");
    rustix::fs::mkfifoat(
        rustix::fs::CWD,
        &fifo,
        rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
    )?;
    changed = packet.clone();
    changed.relative_path = "nested/fifo".to_string();
    let started = Instant::now();
    assert!(read(&changed).is_err());
    assert!(started.elapsed() < Duration::from_secs(1));
    fs::set_permissions(&nested, fs::Permissions::from_mode(0o720))?;
    assert!(read(&packet).is_err());
    fs::set_permissions(&nested, fs::Permissions::from_mode(0o700))?;
    assert_eq!(read(&packet)?, wire);
    assert!(root.read(&packet, Instant::now()).is_err());
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn packet_root_replacement_and_agent_namespace_overlap_are_refused() -> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let container = tempfile::tempdir()?;
    let root_path = container.path().canonicalize()?.join("packets");
    fs::create_dir(&root_path)?;
    fs::set_permissions(&root_path, fs::Permissions::from_mode(0o700))?;
    let root = PonPacketRoot::open(&root_path, &fixture.identity)?;
    let displaced = root_path.with_extension("displaced");
    fs::rename(&root_path, &displaced)?;
    fs::create_dir(&root_path)?;
    fs::set_permissions(&root_path, fs::Permissions::from_mode(0o700))?;
    assert!(root.verify_identity().is_err());
    fs::remove_dir(&root_path)?;
    symlink(&displaced, &root_path)?;
    assert!(root.verify_identity().is_err());
    assert!(PonPacketRoot::open(&root_path, &fixture.identity).is_err());
    for owned in [
        &fixture.identity.home_root,
        &fixture.identity.run_root,
        &fixture.identity.workspace,
    ] {
        assert!(PonPacketRoot::open(owned, &fixture.identity).is_err());
        let child = owned.join("packets");
        fs::create_dir_all(&child)?;
        assert!(PonPacketRoot::open(&child, &fixture.identity).is_err());
        if let Some(parent) = owned.parent() {
            assert!(PonPacketRoot::open(parent, &fixture.identity).is_err());
        }
    }
    fixture.store.close().await;
    Ok(())
}
