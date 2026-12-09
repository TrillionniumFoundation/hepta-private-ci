//! Behavioral qualification of the original local research profile and controlled owner.
use super::ControlledFixture;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchErrorV1;
use super::Observation;
use super::Q;
use super::verify_neuron_feature_receipt_v1;
use crate::final_use_authorizer::neuron_envelope_delivery::PreapprovedNeuronPublicationV2;
use crate::neuron_microbatch::controlled_delivery_fixture::Check;
use crate::neuron_microbatch::controlled_delivery_fixture::DirectProcesses;
use crate::neuron_microbatch::controlled_delivery_fixture::PROFILE;
use crate::neuron_microbatch::controlled_delivery_fixture::private_file;
use crate::neuron_microbatch::controlled_delivery_fixture::report;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;
use std::fs;
use std::os::unix::fs::MetadataExt;
use std::time::Duration;
use std::time::Instant;
use tokio::time::timeout;

#[tokio::test]
async fn ordinary_worker_receives_from_the_actual_service_then_cold_owner_rejects_replay()
-> Check<()> {
    let start = Instant::now();
    let f = ControlledFixture::new();
    let proc = DirectProcesses::prepare(None, &f.base.plan, &f.envelope(), false, 30000)?;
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
    let proc = DirectProcesses::prepare(None, &f.base.plan, &f.envelope(), true, 30000)?;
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
    let proc = DirectProcesses::prepare(None, &f.base.plan, &f.envelope(), false, 100)?;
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
