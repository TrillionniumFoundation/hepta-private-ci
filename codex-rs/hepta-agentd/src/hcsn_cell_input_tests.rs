//! Functional test authority only. Existing synthetic publication grants stay
//! unchanged; external Cell process success never supplies CURRENT or Replay.

use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_types::Generation;
use serde_json::Value;
use serde_json::json;

use super::support::Publication;
use super::*;
use crate::HcsnCellInputErrorV1;
use crate::HcsnCellMaterialBindingV1;
use crate::HcsnPenPhaseProfileV1;
use crate::RestoredHcsnPenInputV1;
use crate::restored_hcsn_pen_request_v1;

fn binding_only_fixture(publication: &Publication) -> HcsnCellMaterialBindingV1 {
    let validated = validate_artifact_manifest_v2(
        publication.manifest.clone(),
        crate::authbus_ingress::now_ms().expect("clock"),
    )
    .expect("fixture manifest");
    HcsnCellMaterialBindingV1 {
        version: [7; 64],
        store_id: digest("binding-only fixture, no Cell store"),
        operation: digest("binding-only original operation"),
        contract: digest("binding-only original contract"),
        catalog_generation: 2,
        catalog_commitment: digest("binding-only original floor"),
        artifact_id: publication.manifest.artifact_id.clone(),
        generation: publication.manifest.generation,
        manifest_digest: validated.manifest_digest,
        payload_digest: publication.manifest.bytes_digest,
        normalization_digest: publication.manifest.normalization_digest,
        profile: HcsnPenPhaseProfileV1::native_scalar(),
    }
}

fn input(
    publication: &Publication,
    observed: HcsnCellMaterialBindingV1,
    payload: &Path,
) -> RestoredHcsnPenInputV1 {
    RestoredHcsnPenInputV1 {
        observed,
        manifest: publication.manifest.clone(),
        policy_id: publication.source.policy_id().clone(),
        snapshot: File::open(&publication.snapshot).expect("existing owner snapshot"),
        payload: File::open(payload).expect("restored file capability"),
    }
}

#[tokio::test]
async fn cell_binding_only_refuses_original_duty_manifest_and_abi_mismatch() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let expected = binding_only_fixture(&publication);
    for observed in [
        {
            let mut value = expected.clone();
            value.operation = digest("different operation");
            value
        },
        {
            let mut value = expected.clone();
            value.version[63] ^= 1;
            value
        },
        {
            let mut value = expected.clone();
            value.catalog_commitment = digest("different floor");
            value
        },
    ] {
        assert!(matches!(
            restored_hcsn_pen_request_v1(
                &expected,
                input(&publication, observed, &publication.payload)
            ),
            Err(HcsnCellInputErrorV1::Binding("original Cell material"))
        ));
    }
    let mut wrong = expected.clone();
    wrong.profile.schema = digest("other model family");
    assert!(matches!(
        restored_hcsn_pen_request_v1(
            &wrong,
            input(&publication, wrong.clone(), &publication.payload)
        ),
        Err(HcsnCellInputErrorV1::Binding("independent pins or ABI"))
    ));
    let mut altered = input(&publication, expected.clone(), &publication.payload);
    altered.manifest.training_code_digest = digest("unregistered manifest field");
    assert!(matches!(
        restored_hcsn_pen_request_v1(&expected, altered),
        Err(HcsnCellInputErrorV1::Binding("original manifest or ABI"))
    ));
}

#[tokio::test]
async fn cell_binding_only_cannot_replace_actual_payload_validation() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let expected = binding_only_fixture(&publication);
    let path = fixture.root.path().join("damaged-restored.bin");
    let mut damaged = MODEL.to_vec();
    damaged[0] ^= 1;
    std::fs::write(&path, damaged).expect("own damaged fixture");
    let request =
        restored_hcsn_pen_request_v1(&expected, input(&publication, expected.clone(), &path))
            .expect("data pins do not attest actual bytes");
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    assert!(fixture.handle.call(request).await.is_err());
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

fn read_json(path: &Path) -> Value {
    serde_json::from_slice(&std::fs::read(path).expect("fixture JSON file")).expect("fixture JSON")
}

fn cell_process(executable: &Path, phase: &str, args: &[&Path], logs: &Path) -> Value {
    let stdout_path = logs.join(format!("{phase}.stdout.json"));
    let stderr_path = logs.join(format!("{phase}.stderr.log"));
    let start = Instant::now();
    let mut child = Command::new(executable)
        .arg(phase)
        .args(args)
        .env_clear()
        .stdout(Stdio::from(
            File::create_new(&stdout_path).expect("new stdout"),
        ))
        .stderr(Stdio::from(
            File::create_new(&stderr_path).expect("new stderr"),
        ))
        .spawn()
        .expect("actual ordinary Cell example");
    let status = loop {
        if let Some(status) = child.try_wait().expect("Cell child status") {
            break status;
        }
        if start.elapsed() >= Duration::from_secs(10) {
            let _ = child.kill();
            let _ = child.wait();
            panic!(
                "Cell fixture phase exceeded its 10s bound; stderr={}",
                std::fs::read_to_string(&stderr_path).unwrap_or_default()
            );
        }
        std::thread::sleep(Duration::from_millis(10));
    };
    let stderr = std::fs::read_to_string(&stderr_path).expect("Cell stderr");
    println!("cell_hcsn_actual_child_stages phase={phase} stderr={stderr}");
    println!(
        "cell_hcsn_actual_child_completion phase={phase} seconds={} status={status}",
        start.elapsed().as_secs_f64()
    );
    assert!(status.success(), "Cell {phase} {status}: {stderr}");
    let value = read_json(&stdout_path);
    println!(
        "cell_hcsn_actual_child phase={phase} seconds={} result={value}",
        start.elapsed().as_secs_f64()
    );
    value
}

fn observed_binding(pins: &Value) -> HcsnCellMaterialBindingV1 {
    assert_eq!(pins["schema"], "hepta-hcsn-cell-owner-pins-v1");
    assert_eq!(pins["profile"], "hepta-hcsnpd01-native-scalar-v1");
    let original = &pins["identity"];
    let digest_at = |value: &Value| {
        value
            .as_str()
            .expect("digest string")
            .parse::<Digest32>()
            .expect("digest")
    };
    let version_hex = pins["version"].as_str().expect("TCV1 string");
    assert_eq!(version_hex.len(), 128);
    let mut version = [0_u8; 64];
    version[..32].copy_from_slice(digest_at(&json!(&version_hex[..64])).as_array());
    version[32..].copy_from_slice(digest_at(&json!(&version_hex[64..])).as_array());
    HcsnCellMaterialBindingV1 {
        version,
        store_id: digest_at(&pins["store_id"]),
        operation: digest_at(&pins["operation"]),
        contract: digest_at(&pins["contract"]),
        catalog_generation: pins["catalog_generation"].as_u64().expect("generation"),
        catalog_commitment: digest_at(&pins["catalog_commitment"]),
        artifact_id: id(original["artifact_id"].as_str().expect("artifact id")),
        generation: Generation::new(original["generation"].as_u64().expect("generation"))
            .expect("generation"),
        manifest_digest: digest_at(&original["manifest_digest"]),
        payload_digest: digest_at(&original["payload_digest"]),
        normalization_digest: digest_at(&original["normalization_digest"]),
        profile: HcsnPenPhaseProfileV1::native_scalar(),
    }
}

fn actual_cell_roundtrip(
    fixture: &Fixture,
    publication: &Publication,
) -> (
    HcsnCellMaterialBindingV1,
    HcsnCellMaterialBindingV1,
    PathBuf,
) {
    let executable = PathBuf::from(
        std::env::var_os("HEPTA_HCSN_CELL_EXAMPLE")
            .expect("qualification requires actual Cell example path"),
    );
    let expected_elf: Digest32 = std::env::var("HEPTA_HCSN_CELL_EXAMPLE_SHA256")
        .expect("qualification requires frozen ELF SHA256")
        .parse()
        .expect("ELF pin");
    let file = File::open(&executable).expect("ordinary ELF");
    assert!(file.metadata().expect("ELF metadata").is_file());
    assert_eq!(
        Digest32::of_reader(file, 64 * 1024 * 1024).expect("bounded ELF read"),
        expected_elf
    );
    let original = binding_only_fixture(publication);
    let root = fixture.root.path().join("actual-cell-retention");
    let identity_path = fixture.root.path().join("cell-identity.json");
    let identity = json!({"artifact_id":original.artifact_id.as_str(),"generation":original.generation.get(),
        "manifest_digest":original.manifest_digest.to_string(),"payload_digest":original.payload_digest.to_string(),
        "normalization_digest":original.normalization_digest.to_string()});
    std::fs::write(
        &identity_path,
        serde_json::to_vec(&identity).expect("identity"),
    )
    .expect("identity file");
    let roundtrip_start = Instant::now();
    let packed = cell_process(
        &executable,
        "pack-fixture-v2",
        &[&root, &publication.payload, &identity_path],
        fixture.root.path(),
    );
    assert_eq!(packed["test_storage_identities_only"], true);
    assert_eq!(packed["production_authorization"], false);
    let material_path = root.join("material-pins.json");
    let material_bytes = std::fs::read(&material_path).expect("independent original material pin");
    let material = read_json(&material_path);
    let reserved = cell_process(
        &executable,
        "reserve-fixture-v2",
        &[&root, &material_path],
        fixture.root.path(),
    );
    assert_eq!(reserved["acknowledged"], false);
    for field in ["operation", "contract", "version", "store_id"] {
        assert_eq!(reserved["pins"][field], material[field]);
    }
    assert!(!root.join("owner-pins.json").exists());
    let reserved_path = root.join("reserved-pins.json");
    let reserved_bytes = std::fs::read(&reserved_path).expect("original reservation pin");
    let acknowledged = cell_process(
        &executable,
        "acknowledge-fixture-v2",
        &[&root, &reserved_path],
        fixture.root.path(),
    );
    assert_eq!(acknowledged["acknowledged"], true);
    assert_eq!(acknowledged["original_initial_copy_only"], true);
    for field in ["operation", "contract", "version", "store_id"] {
        assert_eq!(acknowledged["pins"][field], material[field]);
    }
    assert_eq!(
        std::fs::read(&material_path).expect("material pin unchanged"),
        material_bytes
    );
    assert_eq!(
        std::fs::read(&reserved_path).expect("reservation pin unchanged"),
        reserved_bytes
    );
    let pins_path = root.join("owner-pins.json");
    let prepared = cell_process(
        &executable,
        "seal-source-fixture-v2",
        &[&root, &pins_path],
        fixture.root.path(),
    );
    assert_eq!(prepared["test_storage_identities_only"], true);
    assert_eq!(prepared["production_authorization"], false);
    let independent = std::fs::read(&pins_path).expect("pins retained before restoration");
    let expected = observed_binding(&serde_json::from_slice::<Value>(&independent).expect("pins"));
    assert!(!root.join("fixture-source-cache").exists());
    assert!(!root.join("fixture-inputs").exists());
    let output = fixture.root.path().join("actual-restored-cell");
    let restored = cell_process(
        &executable,
        "restore-fixture",
        &[&root, &pins_path, &output],
        fixture.root.path(),
    );
    assert_eq!(restored["schema"], "hepta-hcsn-cell-restoration-v1");
    assert_eq!(restored["profile"], "hepta-hcsnpd01-native-scalar-v1");
    let numeric = HcsnPenPhaseProfileV1::native_scalar();
    assert_eq!(
        restored["numeric_profile"],
        json!({"schema":numeric.schema.to_string(),
        "runtime":numeric.runtime.to_string(),"device":numeric.device.to_string(),
        "objective":numeric.objective.to_string(),"compatibility":numeric.compatibility.to_string()})
    );
    for field in [
        "grants_current",
        "grants_replay",
        "grants_final_use",
        "grants_adoption",
        "grants_reward",
    ] {
        assert_eq!(restored[field], false);
    }
    assert_eq!(
        std::fs::read(&pins_path).expect("pins unchanged"),
        independent
    );
    let observed = observed_binding(&restored["pins"]);
    let payload = output.join("model.bin");
    assert_eq!(
        std::fs::read(&payload).expect("restored original bytes"),
        MODEL
    );
    assert_ne!(payload, publication.payload);
    println!(
        "HCSN_CELL_PHASE_PROTOCOL_V2 end_to_end_seconds={} original_manifest_and_current_validity_ms=30000 original_replay_grant_seconds=3600",
        roundtrip_start.elapsed().as_secs_f64()
    );
    println!(
        "HCSN_CELL_TEST_AUTHORITY_ONLY elf={expected_elf} payload={} original_cache_absent=true production_current=false",
        original.payload_digest
    );
    (expected, observed, payload)
}

#[tokio::test]
#[ignore = "requires explicitly pinned ordinary Cell example; test authority only"]
async fn cell_native_retention_restore_then_actual_actor_and_fresh_replay() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let (expected, observed, payload) = actual_cell_roundtrip(&fixture, &publication);
    let request = restored_hcsn_pen_request_v1(&expected, input(&publication, observed, &payload))
        .expect("restored input binding");
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let Reply::Loaded(model) = fixture
        .handle
        .call(request)
        .await
        .expect("actual owner cold load")
    else {
        panic!("loaded model");
    };
    let mut maximum = 0.0_f32;
    for row in ROWS[12..].chunks_exact(61) {
        let points = row[2..18].try_into().expect("raw coordinates");
        let Reply::PenPhasePrediction(value) = fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points,
            })
            .await
            .expect("actual restored model inference")
        else {
            panic!("logits");
        };
        assert_eq!(value.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(
            value.prediction.spike_count,
            u16::from_le_bytes([row[19], row[20]])
        );
        for (index, actual) in value.prediction.logits.iter().enumerate() {
            let p = 21 + 4 * index;
            let reference = f32::from_le_bytes(row[p..p + 4].try_into().expect("reference"));
            maximum = maximum.max((actual - reference).abs());
        }
    }
    assert!(maximum <= 0.003);
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&access, &publication.source)
        .await
        .expect("existing test owner revoke");
    assert!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model: model.clone(),
                points: [0; 16]
            })
            .await
            .is_err()
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::PredictPenPhase {
                model,
                points: [0; 16]
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    println!(
        "HCSN_CELL_TEST_AUTHORITY_ONLY rows=8 max_abs={maximum} fresh_replay_revoke_refused=true production_current=false"
    );
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
#[ignore = "requires explicitly pinned ordinary Cell example; test authority only"]
async fn cell_native_restore_cannot_supply_current_after_registry_damage() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish(&mut fixture, MODEL, |_| {}).await;
    let (expected, observed, payload) = actual_cell_roundtrip(&fixture, &publication);
    std::fs::write(
        &publication.snapshot,
        b"corrupted test registry after Cell restoration",
    )
    .expect("fixture corruption");
    let request = restored_hcsn_pen_request_v1(&expected, input(&publication, observed, &payload))
        .expect("data binding only");
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let refused = fixture.handle.call(request).await;
    assert!(
        crate::authbus_ingress::now_ms().expect("clock") < publication.manifest.expires_at,
        "CURRENT-corruption case must not pass because the original publication expired"
    );
    assert!(refused.is_err());
    println!(
        "HCSN_CELL_TEST_AUTHORITY_ONLY fresh_current_corruption_refused=true production_current=false"
    );
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
