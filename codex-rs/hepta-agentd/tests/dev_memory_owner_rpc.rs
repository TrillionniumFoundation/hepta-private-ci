#![cfg(any(target_os = "linux", target_os = "macos"))]

// These fixtures launch the real owner CLI. The two privileged test identities
// remain ignored by normal package runs and are explicitly qualified separately.
#[path = "../src/dev_memory_owner_protocol.rs"]
mod protocol;
use protocol as dev_memory_owner_protocol;
#[path = "../src/dev_memory_owner_state.rs"]
mod owner_state;
use owner_state::State;

use pretty_assertions::assert_eq;
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use anyhow::Context;
use codex_hepta_contracts::Sha256Digest;
use ed25519_dalek::Signature;
use ed25519_dalek::SigningKey;
use ed25519_dalek::VerifyingKey;
use protocol::*;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixStream;

type Result<T> = anyhow::Result<T>;

struct Fixture {
    _directory: tempfile::TempDir,
    root: PathBuf,
    raw_config: Vec<u8>,
    config: Config,
    child: Option<Child>,
}

impl Fixture {
    fn start() -> Result<Self> {
        // A separate owned fixture below canonical /tmp allows an actual other
        // UID to traverse only this 0711 parent, never the owner's 0700 key root.
        #[cfg(target_os = "linux")]
        let parent = std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR")
            .map_or_else(|| Path::new("/tmp").to_path_buf(), PathBuf::from)
            .canonicalize()?;
        #[cfg(not(target_os = "linux"))]
        let parent = Path::new("/tmp").canonicalize()?;
        let directory = tempfile::Builder::new().prefix("hco-").tempdir_in(parent)?;
        std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o711))?;
        let root = directory.path().join("owner");
        let endpoint = directory.path().join("port");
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
        let owner = std::fs::metadata(&root)?;
        anyhow::ensure!(
            owner.uid() != 65534 && owner.uid() != 65533,
            "fixture runner UID collides with its explicit client identities"
        );
        let agent = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14";
        let config = serde_json::json!({
            "domain": DOMAIN, "owner_uid": owner.uid(), "client_uid": 65534,
            "socket_gid": endpoint_metadata.gid(), "socket": endpoint.join("owner.sock"),
            "verifying_key": SigningKey::from_bytes(&[91; 32]).verifying_key().to_bytes(),
            "lease": {"agent_id": agent, "authority_epoch": 1, "owner_epoch": 1,
                "lease_id": "real-peer-fixture", "generation": 1,
                "expires_at_unix_seconds": std::time::SystemTime::now().duration_since(
                    std::time::UNIX_EPOCH)?.as_secs() + 3600},
            "initial_cut": {"profile": "hepta:cognitive:exact-current-cut:v1",
                "owner_agent_id": agent, "schema_digest": "11".repeat(32), "state_digest": "22".repeat(32)}
        });
        let raw_config = serde_json::to_vec(&config)?;
        for (name, bytes) in [
            ("owner.json", raw_config.clone()),
            ("signing.key", vec![91; 32]),
        ] {
            let path = root.join(name);
            std::fs::write(&path, bytes)?;
            std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
        }
        let binary = codex_utils_cargo_bin::cargo_bin("hepta-dev-memory-owner")?;
        let initialized = Command::new(&binary)
            .arg("--initialize")
            .arg(&root)
            .output()?;
        anyhow::ensure!(
            initialized.status.success(),
            "initialize: {}",
            String::from_utf8_lossy(&initialized.stderr)
        );
        let parsed_config: Config = serde_json::from_slice(&raw_config)?;
        let initialized_status: serde_json::Value = serde_json::from_slice(&initialized.stdout)?;
        anyhow::ensure!(
            initialized_status["domain"] == parsed_config.domain
                && initialized_status["client_uid"] == parsed_config.client_uid
                && initialized_status["head"]["cut"]
                    == serde_json::to_value(&parsed_config.initial_cut)?,
            "actual initialized owner binding differs from the supplied fixture config"
        );
        let stdout = File::create(directory.path().join("owner.stdout"))?;
        let stderr = File::create(directory.path().join("owner.stderr"))?;
        let child = Command::new(binary)
            .arg("--serve")
            .arg(&root)
            .stdout(stdout)
            .stderr(stderr)
            .spawn()?;
        let mut fixture = Self {
            _directory: directory,
            root,
            config: parsed_config,
            raw_config,
            child: Some(child),
        };
        let deadline = Instant::now() + Duration::from_secs(5);
        while !fixture.config.socket.exists() {
            anyhow::ensure!(Instant::now() < deadline, "owner endpoint not ready");
            anyhow::ensure!(
                fixture
                    .child
                    .as_mut()
                    .context("owner child missing")?
                    .try_wait()?
                    .is_none(),
                "owner exited before endpoint"
            );
            std::thread::sleep(Duration::from_millis(10));
        }
        Ok(fixture)
    }

    fn request(&self, expected: Option<Head>, action: Action) -> Result<Request> {
        Ok(Request {
            domain: DOMAIN.to_string(),
            config_sha256: Sha256Digest::for_bytes(&self.raw_config),
            lease: self.config.lease.clone(),
            nonce: nonce()?,
            expected,
            action,
        })
    }

    async fn current(&self) -> Result<Head> {
        let request = self.request(/*expected*/ None, Action::Current)?;
        let reply = checked(&self.config, self.config.owner_uid, &request).await?;
        anyhow::ensure!(
            reply.grant.is_none(),
            "Current must not return a private grant"
        );
        Ok(reply.head)
    }

    fn stop(&mut self) -> Result<()> {
        let child = self.child.as_mut().context("owner child missing")?;
        let pid = rustix::process::Pid::from_raw(i32::try_from(child.id())?)
            .context("invalid owned child PID")?;
        rustix::process::kill_process(pid, rustix::process::Signal::TERM)?;
        let deadline = Instant::now() + Duration::from_secs(5);
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            anyhow::ensure!(Instant::now() < deadline, "owner shutdown did not finish");
            std::thread::sleep(Duration::from_millis(10));
        };
        anyhow::ensure!(status.success(), "owner shutdown failed");
        self.child = None;
        anyhow::ensure!(
            !self.config.socket.exists(),
            "owned endpoint was not removed"
        );
        let signed: Signed<State> =
            serde_json::from_slice(&std::fs::read(self.root.join("current.json"))?)?;
        for name in ["owner.stdout", "owner.stderr"] {
            let log = std::fs::read(self._directory.path().join(name))?;
            anyhow::ensure!(
                !String::from_utf8_lossy(&log).contains(&signed.body.token),
                "private grant token appeared in owner logs"
            );
        }
        anyhow::ensure!(
            std::fs::metadata(self.root.join("current.json"))?.mode() & 0o7777 == 0o600,
            "owner state lost private permissions"
        );
        Ok(())
    }

    fn client(&self, uid: u32, mode: &str) -> Result<()> {
        // Explicit privileged fixture only: never modify accounts or owner files.
        // Drop all other groups and both IDs before executing the same frozen test executable.
        let launcher = "import os,sys\n\
            u,g=int(sys.argv[1]),int(sys.argv[2])\n\
            os.setgroups([g]); os.setgid(g); os.setuid(u)\n\
            if os.getuid()!=u or os.geteuid()!=u or os.getgid()!=g: raise RuntimeError('fixture IDs differ')\n\
            os.execv(sys.argv[3],[sys.argv[3],'--exact','dev_owner_rpc_client_fixture','--ignored','--nocapture'])";
        let mut child = Command::new("sudo")
            .args(["-n", "/usr/bin/python3", "-c", launcher])
            .arg(uid.to_string())
            .arg(self.config.socket_gid.to_string())
            .arg(std::env::current_exe()?.canonicalize()?)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        let input = serde_json::to_vec(&serde_json::json!({
            "config": serde_json::from_slice::<serde_json::Value>(&self.raw_config)?,
            "config_sha256": Sha256Digest::for_bytes(&self.raw_config),
            "uid": uid, "root": self.root, "mode": mode,
        }))?;
        child
            .stdin
            .take()
            .context("client stdin missing")?
            .write_all(&input)?;
        let output = child.wait_with_output()?;
        anyhow::ensure!(
            output.status.success()
                && String::from_utf8_lossy(&output.stdout).contains("1 passed; 0 failed"),
            "real cross-UID client failed: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        Ok(())
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        if let Some(child) = &mut self.child {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

fn nonce() -> Result<[u8; 32]> {
    let mut bytes = [0; 32];
    File::open("/dev/urandom")?.read_exact(&mut bytes)?;
    anyhow::ensure!(bytes != [0; 32], "fixture random nonce unavailable");
    Ok(bytes)
}

async fn exchange(config: &Config, bytes: &[u8]) -> Result<Vec<u8>> {
    let mut stream = UnixStream::connect(&config.socket).await?;
    anyhow::ensure!(
        stream.peer_cred()?.uid() == config.owner_uid,
        "actual server UID differs"
    );
    stream.write_u32(u32::try_from(bytes.len())?).await?;
    stream.write_all(bytes).await?;
    let size = usize::try_from(stream.read_u32().await?)?;
    anyhow::ensure!(size > 0 && size <= MAX_FRAME, "owner reply size differs");
    let mut raw = vec![0; size];
    stream.read_exact(&mut raw).await?;
    Ok(raw)
}

async fn checked(config: &Config, uid: u32, request: &Request) -> Result<Reply> {
    let raw = tokio::time::timeout(
        Duration::from_secs(5),
        exchange(config, &serde_json::to_vec(request)?),
    )
    .await??;
    let signed: Signed<Reply> = serde_json::from_slice(&raw)?;
    VerifyingKey::from_bytes(&config.verifying_key)?.verify_strict(
        &signing_bytes("reply", &signed.body)?,
        &Signature::from_slice(&signed.signature)?,
    )?;
    anyhow::ensure!(
        signed.body.peer_uid == uid
            && signed.body.server_nonce != [0; 32]
            && serde_json::to_vec(&signed.body.request)? == serde_json::to_vec(request)?
            && signed.body.request_digest
                == Sha256Digest::for_bytes(&signing_bytes("request", request)?),
        "signed request, nonce, or actual peer binding differs"
    );
    Ok(signed.body)
}

async fn rejected(config: &Config, bytes: &[u8]) -> Result<()> {
    let result = tokio::time::timeout(Duration::from_secs(5), exchange(config, bytes)).await?;
    let error = result.err().context("unexpected authorized reply")?;
    let io = error
        .downcast_ref::<std::io::Error>()
        .context("expected transport close")?;
    anyhow::ensure!(
        matches!(
            io.kind(),
            std::io::ErrorKind::UnexpectedEof
                | std::io::ErrorKind::ConnectionReset
                | std::io::ErrorKind::BrokenPipe
        ),
        "rejection was not an explicit closed connection"
    );
    Ok(())
}

#[tokio::test]
async fn dev_owner_rpc_operator_has_no_client_grant_and_cleans_endpoint() -> Result<()> {
    let mut fixture = Fixture::start()?;
    let head = fixture.current().await?;
    assert_eq!(head.phase, Phase::Ready);
    let begin = fixture.request(
        Some(head.clone()),
        Action::Begin {
            kind: Mutation::Bootstrap,
            operation_digest: Sha256Digest::for_bytes(b"operator cannot write"),
        },
    )?;
    rejected(&fixture.config, &serde_json::to_vec(&begin)?).await?;
    rejected(&fixture.config, b"{invalid request").await?;
    rejected(&fixture.config, &vec![b'x'; MAX_FRAME + 1]).await?;
    assert_eq!(fixture.current().await?, head);
    let revoke = fixture.request(Some(head), Action::Revoke)?;
    let reply = checked(&fixture.config, fixture.config.owner_uid, &revoke).await?;
    assert_eq!(reply.head.phase, Phase::Revoked { interrupted: None });
    assert!(reply.grant.is_none());
    fixture.stop()?;
    Ok(())
}

#[tokio::test]
#[ignore = "requires an explicit hosted sudo fixture; run once from the frozen test executable"]
async fn dev_owner_rpc_cross_uid_state_and_revocation() -> Result<()> {
    let mut fixture = Fixture::start()?;
    let initial = fixture.current().await?;
    fixture.client(/*uid*/ 65533, "unauthorized")?;
    assert_eq!(fixture.current().await?, initial);
    fixture.client(/*uid*/ 65534, "bootstrap")?;
    let acknowledged = fixture.current().await?;
    assert_eq!(acknowledged.phase, Phase::Ready);
    assert_eq!(acknowledged.revision, initial.revision + 2);
    assert_eq!(
        acknowledged
            .last_ack
            .as_ref()
            .context("actual Ack missing")?
            .pending
            .kind,
        Mutation::Bootstrap
    );
    fixture.client(/*uid*/ 65534, "pending")?;
    let current = fixture.current().await?;
    let pending = match &current.phase {
        Phase::Pending(pending) => pending.clone(),
        _ => anyhow::bail!("actual client did not persist Pending"),
    };
    let revoke = fixture.request(Some(current), Action::Revoke)?;
    let revoked = checked(&fixture.config, fixture.config.owner_uid, &revoke).await?;
    assert_eq!(
        revoked.head.phase,
        Phase::Revoked {
            interrupted: Some(pending)
        }
    );
    fixture.client(/*uid*/ 65534, "revoked")?;
    assert_eq!(fixture.current().await?, revoked.head);
    fixture.stop()?;
    Ok(())
}

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct ClientInput {
    config: Config,
    config_sha256: Sha256Digest,
    uid: u32,
    root: PathBuf,
    mode: String,
}

#[tokio::test]
#[ignore = "private cross-UID fixture child; input arrives only on its dedicated stdin"]
async fn dev_owner_rpc_client_fixture() -> Result<()> {
    let mut bytes = Vec::new();
    std::io::stdin()
        .take(u64::try_from(MAX_FRAME)? + 1)
        .read_to_end(&mut bytes)?;
    anyhow::ensure!(bytes.len() <= MAX_FRAME, "client fixture input bound");
    let input: ClientInput = serde_json::from_slice(&bytes)?;
    anyhow::ensure!(
        rustix::process::geteuid().as_raw() == input.uid
            && rustix::process::getuid().as_raw() == input.uid
            && input.uid != 0
            && input.uid != input.config.owner_uid,
        "client did not change UID"
    );
    for name in ["signing.key", "owner.json", "current.json"] {
        let error = std::fs::read(input.root.join(name))
            .err()
            .context("private owner file was readable")?;
        anyhow::ensure!(
            error.kind() == std::io::ErrorKind::PermissionDenied,
            "private file rejection had another cause"
        );
    }
    let request = |expected: Option<Head>, action| -> Result<Request> {
        Ok(Request {
            domain: DOMAIN.to_string(),
            config_sha256: input.config_sha256.clone(),
            lease: input.config.lease.clone(),
            nonce: nonce()?,
            expected,
            action,
        })
    };
    let current_request = request(/*expected*/ None, Action::Current)?;
    if input.mode == "unauthorized" {
        rejected(&input.config, &serde_json::to_vec(&current_request)?).await?;
        return Ok(());
    }
    let current = checked(&input.config, input.uid, &current_request).await?;
    anyhow::ensure!(current.grant.is_none(), "Current exposed a private grant");
    if input.mode == "revoked" {
        let pending = match &current.head.phase {
            Phase::Revoked {
                interrupted: Some(pending),
            } => pending.clone(),
            _ => anyhow::bail!("actual revocation not observed"),
        };
        let check = request(Some(current.head.clone()), Action::Check { pending })?;
        rejected(&input.config, &serde_json::to_vec(&check)?).await?;
        let begin = request(
            Some(current.head),
            Action::Begin {
                kind: Mutation::Bootstrap,
                operation_digest: Sha256Digest::for_bytes(b"rejected after revoke"),
            },
        )?;
        rejected(&input.config, &serde_json::to_vec(&begin)?).await?;
        return Ok(());
    }
    anyhow::ensure!(
        input.mode == "bootstrap" || input.mode == "pending",
        "unknown fixture mode"
    );
    let kind = if input.mode == "bootstrap" {
        Mutation::Bootstrap
    } else {
        Mutation::RememberNativeRecord
    };
    let operation_digest = Sha256Digest::for_bytes(b"explicit fixture intent, no Memory mutation");
    let begin = request(
        Some(current.head),
        Action::Begin {
            kind,
            operation_digest: operation_digest.clone(),
        },
    )?;
    let reply = checked(&input.config, input.uid, &begin).await?;
    let grant = reply
        .grant
        .context("authorized actual client did not receive grant")?;
    VerifyingKey::from_bytes(&input.config.verifying_key)?.verify_strict(
        &signing_bytes("grant", &grant.statement.body)?,
        &Signature::from_slice(&grant.statement.signature)?,
    )?;
    anyhow::ensure!(
        grant.statement.body.config_sha256 == input.config_sha256
            && grant.statement.body.owner_uid == input.config.owner_uid
            && grant.statement.body.client_uid == input.uid
            && grant.statement.body.lease == input.config.lease
            && grant.statement.body.token_sha256 == Sha256Digest::for_bytes(grant.token.as_bytes()),
        "private grant statement binding differs"
    );
    let pending = match &reply.head.phase {
        Phase::Pending(pending) => pending.clone(),
        _ => anyhow::bail!("authorized actual client did not observe Pending"),
    };
    anyhow::ensure!(
        pending.kind == kind
            && pending.operation_digest == operation_digest
            && pending.begin_nonce != [0; 32],
        "actual Pending differs from the requested operation"
    );
    let check = request(
        Some(reply.head.clone()),
        Action::Check {
            pending: pending.clone(),
        },
    )?;
    anyhow::ensure!(
        checked(&input.config, input.uid, &check).await?.head == reply.head,
        "live pending check changed state"
    );
    if input.mode == "pending" {
        return Ok(());
    }
    let ack = request(
        Some(reply.head.clone()),
        Action::Ack {
            pending: pending.clone(),
            cut: reply.head.cut.clone(),
            mutation_receipt_digest: None,
        },
    )?;
    let expected_ack = AckReceipt {
        pending,
        request_nonce: ack.nonce,
        request_digest: Sha256Digest::for_bytes(&signing_bytes("request", &ack)?),
        cut: reply.head.cut,
        mutation_receipt_digest: None,
    };
    let done = checked(&input.config, input.uid, &ack).await?;
    anyhow::ensure!(
        done.head.phase == Phase::Ready
            && done.head.last_ack == Some(expected_ack)
            && done.grant.is_none(),
        "actual Ack identity differs"
    );
    Ok(())
}
