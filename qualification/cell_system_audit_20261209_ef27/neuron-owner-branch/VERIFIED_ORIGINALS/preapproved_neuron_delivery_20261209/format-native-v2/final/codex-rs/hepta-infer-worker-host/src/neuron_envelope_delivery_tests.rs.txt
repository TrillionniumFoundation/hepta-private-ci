//! A separate, small, unsigned test relay is the actual connected peer of
//! both sides. It does not sign or validate any proposals. The scoped exercise
//! verifies our two real endpoints and controlled worker; it is not deployment
//! of independent service identities or evidence about ultimate relay clients.

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use sha2::Digest;
use sha2::Sha256;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::net::UnixStream;
use tokio::process::Child;
use tokio::time::timeout;

use super::ControlledFixture;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchErrorV1;
use super::Observation;
use super::Q;
use super::verify_neuron_feature_receipt_v1;
use crate::final_use_authorizer::IssuerProcessIdentityConfig;
use crate::final_use_authorizer::neuron_envelope_delivery::*;

type Check<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const OP: &str = "neuron.microbatch.worker.v1";
fn digest(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}
fn proc_digest(path: &Path) -> Check<String> {
    let mut b = std::fs::read(path)?;
    while b.last().is_some_and(u8::is_ascii_whitespace) {
        b.pop();
    }
    Ok(format!("{:x}", Sha256::digest(&b)))
}

struct Peer {
    _root: tempfile::TempDir,
    frontend: PathBuf,
    backend: UnixListener,
    process: Child,
    pin: IssuerProcessIdentityConfig,
}

impl Peer {
    async fn start() -> Check<Self> {
        let root = tempfile::tempdir()?;
        std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))?;
        let frontend = root.path().join("front");
        let back = root.path().join("back");
        let backend = UnixListener::bind(&back)?;
        let binary = if codex_utils_cargo_bin::runfiles_available() {
            codex_utils_cargo_bin::find_resource!("test_final_use_issuer")?
        } else {
            codex_utils_cargo_bin::cargo_bin("test_final_use_issuer")?
        };
        let mut process = tokio::process::Command::new(&binary)
            .arg("--proxy")
            .arg(&frontend)
            .arg(&back)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .kill_on_drop(true)
            .spawn()?;
        let mut ready = [0u8; 6];
        timeout(
            Duration::from_secs(10),
            process
                .stdout
                .as_mut()
                .ok_or("missing stdout")?
                .read_exact(&mut ready),
        )
        .await??;
        assert_eq!(&ready, b"ready\n");
        let pid = process.id().ok_or("relay exited")?;
        let pin = IssuerProcessIdentityConfig {
            executable_sha256: format!("{:x}", Sha256::digest(std::fs::read(&binary)?)),
            cgroup_sha256: proc_digest(&PathBuf::from(format!("/proc/{pid}/cgroup")))?,
            boot_id_sha256: proc_digest(Path::new("/proc/sys/kernel/random/boot_id"))?,
        };
        Ok(Self {
            _root: root,
            frontend,
            backend,
            process,
            pin,
        })
    }

    async fn serve(&self, service: PreapprovedNeuronDeliveryV2) -> Check<()> {
        let (stream, _) = self.backend.accept().await?;
        service.serve_one(stream).await
    }

    fn client(&self, pin: [u8; 32]) -> Check<NeuronEnvelopeClientV2> {
        NeuronEnvelopeClientV2::from_config(NeuronEnvelopeClientConfigV2 {
            socket: self.frontend.clone(),
            peer_uid: rustix::process::geteuid().as_raw(),
            peer_identity: self.pin.clone(),
            timeout_ms: 10_000,
            publication_sha256: pin,
        })
    }

    async fn finish(mut self) -> Check<()> {
        drop(self.process.stdin.take());
        if !timeout(Duration::from_secs(10), self.process.wait())
            .await??
            .success()
        {
            return Err("relay failed".into());
        }
        Ok(())
    }
}

fn pub_bytes(f: &ControlledFixture) -> Check<Vec<u8>> {
    Ok(serde_json::to_vec(&PreapprovedNeuronPublicationV2 {
        schema_version: 2,
        operation: OP.into(),
        envelope: f.envelope(),
    })?)
}

fn install(
    bytes: &[u8],
    f: &ControlledFixture,
    identity: IssuerProcessIdentityConfig,
) -> Check<(tempfile::TempDir, NeuronEnvelopeDeliveryConfigV2)> {
    let root = tempfile::tempdir()?;
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))?;
    let path = root.path().join("publication");
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&path)?
        .write_all(bytes)?;
    let uid = rustix::process::geteuid().as_raw();
    Ok((
        root,
        NeuronEnvelopeDeliveryConfigV2 {
            publication_path: path,
            publication_owner_uid: uid,
            publication_sha256: digest(bytes),
            caller_uid: uid,
            caller_identity: identity,
            permitted_subject: f.base.plan.final_use_binding().subject_id,
            timeout_ms: 10_000,
        },
    ))
}

async fn frame(peer: &Peer, declared: u32, body: &[u8]) -> Check<Vec<u8>> {
    let mut c = UnixStream::connect(&peer.frontend).await?;
    let send = async {
        c.write_all(&declared.to_be_bytes()).await?;
        if !body.is_empty() {
            c.write_all(body).await?;
        }
        c.shutdown().await
    }
    .await;
    let closed = |e: &std::io::Error| {
        matches!(
            e.kind(),
            std::io::ErrorKind::ConnectionReset
                | std::io::ErrorKind::BrokenPipe
                | std::io::ErrorKind::NotConnected
        )
    };
    if let Err(e) = send
        && !closed(&e)
    {
        return Err(e.into());
    }
    let mut result = Vec::new();
    if let Err(e) = c.read_to_end(&mut result).await
        && !closed(&e)
    {
        return Err(e.into());
    }
    // Preserve bytes received even if a later read reset; an aborted stream
    // after a partial publication must not be reported as a zero-byte refusal.
    Ok(result)
}

fn potential_pin() -> IssuerProcessIdentityConfig {
    IssuerProcessIdentityConfig {
        executable_sha256: "1".repeat(64),
        cgroup_sha256: "2".repeat(64),
        boot_id_sha256: "3".repeat(64),
    }
}

#[tokio::test]
async fn delivery_of_pinned_bytes_precedes_one_original_numeric_effect() -> Check<()> {
    let f = ControlledFixture::new();
    let peer = Peer::start().await?;
    let bytes = pub_bytes(&f)?;
    let (_root, cfg) = install(&bytes, &f, peer.pin.clone())?;
    let server = PreapprovedNeuronDeliveryV2::open(cfg.clone())?;
    let client = peer.client(cfg.publication_sha256)?;
    // Updating the path after selection cannot change the server's exact snapshot.
    std::fs::write(cfg.publication_path, b"changed after snapshot")?;
    let t = Instant::now();
    let (served, delivered) = tokio::join!(peer.serve(server), client.request(&f.base.plan));
    served?;
    let envelope = delivered?;
    println!(
        "C5B_VALID_DELIVERY bytes={} wall_us={}",
        bytes.len(),
        t.elapsed().as_micros()
    );
    let mut worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    let out = model.execute_controlled(
        &mut worker,
        f.base.now,
        &f.base.plan,
        &envelope,
        NeuronHostResourceSampleV1::default(),
    )?;
    verify_neuron_feature_receipt_v1(&f.base.request(), &out.feature_receipt)?;
    assert_eq!(out.feature_receipt.drive_q24, vec![Q, -Q, Q / 2, 2 * Q, -Q]);
    assert_eq!(
        out.feature_receipt.prediction_q24,
        vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
    );
    assert_eq!(out.execution.metric_sequence, 2);
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(f.base.authority.capacity()?.used_nonces, 1);
    drop(worker);
    drop(model);
    let mut worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    assert_eq!(
        model.execute_controlled(
            &mut worker,
            f.base.now,
            &f.base.plan,
            &envelope,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    peer.finish().await
}

#[tokio::test]
async fn delivery_never_extends_the_controlled_owners_live_window() -> Check<()> {
    let f = ControlledFixture::new();
    let peer = Peer::start().await?;
    let bytes = pub_bytes(&f)?;
    let (_root, cfg) = install(&bytes, &f, peer.pin.clone())?;
    let client = peer.client(cfg.publication_sha256)?;
    let (s, e) = tokio::join!(
        peer.serve(PreapprovedNeuronDeliveryV2::open(cfg)?),
        client.request(&f.base.plan)
    );
    s?;
    let e = e?;
    f.clock.set(e.revocation_feed.update.expires_at_unix_ms);
    let mut worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    assert!(matches!(
        model.execute_controlled(
            &mut worker,
            f.base.now,
            &f.base.plan,
            &e,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::FinalUse(_))
    ));
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    peer.finish().await
}

#[test]
fn delivery_requires_private_regular_source_and_exact_publication() -> Check<()> {
    let f = ControlledFixture::new();
    let bytes = pub_bytes(&f)?;
    let (root, cfg) = install(&bytes, &f, potential_pin())?;
    let test = |c: NeuronEnvelopeDeliveryConfigV2| PreapprovedNeuronDeliveryV2::open(c).is_err();
    assert!(PreapprovedNeuronDeliveryV2::open(cfg.clone()).is_ok());
    let mut c = cfg.clone();
    c.publication_sha256[0] ^= 1;
    assert!(test(c));
    let mut c = cfg.clone();
    c.permitted_subject.push('x');
    assert!(test(c));
    let mut c = cfg.clone();
    c.publication_owner_uid ^= 1;
    assert!(test(c));
    let mut c = cfg.clone();
    c.publication_path = root.path().join("alias");
    std::os::unix::fs::symlink(&cfg.publication_path, &c.publication_path)?;
    assert!(test(c));
    let link = root.path().join("linked");
    std::fs::hard_link(&cfg.publication_path, &link)?;
    assert!(test(cfg.clone()));
    std::fs::remove_file(link)?;
    std::fs::set_permissions(
        &cfg.publication_path,
        std::fs::Permissions::from_mode(0o644),
    )?;
    assert!(test(cfg.clone()));
    std::fs::set_permissions(
        &cfg.publication_path,
        std::fs::Permissions::from_mode(0o600),
    )?;
    File::options()
        .write(true)
        .truncate(true)
        .open(&cfg.publication_path)?
        .set_len(65_537)?;
    assert!(test(cfg.clone()));
    std::fs::write(&cfg.publication_path, b"")?;
    assert!(test(cfg));
    Ok(())
}

#[tokio::test]
async fn delivery_requires_each_binding_field_and_version_before_releasing_bytes() -> Check<()> {
    let f = ControlledFixture::new();
    let peer = Peer::start().await?;
    let bytes = pub_bytes(&f)?;
    let (_root, cfg) = install(&bytes, &f, peer.pin.clone())?;
    for case in 0..8 {
        let mut binding = f.base.plan.final_use_binding();
        match case {
            0 => binding.subject_id.push('x'),
            1 => binding.destination_id.push('x'),
            2 => binding.request_sha256[0] ^= 1,
            3 => binding.scope_sha256[0] ^= 1,
            4 => binding.payload_sha256[0] ^= 1,
            _ => {}
        }
        let mut req = serde_json::json!({"schema_version":if case==5 {1}else{2},"operation":if case==6 {"different"}else{OP},"binding":binding});
        if case == 7 {
            req["source"] = serde_json::json!("client option disallowed");
        }
        let payload = serde_json::to_vec(&req)?;
        let (s, reply) = tokio::join!(
            peer.serve(PreapprovedNeuronDeliveryV2::open(cfg.clone())?),
            frame(&peer, u32::try_from(payload.len())?, &payload)
        );
        assert!(s.is_err(), "case {case}");
        assert!(reply?.is_empty(), "case {case} released bytes");
    }
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    peer.finish().await
}

#[tokio::test]
async fn delivery_enforces_connected_peer_and_bounded_frame() -> Check<()> {
    let f = ControlledFixture::new();
    let peer = Peer::start().await?;
    let bytes = pub_bytes(&f)?;
    let (_root, cfg) = install(&bytes, &f, peer.pin.clone())?;
    for i in 0..4 {
        let mut c = cfg.clone();
        if i == 0 {
            c.caller_uid ^= 1;
        } else if i == 1 {
            c.caller_identity.executable_sha256 = "1".repeat(64);
        }
        let length = if i == 3 { 16_385 } else { 0 };
        let (s, reply) = tokio::join!(
            peer.serve(PreapprovedNeuronDeliveryV2::open(c)?),
            frame(&peer, length, b"")
        );
        let message = s.expect_err("refused").to_string();
        if i == 0 {
            assert!(message.contains("caller UID mismatch"));
        } else if i == 1 {
            assert!(message.contains("process identity mismatch"));
        } else {
            assert!(message.contains("request length"));
        }
        // A close before reading may reset the relay. In neither outcome can
        // any positive-length publication be returned to the consumer.
        assert!(reply?.is_empty());
    }
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    // A deliberately invalid client stream can reset this test-only relay at
    // thread join; no shutdown status here is used as authorization evidence.
    drop(peer);
    Ok(())
}

#[tokio::test]
async fn delivery_client_pin_and_server_timeout_never_claim() -> Check<()> {
    let f = ControlledFixture::new();
    let peer = Peer::start().await?;
    let bytes = pub_bytes(&f)?;
    let (_root, cfg) = install(&bytes, &f, peer.pin.clone())?;
    let mut other = cfg.publication_sha256;
    other[0] ^= 1;
    let client = peer.client(other)?;
    let (s, e) = tokio::join!(
        peer.serve(PreapprovedNeuronDeliveryV2::open(cfg.clone())?),
        client.request(&f.base.plan)
    );
    s?;
    assert!(
        e.expect_err("different source")
            .to_string()
            .contains("digest mismatch")
    );
    let mut limited = cfg;
    limited.timeout_ms = 200;
    let service = PreapprovedNeuronDeliveryV2::open(limited)?;
    let wire = UnixStream::connect(&peer.frontend).await?;
    let got = timeout(Duration::from_secs(3), peer.serve(service)).await?;
    assert!(
        got.expect_err("idle caller")
            .to_string()
            .contains("timed out")
    );
    drop(wire);
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    peer.finish().await
}
