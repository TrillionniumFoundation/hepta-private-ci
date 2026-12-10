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

use super::ControlledFixture;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchErrorV1;
use super::Observation;
use super::Q;
use super::verify_neuron_feature_receipt_v1;
use crate::final_use_authorizer::IssuerProcessIdentityConfig;
use crate::final_use_authorizer::neuron_envelope_delivery::PreapprovedNeuronPublicationV2;

type Check<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
const PROFILE: &str = "hepta.neuron.local-preapproved-research.v1";

fn private_file(path: &Path, contents: &[u8]) -> Check<()> {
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

struct DirectProcesses {
    root: tempfile::TempDir,
    worker: PathBuf,
    service: PathBuf,
    worker_pin: IssuerProcessIdentityConfig,
    service_pin: IssuerProcessIdentityConfig,
    bytes: Vec<u8>,
}

impl DirectProcesses {
    fn prepare(f: &ControlledFixture, mismatch: bool, accept_ms: u64) -> Check<Self> {
        let root = tempfile::tempdir()?;
        fs::set_permissions(root.path(), fs::Permissions::from_mode(0o700))?;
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
        let bytes = serde_json::to_vec_pretty(&PreapprovedNeuronPublicationV2 {
            schema_version: 2,
            operation: "neuron.microbatch.worker.v1".into(),
            envelope: f.envelope(),
        })?;
        let digest: [u8; 32] = Sha256::digest(&bytes).into();
        let uid = rustix::process::geteuid().as_raw();
        let path = |n: &str| root.path().join(n);
        let plan = &f.base.plan;
        let identity = plan.snapshot.identity();
        let head = &plan.heads[0];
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

    fn path(&self, name: &str) -> PathBuf {
        self.root.path().join(name)
    }

    fn start(&self, service: bool) -> Check<Child> {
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

    async fn exchange(&self, replace_source: bool) -> Check<(u32, u32, Output, Output)> {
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

fn report(output: &Output) -> Check<Value> {
    assert!(
        output.status.success(),
        "process failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    Ok(serde_json::from_slice(&output.stdout)?)
}

#[tokio::test]
async fn ordinary_worker_receives_from_the_actual_service_then_cold_owner_rejects_replay()
-> Check<()> {
    let start = Instant::now();
    let f = ControlledFixture::new();
    let proc = DirectProcesses::prepare(&f, false, 30000)?;
    let setup_us = start.elapsed().as_micros();
    let exchange_start = Instant::now();
    let (service_pid, worker_pid, service, worker) = proc.exchange(true).await?;
    let exchange_us = exchange_start.elapsed().as_micros();
    assert_ne!(service_pid, worker_pid);
    let srv = report(&service)?;
    let cli = report(&worker)?;
    assert_eq!(srv["state"], "response_flushed_peer_closed");
    assert_eq!(cli["state"], "received_private_handoff");
    let binding = serde_json::to_value(f.base.plan.final_use_binding())?;
    let hash: [u8; 32] = Sha256::digest(&proc.bytes).into();
    let path = proc.path("received.json");
    let bytes = fs::read(&path)?;
    assert_eq!(bytes, proc.bytes);
    let m = fs::symlink_metadata(&path)?;
    assert!(m.is_file());
    assert_eq!(m.mode() & 0o7777, 0o600);
    assert_eq!(m.nlink(), 1);
    let publication: PreapprovedNeuronPublicationV2 = serde_json::from_slice(&bytes)?;
    for (r, me, peer, pin) in [
        (&srv, service_pid, worker_pid, &proc.worker_pin),
        (&cli, worker_pid, service_pid, &proc.service_pin),
    ] {
        assert_eq!(r["profile"], PROFILE);
        assert_eq!(r["process_id"], me);
        assert_eq!(r["peer_process_id"], peer);
        assert!(r["peer_start_time_ticks"].as_u64().is_some_and(|n| n > 0));
        assert_eq!(r["peer_executable_sha256"], pin.executable_sha256);
        assert_eq!(r["peer_cgroup_sha256"], pin.cgroup_sha256);
        assert_eq!(r["peer_boot_id_sha256"], pin.boot_id_sha256);
        assert_eq!(r["binding"], binding);
        assert_eq!(r["publication_sha256"], json!(hash));
        assert_eq!(r["grant_id"], publication.envelope.grant.grant.grant_id);
        assert!(r.get("envelope").is_none());
    }
    let dispatch_start = Instant::now();
    let mut owner_worker = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    assert_eq!(owner_worker.metrics.recorded_sequence(), 0);
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    let output = model
        .execute_controlled(
            &mut owner_worker,
            f.base.now,
            &f.base.plan,
            &publication.envelope,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("controlled numerical result");
    verify_neuron_feature_receipt_v1(&f.base.request(), &output.feature_receipt)
        .expect("exact feature binding");
    assert_eq!(
        output.feature_receipt.drive_q24,
        vec![Q, -Q, Q / 2, 2 * Q, -Q]
    );
    assert_eq!(
        output.feature_receipt.prediction_q24,
        vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
    );
    assert_eq!(
        output.execution.results[0].prediction_q24,
        output.feature_receipt.prediction_q24
    );
    assert_eq!(output.execution.metric_sequence, 2);
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(f.base.authority.capacity()?.used_nonces, 1);
    let dispatch_us = dispatch_start.elapsed().as_micros();
    drop(model);
    drop(owner_worker);
    drop(publication);
    let cold_start = Instant::now();
    let f = f.into_cold();
    let cold_publication: PreapprovedNeuronPublicationV2 =
        serde_json::from_slice(&fs::read(&path)?)?;
    let mut reopened = f.base.worker();
    let (mut model, calls) = f.base.model(Observation::Success);
    assert_eq!(
        model.execute_controlled(
            &mut reopened,
            f.base.now,
            &f.base.plan,
            &cold_publication.envelope,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(reopened.metrics.recorded_sequence(), 2);
    assert_eq!(f.base.authority.capacity()?.used_nonces, 1);
    let cold_us = cold_start.elapsed().as_micros();
    let retry = proc.start(false)?.wait_with_output().await?;
    assert!(!retry.status.success());
    assert!(String::from_utf8_lossy(&retry.stderr).contains("already present"));
    assert_eq!(fs::read(path)?, bytes);
    let worker_size = fs::metadata(&proc.worker)?.len();
    let service_size = fs::metadata(&proc.service)?.len();
    println!(
        "DIRECT_NEURON_PROCESS {}",
        json!({"worker":cli,"service":srv,"worker_elf_bytes":worker_size,
        "service_elf_bytes":service_size,"double_pin_hashed_elf_bytes":2*(worker_size+service_size),
        "publication_bytes":bytes.len(),"setup_us":setup_us,"exchange_us":exchange_us,"dispatch_us":dispatch_us,
        "cold_reopen_and_replay_us":cold_us,"total_us":start.elapsed().as_micros(),"numeric_forwards":1,"cold_forwards":0})
    );
    Ok(())
}

#[tokio::test]
async fn changed_plan_fails_direct_delivery_before_handoff_or_claim() -> Check<()> {
    let f = ControlledFixture::new();
    let proc = DirectProcesses::prepare(&f, true, 30000)?;
    let (_, _, srv, cli) = proc.exchange(false).await?;
    assert!(!srv.status.success());
    assert!(!cli.status.success());
    assert!(String::from_utf8_lossy(&srv.stderr).contains("complete published plan binding"));
    assert!(!proc.path("received.json").exists());
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    assert_eq!(f.base.worker().metrics.recorded_sequence(), 0);
    Ok(())
}

#[tokio::test]
async fn one_shot_service_preserves_an_occupied_name_and_cleans_up_after_accept_timeout()
-> Check<()> {
    let f = ControlledFixture::new();
    let proc = DirectProcesses::prepare(&f, false, 100)?;
    let socket = proc.path("s");
    private_file(&socket, b"existing research file")?;
    let occupied = proc.start(true)?.wait_with_output().await?;
    assert!(!occupied.status.success());
    assert_eq!(fs::read(&socket)?, b"existing research file");
    fs::remove_file(&socket)?;
    let expired = timeout(
        Duration::from_secs(10),
        proc.start(true)?.wait_with_output(),
    )
    .await??;
    assert!(!expired.status.success());
    assert!(String::from_utf8_lossy(&expired.stderr).contains("accept timed out"));
    assert!(!socket.exists());
    assert!(!proc.path("received.json").exists());
    assert_eq!(f.base.authority.capacity()?.used_nonces, 0);
    Ok(())
}
