#![cfg(unix)]

use pretty_assertions::assert_eq;
use std::fs::File;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::Command;
use std::process::Output;

use ed25519_dalek::SigningKey;
use serde_json::Value;

type Result<T> = anyhow::Result<T>;
const DOMAIN: &str = "hepta.dev.native-record-memory.owner.v1";

struct Fixture {
    _directory: tempfile::TempDir,
    root: PathBuf,
    config: Value,
}

impl Fixture {
    fn new() -> Result<Self> {
        #[cfg(target_os = "linux")]
        let directory = match std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR") {
            Some(parent) => tempfile::Builder::new()
                .permissions(std::fs::Permissions::from_mode(0o700))
                .tempdir_in(parent)?,
            None => tempfile::Builder::new()
                .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
                .tempdir()?,
        };
        #[cfg(not(target_os = "linux"))]
        let directory = tempfile::Builder::new()
            .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
            .tempdir()?;
        let parent = directory.path().canonicalize()?;
        let root = parent.join("owner");
        let endpoint = parent.join("port");
        std::fs::create_dir(&root)?;
        std::fs::create_dir(&endpoint)?;
        std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700))?;
        // Darwin can inherit an endpoint group that the fixture owner cannot set SGID for.
        let endpoint_gid = rustix::process::getegid().as_raw();
        std::os::unix::fs::chown(&endpoint, None, Some(endpoint_gid))?;
        std::fs::set_permissions(&endpoint, std::fs::Permissions::from_mode(0o2710))?;
        let endpoint_metadata = std::fs::metadata(&endpoint)?;
        assert_eq!(
            (
                endpoint_metadata.uid(),
                endpoint_metadata.gid(),
                endpoint_metadata.mode() & 0o7777,
            ),
            (rustix::process::geteuid().as_raw(), endpoint_gid, 0o2710),
            "owned endpoint fixture identity",
        );
        let owner_uid = std::fs::metadata(&root)?.uid();
        let agent = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14";
        let config = serde_json::json!({
            "domain": DOMAIN, "owner_uid": owner_uid, "client_uid": owner_uid.checked_add(1).ok_or_else(|| anyhow::anyhow!("fixture UID overflow"))?,
            "socket_gid": std::fs::metadata(&endpoint)?.gid(), "socket": endpoint.join("owner.sock"),
            "verifying_key": SigningKey::from_bytes(&[51; 32]).verifying_key().to_bytes(),
            "lease": {"agent_id": agent, "authority_epoch": 1, "owner_epoch": 1, "lease_id": "dev-fixture-only", "generation": 1,
                "expires_at_unix_seconds": std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_secs() + 3600},
            "initial_cut": {"profile": "hepta:cognitive:exact-current-cut:v1", "owner_agent_id": agent,
                "schema_digest": "11".repeat(32), "state_digest": "22".repeat(32)}
        });
        let fixture = Self {
            _directory: directory,
            root,
            config,
        };
        fixture.write("owner.json", &serde_json::to_vec(&fixture.config)?)?;
        fixture.write("signing.key", &[51; 32])?;
        Ok(fixture)
    }

    fn write(&self, name: &str, raw: &[u8]) -> Result<()> {
        let path = self.root.join(name);
        std::fs::write(&path, raw)?;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
        Ok(())
    }

    fn invoke(&self, flag: &str) -> Result<Output> {
        Ok(
            Command::new(codex_utils_cargo_bin::cargo_bin("hepta-dev-memory-owner")?)
                .arg(flag)
                .arg(&self.root)
                .output()?,
        )
    }
}

#[test]
fn dev_owner_cli_private_state_is_create_only_locked_and_secret_free() -> Result<()> {
    let f = Fixture::new()?;
    let first = f.invoke("--initialize")?;
    assert!(
        first.status.success(),
        "{}",
        String::from_utf8_lossy(&first.stderr)
    );
    let status: Value = serde_json::from_slice(&first.stdout)?;
    assert_eq!(status["head"]["phase"], "Ready");
    let state_path = f.root.join("current.json");
    let raw = std::fs::read(&state_path)?;
    let state: Value = serde_json::from_slice(&raw)?;
    let token = state["body"]["token"]
        .as_str()
        .ok_or_else(|| anyhow::anyhow!("fixture token missing"))?;
    assert!(!String::from_utf8_lossy(&first.stdout).contains(token));
    assert!(!String::from_utf8_lossy(&first.stdout).contains(&"3".repeat(32)));
    assert_eq!(std::fs::metadata(&state_path)?.mode() & 0o7777, 0o600);
    assert!(!f.invoke("--initialize")?.status.success());
    let lock = File::options()
        .read(true)
        .write(true)
        .open(f.root.join("owner.lock"))?;
    lock.try_lock()?;
    assert!(!f.invoke("--status")?.status.success());
    drop(lock);
    let reopened = f.invoke("--status")?;
    assert!(
        reopened.status.success(),
        "{}",
        String::from_utf8_lossy(&reopened.stderr)
    );
    assert_eq!(serde_json::from_slice::<Value>(&reopened.stdout)?, status);
    assert_eq!(std::fs::read(&state_path)?, raw);
    Ok(())
}

#[test]
fn dev_owner_cli_refuses_authority_drift_and_unresolved_publication() -> Result<()> {
    let f = Fixture::new()?;
    assert!(f.invoke("--initialize")?.status.success());
    let original = std::fs::read(f.root.join("current.json"))?;
    let config = std::fs::read(f.root.join("owner.json"))?;
    f.write("owner.json", &[config.as_slice(), b" "].concat())?;
    assert!(!f.invoke("--status")?.status.success());
    f.write("owner.json", &config)?;
    f.write("current.next", b"unresolved publication; do not remove")?;
    assert!(!f.invoke("--status")?.status.success());
    assert_eq!(
        std::fs::read(f.root.join("current.next"))?,
        b"unresolved publication; do not remove"
    );
    std::fs::remove_file(f.root.join("current.next"))?;
    let mut corrupt: Value = serde_json::from_slice(&original)?;
    corrupt["signature"] = serde_json::json!(vec![0; 64]);
    f.write("current.json", &serde_json::to_vec(&corrupt)?)?;
    assert!(!f.invoke("--status")?.status.success());
    assert_eq!(
        serde_json::from_slice::<Value>(&std::fs::read(f.root.join("current.json"))?)?,
        corrupt
    );
    Ok(())
}

#[test]
fn dev_owner_cli_refuses_same_uid_public_key_file_and_linked_root() -> Result<()> {
    let mut f = Fixture::new()?;
    f.config["client_uid"] = f.config["owner_uid"].clone();
    f.write("owner.json", &serde_json::to_vec(&f.config)?)?;
    assert!(!f.invoke("--initialize")?.status.success());
    assert!(!f.root.join("owner.lock").exists());
    let f = Fixture::new()?;
    std::fs::set_permissions(
        f.root.join("signing.key"),
        std::fs::Permissions::from_mode(0o644),
    )?;
    assert!(!f.invoke("--initialize")?.status.success());
    assert!(!f.root.join("owner.lock").exists());
    std::fs::set_permissions(
        f.root.join("signing.key"),
        std::fs::Permissions::from_mode(0o600),
    )?;
    let alias = f.root.with_file_name("alias");
    std::os::unix::fs::symlink(&f.root, &alias)?;
    let output = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-dev-memory-owner")?)
        .arg("--initialize")
        .arg(alias)
        .output()?;
    assert!(!output.status.success());
    assert!(!f.root.join("owner.lock").exists());
    Ok(())
}
