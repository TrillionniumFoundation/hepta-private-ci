//! Real ordinary live CLI fixture. All independent setup precedes the fixed
//! twelve-second listener; no cold observer is used for live queries.

use super::*;
use std::io::Read;
use std::net::TcpListener;
use std::os::fd::AsFd;
use std::os::unix::process::CommandExt;
use std::process::Child;
use std::process::ChildStderr;
use std::process::ChildStdout;
use std::process::Command;
use std::process::Stdio;
use std::time::Instant;

use crate::automation_effect_pon_live::LiveNativeProfile;
use crate::automation_effect_pon_live::PonLiveHostFileV3;

pub(super) const PROFILE: &str = "public-protected-native-observation-development-v1";
// Exact resource ID observed with the fixed fcb CLI, bits=8 and TTL=2000.
// A changed native resource contract fails qualification; it is not learned
// silently from an unpinned listener.
pub(super) const RESOURCE_PIN: &str =
    "59ba6dd3b8e64cab0002441322b2d01df559b0aa21c243c121a304774902e5aa";

pub(super) struct LiveSetup {
    pub(super) host: Arc<AgentdAutomationEffectHost>,
    pub(super) host_file: PathBuf,
    pub(super) configuration: serde_json::Value,
    pub(super) signer: SigningKey,
    pub(super) executable: PathBuf,
    pub(super) namespace: PathBuf,
    pub(super) server_secret: PathBuf,
    pub(super) listener_reservation: Option<TcpListener>,
}

pub(super) fn configure_live(
    fixture: &Fixture,
    inputs: &qualification::Qualification,
) -> anyhow::Result<LiveSetup> {
    configure_live_with(fixture, inputs, |_| {})
}

pub(super) fn configure_live_with(
    fixture: &Fixture,
    inputs: &qualification::Qualification,
    select: impl FnOnce(&mut serde_json::Value),
) -> anyhow::Result<LiveSetup> {
    let root = fixture._temp.path().canonicalize()?;
    let executable = root.join("actual-native-live-qualified");
    private_write(
        &executable,
        &qualification::artifact(&inputs.executable, 512 * 1024 * 1024)?,
    )?;
    fs::set_permissions(&executable, fs::Permissions::from_mode(0o700))?;
    let server_secret = root.join("live-server.secret");
    let client_secret = root.join("live-client.secret");
    private_write(&server_secret, hex(&[121; 32]).as_bytes())?;
    private_write(&client_secret, hex(&[122; 32]).as_bytes())?;
    let server_key = SigningKey::from_bytes(&[121; 32]);
    let client_key = SigningKey::from_bytes(&[122; 32]);
    let signer = SigningKey::from_bytes(&[29; 32]);
    let listener_reservation = TcpListener::bind("127.0.0.1:0")?;
    let peer = listener_reservation.local_addr()?;
    let revocations = fixture
        .identity
        .layout
        .automation_root()
        .join("live-pon-revocations.json");
    private_write(
        &revocations,
        &serde_json::to_vec(&FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        })?,
    )?;
    let mut configuration = serde_json::json!({
        "schema_version":3, "provider_kind":"trillionnium-pon-native-live-v1",
        "final_use_scope_sha256":Sha256Digest::for_bytes(b"unbound-live-fixture"),
        "final_use_signer_id":"automation-security-owner",
        "final_use_verifying_key_hex":hex(&signer.verifying_key().to_bytes()),
        "final_use_revocations_file":revocations,
        "pon": {
            "profile":"native-live-owner", "executable":executable,
            "executable_sha256":inputs.executable.sha256, "peer":peer,
            "server_public":hex(&server_key.verifying_key().to_bytes()), "resource_profile_sha256":RESOURCE_PIN,
            "client_secret_file":client_secret, "client_public":hex(&client_key.verifying_key().to_bytes()),
            "network":DEVELOPMENT_NETWORK, "parameters":DEVELOPMENT_PARAMETERS, "genesis":DEVELOPMENT_GENESIS,
            "genesis_time_ms":1, "admission_bits":8, "admission_ttl_ms":2000,
            "packet_max_bytes":65536, "control_frame_max_bytes":180168, "timeout_ms":2000
        }
    });
    select(&mut configuration);
    let parsed: PonLiveHostFileV3 = serde_json::from_value(configuration.clone())?;
    let profile = LiveNativeProfile::open(parsed.pon)?;
    configuration["final_use_scope_sha256"] = serde_json::json!(profile.contract_digest);
    let host_file = fixture
        .identity
        .layout
        .automation_root()
        .join("pon-live-host.json");
    private_write(&host_file, &serde_json::to_vec(&configuration)?)?;
    let host = Arc::new(AgentdAutomationEffectHost::open(
        &fixture.identity,
        &host_file,
    )?);
    Ok(LiveSetup {
        host,
        host_file,
        configuration,
        signer,
        executable,
        namespace: root.join("actual-live-owner"),
        server_secret,
        listener_reservation: Some(listener_reservation),
    })
}

pub(super) fn initialize_namespace(
    setup: &LiveSetup,
    backend: &str,
) -> anyhow::Result<serde_json::Value> {
    let mut command = Command::new(&setup.executable);
    command
        .env_clear()
        .args([
            "status",
            "--development",
            "--genesis-time",
            "1",
            "--state-backend",
            backend,
        ])
        .arg("--store")
        .arg(&setup.namespace);
    let (success, output) = crate::automation_effect_pon::qualification_command(command, &[])?;
    anyhow::ensure!(success, "ordinary namespace initialization failed");
    let value: serde_json::Value = serde_json::from_slice(&output)?;
    assert_eq!(value["result"]["network"], DEVELOPMENT_NETWORK);
    assert_eq!(value["result"]["parameters"], DEVELOPMENT_PARAMETERS);
    assert_eq!(value["result"]["genesis"], DEVELOPMENT_GENESIS);
    Ok(value["result"].clone())
}

pub(super) fn live_command(setup: &LiveSetup, operation: &str) -> anyhow::Result<Command> {
    let config = &setup.configuration["pon"];
    let mut command = Command::new(&setup.executable);
    command.env_clear().args([
        operation,
        "--development",
        "--admission-profile",
        PROFILE,
        "--genesis-time",
        "1",
        "--peer",
        config["peer"].as_str().context("peer")?,
        "--server-public",
        config["server_public"].as_str().context("server pin")?,
        "--resource-profile-sha256",
        RESOURCE_PIN,
        "--admission-bits",
        "8",
        "--admission-ttl-ms",
        "2000",
        "--request-deadline-ms",
        "8000",
        "--packet-stdin",
        "--auth-secret",
        config["client_secret_file"]
            .as_str()
            .context("client key path")?,
    ]);
    Ok(command)
}

pub(super) fn push(setup: &LiveSetup, packet: &[u8]) -> anyhow::Result<()> {
    let (success, output) =
        crate::automation_effect_pon::qualification_command(live_command(setup, "push")?, packet)?;
    anyhow::ensure!(success, "real native live push failed");
    let value: serde_json::Value = serde_json::from_slice(&output)?;
    assert_eq!(value["schema"], "pon-native-live-client-result-v1");
    assert_eq!(value["operation"], "submit");
    assert_eq!(value["verified_signed_response"], true);
    assert_eq!(value["response"]["ok"], true);
    assert_eq!(value["response"]["value"]["physical_execution"], false);
    Ok(())
}

pub(super) struct LiveOwner {
    child: Child,
    stdout: ChildStdout,
    stderr: ChildStderr,
    started: Instant,
    reaped: bool,
}

fn nonblocking(fd: impl AsFd) -> anyhow::Result<()> {
    let flags = rustix::fs::fcntl_getfl(&fd)?;
    rustix::fs::fcntl_setfl(fd, flags | rustix::fs::OFlags::NONBLOCK)?;
    Ok(())
}

impl LiveOwner {
    pub(super) fn start(setup: &mut LiveSetup, backend: &str) -> anyhow::Result<Self> {
        let reservation = setup
            .listener_reservation
            .take()
            .context("native fixture already started")?;
        let address = reservation.local_addr()?;
        // Release only the selected port immediately before ordinary spawn.
        drop(reservation);
        let started = Instant::now();
        let mut child = Command::new(&setup.executable)
            .env_clear()
            .process_group(0)
            .args([
                "serve",
                "--development",
                "--public-development-network",
                "--state-backend",
                backend,
                "--admission-profile",
                PROFILE,
                "--genesis-time",
                "1",
                "--seconds",
                "12",
                "--listen",
                &address.to_string(),
                "--admission-bits",
                "8",
                "--admission-ttl-ms",
                "2000",
            ])
            .arg("--store")
            .arg(&setup.namespace)
            .arg("--auth-secret")
            .arg(&setup.server_secret)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        let stdout = child.stdout.take().context("native stdout")?;
        let stderr = child.stderr.take().context("native stderr")?;
        let mut owner = Self {
            child,
            stdout,
            stderr,
            started,
            reaped: false,
        };
        nonblocking(&owner.stdout)?;
        let mut bytes = Vec::new();
        let mut chunk = [0; 1024];
        let value = loop {
            anyhow::ensure!(
                started.elapsed() < Duration::from_secs(2),
                "ordinary live owner startup exceeded original 2 s budget"
            );
            owner.assert_running()?;
            match owner.stdout.read(&mut chunk) {
                Ok(0) => anyhow::bail!("ordinary live owner closed stdout before readiness"),
                Ok(count) => {
                    anyhow::ensure!(bytes.len() + count <= 65536, "native readiness frame bound");
                    bytes.extend_from_slice(&chunk[..count]);
                    if let Some(index) = bytes.iter().position(|byte| *byte == b'\n') {
                        break serde_json::from_slice::<serde_json::Value>(&bytes[..index])?;
                    }
                }
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(2))
                }
                Err(error) => return Err(error.into()),
            }
        };
        assert_eq!(value["event"], "listening");
        assert_eq!(value["address"], address.to_string());
        assert_eq!(value["admission_profile"], PROFILE);
        assert_eq!(value["admission_profile_digest"], RESOURCE_PIN);
        assert_eq!(
            value["server_public"],
            hex(&SigningKey::from_bytes(&[121; 32])
                .verifying_key()
                .to_bytes())
        );
        assert_eq!(value["state"]["genesis"], DEVELOPMENT_GENESIS);
        pon_qualification_phase!("qualification.live.owner.ready backend={backend}");
        Ok(owner)
    }

    pub(super) fn assert_running(&mut self) -> anyhow::Result<()> {
        if let Some(status) = self.child.try_wait()? {
            self.reaped = true;
            anyhow::bail!("ordinary live owner exited before the query: {status}");
        }
        Ok(())
    }

    pub(super) async fn finish_naturally(&mut self) -> anyhow::Result<()> {
        let mut captured_stdout = 0_usize;
        let mut chunk = [0; 4096];
        loop {
            match self.stdout.read(&mut chunk) {
                Ok(count) => {
                    captured_stdout += count;
                    anyhow::ensure!(captured_stdout <= 65_536, "native final stdout bound");
                }
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {}
                Err(error) => return Err(error.into()),
            }
            if let Some(status) = self.child.try_wait()? {
                self.reaped = true;
                let mut stderr = Vec::new();
                self.stderr.by_ref().take(65_537).read_to_end(&mut stderr)?;
                anyhow::ensure!(stderr.len() <= 65_536, "native stderr bound");
                anyhow::ensure!(
                    status.success(),
                    "ordinary live owner failed: {}",
                    String::from_utf8_lossy(&stderr)
                );
                return Ok(());
            }
            anyhow::ensure!(
                self.started.elapsed() < Duration::from_secs(16),
                "ordinary 12 s owner did not finish within bounded cleanup"
            );
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    }
}

impl Drop for LiveOwner {
    fn drop(&mut self) {
        if !self.reaped {
            if let Some(pid) = i32::try_from(self.child.id())
                .ok()
                .and_then(rustix::process::Pid::from_raw)
            {
                let _ = rustix::process::kill_process_group(pid, rustix::process::Signal::KILL);
            }
            let _ = self.child.kill();
            self.reaped = self.child.wait().is_ok();
        }
    }
}
