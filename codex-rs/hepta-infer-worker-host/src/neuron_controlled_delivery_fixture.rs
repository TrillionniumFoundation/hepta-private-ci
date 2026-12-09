//! Two real product executables on an owner-private Unix socket. The test
//! prepares local synthetic controls. Neither executable receives signing keys.

use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::FileTypeExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use serde_json::Value;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;
use tokio::process::Child;
use tokio::process::Command;
use tokio::time::sleep;
use tokio::time::timeout;

use super::NeuronMicrobatchPlanV1;
use crate::final_use_authorizer::IssuerProcessIdentityConfig;
use crate::final_use_authorizer::neuron_envelope_delivery::PreapprovedNeuronPublicationV2;
use codex_hepta_contracts::FinalUseControlEnvelopeV1;

pub(super) type Check<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
pub(super) const PROFILE: &str = "hepta.neuron.local-preapproved-research.v1";

pub(super) fn private_file(path: &Path, contents: &[u8]) -> Check<()> {
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(contents)?;
    file.sync_all()?;
    Ok(())
}

fn proc_hash(path: &str) -> Check<String> {
    let mut value = fs::read(path)?;
    while value.last().is_some_and(u8::is_ascii_whitespace) {
        value.pop();
    }
    Ok(format!("{:x}", Sha256::digest(value)))
}

fn executable_pin(exe: &Path) -> Check<IssuerProcessIdentityConfig> {
    let mut hash = Sha256::new();
    std::io::copy(&mut fs::File::open(exe)?, &mut hash)?;
    Ok(IssuerProcessIdentityConfig {
        executable_sha256: format!("{:x}", hash.finalize()),
        cgroup_sha256: proc_hash("/proc/self/cgroup")?,
        boot_id_sha256: proc_hash("/proc/sys/kernel/random/boot_id")?,
    })
}

/// The expected deployment bindings contain no request, grant, live peer,
/// receipt or permission. Both executables still verify their connected peer.
#[derive(Clone)]
pub(crate) struct DirectPeerConfiguration {
    worker: PathBuf,
    service: PathBuf,
    worker_pin: IssuerProcessIdentityConfig,
    service_pin: IssuerProcessIdentityConfig,
}

impl DirectPeerConfiguration {
    pub(crate) fn load() -> Check<Self> {
        let start = Instant::now();
        let (worker, service) = if codex_utils_cargo_bin::runfiles_available() {
            (
                codex_utils_cargo_bin::find_resource!("hepta-infer-worker")?,
                codex_utils_cargo_bin::find_resource!("hepta-neuron-envelope-service")?,
            )
        } else {
            (
                codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?,
                codex_utils_cargo_bin::cargo_bin("hepta-neuron-envelope-service")?,
            )
        };
        let worker_pin = executable_pin(&worker)?;
        let service_pin = executable_pin(&service)?;
        assert_ne!(worker_pin.executable_sha256, service_pin.executable_sha256);
        println!(
            "REGISTERED_NEURON_DEPLOYMENT_PINS {}",
            json!({
                "worker_sha256":&worker_pin.executable_sha256,"service_sha256":&service_pin.executable_sha256,
                "hashed_elf_bytes":fs::metadata(&worker)?.len()+fs::metadata(&service)?.len(),
                "preparation_us":start.elapsed().as_micros(),
            })
        );
        Ok(Self {
            worker,
            service,
            worker_pin,
            service_pin,
        })
    }
}

pub(super) struct DirectProcesses {
    root: tempfile::TempDir,
    pub(super) worker: PathBuf,
    pub(super) service: PathBuf,
    pub(super) worker_pin: IssuerProcessIdentityConfig,
    pub(super) service_pin: IssuerProcessIdentityConfig,
    pub(super) bytes: Vec<u8>,
}

impl DirectProcesses {
    pub(super) fn prepare(
        parent: Option<&Path>,
        plan: &NeuronMicrobatchPlanV1,
        envelope: &FinalUseControlEnvelopeV1,
        mismatch: bool,
        accept_ms: u64,
    ) -> Check<Self> {
        Self::prepare_with_peers(parent, plan, envelope, mismatch, accept_ms, None)
    }

    fn prepare_with_peers(
        parent: Option<&Path>,
        plan: &NeuronMicrobatchPlanV1,
        envelope: &FinalUseControlEnvelopeV1,
        mismatch: bool,
        accept_ms: u64,
        peers: Option<&DirectPeerConfiguration>,
    ) -> Check<Self> {
        let root = match parent {
            Some(path) => tempfile::Builder::new().prefix("cd").tempdir_in(path)?,
            None => tempfile::tempdir()?,
        };
        fs::set_permissions(root.path(), fs::Permissions::from_mode(0o700))?;
        // When deployed peer pins were supplied before the task, the live
        // kernel peer checks still verify the original immutable digests.
        let DirectPeerConfiguration {
            worker,
            service,
            worker_pin,
            service_pin,
        } = match peers {
            Some(expected) => expected.clone(),
            None => DirectPeerConfiguration::load()?,
        };
        let bytes = serde_json::to_vec_pretty(&PreapprovedNeuronPublicationV2 {
            schema_version: 2,
            operation: "neuron.microbatch.worker.v1".into(),
            envelope: envelope.clone(),
        })?;
        let digest: [u8; 32] = Sha256::digest(&bytes).into();
        let uid = rustix::process::geteuid().as_raw();
        let path = |n: &str| root.path().join(n);
        let identity = plan.snapshot.identity();
        let [head] = plan.heads.as_slice() else {
            return Err("the reconstruction fixture requires exactly one approved head".into());
        };
        let socket = path("s");
        let pub_path = path("source.json");
        private_file(&pub_path, &bytes)?;
        let service_config = json!({"profile":PROFILE,"socket":socket,"accept_timeout_ms":accept_ms,"close_timeout_ms":30000,
            "delivery":{"publication_path":pub_path,"publication_owner_uid":uid,"publication_sha256":digest,
            "caller_uid":uid,"caller_identity":worker_pin,"permitted_subject":identity.subject_id.as_str(),"timeout_ms":30000}});
        let task = json!({"profile":PROFILE,"output":path("received.json"),
          "client":{"socket":socket,"peer_uid":uid,"peer_identity":service_pin,"timeout_ms":30000,"publication_sha256":digest},
          "plan":{"subject_id":identity.subject_id.as_str(),"scope_digest":identity.scope_digest.as_array(),
            "ndu_snapshot_digest":identity.ndu_snapshot_digest.as_array(),"generation":identity.generation.get(),
            "authority_epoch":identity.authority_epoch,"encoder_digest":identity.encoder_digest.as_array(),
            "tokenizer_digest":identity.tokenizer_digest.as_array(),"normalizer_digest":identity.normalizer_digest.as_array(),
            "source_digest":identity.source_digest.as_array(),"features_q24":plan.snapshot.features_q24(),
            "worker_id":plan.worker_id.as_str(),"deadline_unix_ms":plan.deadline_unix_ms+u64::from(mismatch),
            "request_id":head.request_id.as_str(),"reservation_id":head.reservation_id.as_str(),
            "head_digest":head.head_digest.as_array(),"expected_width":head.expected_width}});
        private_file(&path("service.json"), &serde_json::to_vec(&service_config)?)?;
        private_file(&path("task.json"), &serde_json::to_vec(&task)?)?;
        Ok(Self {
            root,
            worker,
            service,
            worker_pin,
            service_pin,
            bytes,
        })
    }

    pub(super) fn path(&self, name: &str) -> PathBuf {
        self.root.path().join(name)
    }

    pub(super) fn start(&self, service: bool) -> Check<Child> {
        let mut c = Command::new(if service { &self.service } else { &self.worker });
        if service {
            c.arg("--research-config").arg(self.path("service.json"));
        } else {
            c.args(["--profile", "local-research-neuron", "--task-config"])
                .arg(self.path("task.json"));
        }
        Ok(c.stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true)
            .spawn()?)
    }

    async fn wait_listener(&self, service: &mut Child) -> Check<()> {
        timeout(Duration::from_secs(20), async {
            loop {
                if let Some(status) = service.try_wait()? {
                    return Err(format!("service exited before bind: {status}").into());
                }
                if let Ok(m) = fs::symlink_metadata(self.path("s"))
                    && m.file_type().is_socket()
                    && m.mode() & 0o7777 == 0o600
                {
                    assert_eq!(m.uid(), rustix::process::geteuid().as_raw());
                    return Ok::<_, Box<dyn std::error::Error + Send + Sync>>(());
                }
                sleep(Duration::from_millis(5)).await;
            }
        })
        .await?
    }

    pub(super) async fn exchange(&self, replace_source: bool) -> Check<(u32, u32, Output, Output)> {
        let mut service = self.start(true)?;
        let service_pid = service.id().ok_or("missing service PID")?;
        self.wait_listener(&mut service).await?;
        if replace_source {
            fs::remove_file(self.path("source.json"))?;
            private_file(
                &self.path("source.json"),
                b"source pathname replaced after listener readiness",
            )?;
        }
        let worker = self.start(false)?;
        let worker_pid = worker.id().ok_or("missing worker PID")?;
        let (service, worker) = timeout(Duration::from_secs(75), async {
            tokio::try_join!(service.wait_with_output(), worker.wait_with_output())
        })
        .await??;
        assert!(!self.path("s").exists());
        Ok((service_pid, worker_pid, service, worker))
    }
}

pub(super) fn report(output: &Output) -> Check<Value> {
    assert!(
        output.status.success(),
        "process failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    Ok(serde_json::from_slice(&output.stdout)?)
}

/// Transfers an already prepared research control through two distinct product
/// processes. Only the caller's original controlled worker may claim it.
pub(crate) async fn deliver_for_test(
    temp: &Path,
    peers: &DirectPeerConfiguration,
    plan: &NeuronMicrobatchPlanV1,
    approved: &FinalUseControlEnvelopeV1,
) -> Check<FinalUseControlEnvelopeV1> {
    let binding = plan.final_use_binding();
    if approved.grant.grant.binding != binding {
        return Err("preapproved research control does not bind this frozen plan".into());
    }
    let start = Instant::now();
    let proc = DirectProcesses::prepare_with_peers(
        Some(temp),
        plan,
        approved,
        /*mismatch*/ false,
        /*accept_ms*/ 30000,
        Some(peers),
    )?;
    let setup = start.elapsed();
    let transfer = Instant::now();
    let (service_pid, worker_pid, service, worker) = proc.exchange(true).await?;
    let exchange = transfer.elapsed();
    let srv = report(&service)?;
    let cli = report(&worker)?;
    assert_ne!(service_pid, worker_pid);
    assert_eq!(srv["state"], "response_flushed_peer_closed");
    assert_eq!(cli["state"], "received_private_handoff");
    let data = fs::read(proc.path("received.json"))?;
    assert_eq!(data, proc.bytes);
    let pin: [u8; 32] = Sha256::digest(&data).into();
    for (r, me, peer, identity) in [
        (&srv, service_pid, worker_pid, &proc.worker_pin),
        (&cli, worker_pid, service_pid, &proc.service_pin),
    ] {
        assert_eq!(r["process_id"], me);
        assert_eq!(r["peer_process_id"], peer);
        assert!(r["peer_start_time_ticks"].as_u64().is_some_and(|n| n > 0));
        assert_eq!(r["peer_executable_sha256"], identity.executable_sha256);
        assert_eq!(r["peer_cgroup_sha256"], identity.cgroup_sha256);
        assert_eq!(r["peer_boot_id_sha256"], identity.boot_id_sha256);
        assert_eq!(r["binding"], json!(binding));
        assert_eq!(r["grant_id"], approved.grant.grant.grant_id);
        assert_eq!(r["publication_sha256"], json!(pin));
    }
    let meta = fs::symlink_metadata(proc.path("received.json"))?;
    assert!(meta.is_file());
    assert_eq!(meta.nlink(), 1);
    assert_eq!(meta.mode() & 0o7777, 0o600);
    let received: PreapprovedNeuronPublicationV2 = serde_json::from_slice(&data)?;
    println!(
        "REGISTERED_NEURON_PRIVATE_HANDOFF {}",
        json!({
            "service_pid":service_pid,"worker_pid":worker_pid,
            "publication_sha256":pin,"publication_bytes":data.len(),
            "request_sha256":binding.request_sha256,"grant_id":received.envelope.grant.grant.grant_id,
            "setup_us":setup.as_micros(),"exchange_us":exchange.as_micros(),
        })
    );
    Ok(received.envelope)
}
