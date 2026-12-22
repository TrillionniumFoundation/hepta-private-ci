//! Actual published g3 candidates; this suite does not adopt a runtime head.
//! A child of the existing descendant fixture, retaining real Memory/Ledger owners.
use super::*;
use codex_hepta_agentd::RidgeReadoutFilesV1;
use codex_hepta_agentd::RidgeReadoutFitBudgetV1;
use codex_hepta_agentd::RidgeReadoutRestoreFilesV3;
use codex_hepta_agentd::RidgeReadoutSlotV1;
use codex_hepta_agentd::SharedRidgeReadoutBuildOutcomeV3;
use codex_hepta_agentd::SharedRidgeReadoutCandidateV3;
use codex_hepta_agentd::SharedRidgeReadoutRestoreIdentityV3;
use codex_hepta_agentd::decode_shared_ridge_readout_restore_v3;
use codex_hepta_agentd::read_shared_ridge_readout_restore_v3;
use codex_hepta_agentd::read_shared_ridge_restore_v1;
use codex_hepta_agentd::write_shared_ridge_readout_restore_v3;
use codex_hepta_agentd::write_shared_ridge_restore_v1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_types::Generation;
use std::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::mem::ManuallyDrop;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;

#[path = "shared_ridge_restore_circuit_trust.rs"]
mod bootstrap;
#[path = "shared_ridge_readout_artifact_process.rs"]
mod process;
#[path = "shared_ridge_readout_artifact_bootstrap.rs"]
mod saved;

fn create(path: &Path) -> File {
    let mut options = OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    options.open(path).unwrap()
}

struct Files {
    root: tempfile::TempDir,
}
impl Files {
    fn new() -> Self {
        let root = tempfile::tempdir().unwrap();
        drop(create(&root.path().join("journal")));
        drop(create(&root.path().join("witness")));
        Self { root }
    }
    fn handles(&self) -> RidgeReadoutFilesV1 {
        RidgeReadoutFilesV1 {
            journal: OpenOptions::new()
                .read(true)
                .write(true)
                .open(self.root.path().join("journal"))
                .unwrap(),
            witness: OpenOptions::new()
                .read(true)
                .write(true)
                .open(self.root.path().join("witness"))
                .unwrap(),
            record_capacity: 64,
        }
    }
}

async fn changed(
    r: &mut Ready,
    files: &Files,
) -> (
    RidgeReadoutSlotV1,
    DescendantRidgeReplayHostV2,
    SharedRidgeReadoutCandidateV3,
    SharedExperienceUseV1,
) {
    let mut content = fixture::content();
    r.append_equal_decision("readout-g3-extra", &mut content);
    let (old_extra, _) = r.wrapper("readout-g3-original-wrapper", &content).await;
    let dataset = freeze(&r.experiment.owner, "readout-g3-all-three");
    let mut parent = r.parent().await;
    let state = r
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&old_extra, dataset.clone())],
            50,
        )
        .await
        .unwrap();
    assert_eq!(state.snapshot().unwrap().members.len(), 3);
    let descendant = r
        .host
        .ridge_descendant_target_v2(&mut parent, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    let new_source = grant(r, &old_extra, &descendant).await;
    let prepared = descendant
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&new_source, dataset)],
            50,
        )
        .await
        .unwrap();
    let mut slot = r
        .host
        .open_ridge_readout_slot_v1(
            id("g3-publication-slot"),
            parent,
            files.handles(),
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let fitted = slot
        .fit_descendant_readout_v1(
            &slot.version().unwrap(),
            id("g3-readout-candidate"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            RidgeReadoutFitBudgetV1 {
                maximum_elapsed_micros: 60_000_000,
                maximum_numeric_working_bytes: 2 << 20,
            },
            50,
        )
        .await
        .unwrap();
    assert!(
        fitted.has_action_change(),
        "extra admitted row must change this concrete fit"
    );
    assert_eq!(fitted.binding().input.member_count, 3);
    let SharedRidgeReadoutBuildOutcomeV3::Candidate(candidate) = slot
        .build_descendant_readout_artifact_v3(
            &slot.version().unwrap(),
            fitted,
            &descendant,
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap()
    else {
        panic!("this fixture requires a changed readout");
    };
    (slot, descendant, candidate, new_source)
}

fn request(
    r: &Ready,
    candidate: &SharedRidgeReadoutCandidateV3,
) -> LearningArtifactPublishRequestV1 {
    let pin = candidate.pin();
    let mut manifest = pin.predecessor_manifest.manifest.clone();
    manifest.artifact_id = pin.operation_id.clone();
    manifest.generation = Generation::new(/*value*/ 3).unwrap();
    manifest.provenance_mode = ProvenanceModeV1::DatasetDerived;
    manifest.source_dataset_digests = pin.source_dataset_digests().unwrap();
    manifest.lineage_digests = pin.lineage_digests().unwrap();
    manifest.predecessor_ids = vec![pin.predecessor_manifest.manifest.artifact_id.clone()];
    manifest.rollback_predecessor = Some(pin.predecessor_manifest.manifest.artifact_id.clone());
    manifest.bytes_digest = pin.head_digest;
    manifest.encoded_size_bytes = candidate.payload().len() as u64;
    manifest.compatibility_digest = pin.compatibility_digest().unwrap();
    manifest.schema_profile_digest = pin.schema_profile_digest();
    manifest.normalization_digest = pin.provenance.normalization_digest;
    manifest.training_code_digest = digest("fixed-anchor-readout-test-code-v3");
    r.publication.parameter_request(
        &r.owner,
        manifest,
        candidate.payload().to_vec(),
        /*sequence*/ 3,
    )
}

async fn ordinary_readout(r: &Ready, slot: &mut RidgeReadoutSlotV1) {
    let pending = slot
        .begin(
            &slot.version().unwrap(),
            id("during-fit-publication"),
            id("during-fit-query"),
            &[-fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    slot.complete(&pending, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
}

#[tokio::test]
async fn published_readout_accepts_new_log_tail_but_rejects_epoch_and_reopen_aba() {
    let mut r = Ready::new(500).await;
    let files = Files::new();
    let (mut slot, descendant, mut candidate, _) = changed(&mut r, &files).await;
    let capture = candidate.pin().provenance.captured_checkpoint_digest;
    ordinary_readout(&r, &mut slot).await;
    assert_ne!(slot.version().unwrap().checkpoint_digest(), capture);
    let publish = request(&r, &candidate);
    let receipt = slot
        .publish_descendant_readout_artifact_v3(
            &slot.version().unwrap(),
            &mut candidate,
            &descendant,
            &r.experiment.owner,
            &mut r.owner,
            publish.clone(),
        )
        .await
        .unwrap();
    assert_eq!(
        candidate.publication_history(&r.owner, &publish).unwrap(),
        Some(receipt)
    );
    assert_eq!(
        slot.history().binding.head_digest,
        candidate.pin().predecessor_head.head_digest()
    );
    assert_eq!(
        r.owner.registry().records().len(),
        3,
        "publication does not install g3 into the g2 slot"
    );

    for reopen in [false, true] {
        let mut r = Ready::new(500).await;
        let files = Files::new();
        let (mut slot, descendant, mut candidate, _) = changed(&mut r, &files).await;
        let epoch = slot.version().unwrap().epoch();
        let publish = request(&r, &candidate);
        let before = r.owner.registry().snapshot();
        if reopen {
            drop(slot);
            slot = r
                .host
                .open_ridge_readout_slot_v1(
                    id("g3-publication-slot"),
                    r.parent().await,
                    files.handles(),
                    &r.experiment.owner,
                    &r.owner,
                    50,
                )
                .await
                .unwrap();
        } else {
            slot.advance_epoch(&slot.version().unwrap(), &r.experiment.owner, &r.owner, 50)
                .await
                .unwrap();
        }
        assert!(slot.version().unwrap().epoch() > epoch);
        assert!(
            slot.publish_descendant_readout_artifact_v3(
                &slot.version().unwrap(),
                &mut candidate,
                &descendant,
                &r.experiment.owner,
                &mut r.owner,
                publish.clone()
            )
            .await
            .is_err()
        );
        assert!(slot.version().is_err());
        assert_eq!(r.owner.registry().snapshot(), before);
        assert!(
            candidate
                .publication_history(&r.owner, &publish)
                .unwrap()
                .is_none()
        );
    }
}

#[tokio::test]
async fn loaded_readout_closes_on_either_source_revocation_without_erasing_ack() {
    for old in [false, true] {
        let mut r = Ready::new(500).await;
        let files = Files::new();
        let (mut slot, descendant, mut candidate, new_source) = changed(&mut r, &files).await;
        let publish = request(&r, &candidate);
        saved::staged(&files.root.path().join("g2.restore"), |file| {
            write_shared_ridge_restore_v1(file, &r.pin, &r.request).unwrap()
        });
        let identity = saved::staged(&files.root.path().join("g3.restore"), |file| {
            write_shared_ridge_readout_restore_v3(file, &candidate, &publish).unwrap()
        });
        let receipt = slot
            .publish_descendant_readout_artifact_v3(
                &slot.version().unwrap(),
                &mut candidate,
                &descendant,
                &r.experiment.owner,
                &mut r.owner,
                publish.clone(),
            )
            .await
            .unwrap();
        let mut restored = r
            .host
            .load_readout_from_restore_v3(
                saved::files(
                    files.root.path(),
                    &r.publication.config.root,
                    &r.owner,
                    &r.request,
                    &publish,
                ),
                &identity,
                &r.experiment.owner,
                &r.owner,
                50,
            )
            .await
            .unwrap();
        restored
            .host
            .predict_descendant_readout_candidate_v3(
                &mut restored.candidate,
                &r.experiment.owner,
                &r.owner,
                id("live-before-revoke"),
                &[0, 0, 0],
                50,
            )
            .await
            .unwrap();
        let history = r.owner.registry().snapshot();
        r.store
            .revoke_shared_experience(&r.memory_owner, if old { &r.current } else { &new_source })
            .await
            .unwrap();
        assert!(
            restored
                .host
                .predict_descendant_readout_candidate_v3(
                    &mut restored.candidate,
                    &r.experiment.owner,
                    &r.owner,
                    id("denied-after-revoke"),
                    &[0, 0, 0],
                    50
                )
                .await
                .is_err()
        );
        let second = restored
            .host
            .predict_descendant_readout_candidate_v3(
                &mut restored.candidate,
                &r.experiment.owner,
                &r.owner,
                id("closed-after-revoke"),
                &[0, 0, 0],
                50,
            )
            .await
            .err()
            .unwrap();
        assert!(matches!(
            second,
            codex_hepta_agentd::RidgeReadoutPublicationErrorV3::Readout(
                codex_hepta_agentd::RidgeReadoutErrorV1::Closed
            )
        ));
        assert_eq!(
            candidate.publication_history(&r.owner, &publish).unwrap(),
            Some(receipt)
        );
        assert_eq!(r.owner.registry().snapshot(), history);
    }
}

fn child(root: &Path, phase: &str, scenario: &str) -> serde_json::Value {
    let (_, module) = module_path!().split_once("::").unwrap();
    let name = format!("{module}::artifact_process_child");
    let output = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", &name, "--ignored", "--nocapture"])
        .env("HEPTA_READOUT_ARTIFACT_ROOT", root)
        .env("HEPTA_READOUT_ARTIFACT_PHASE", phase)
        .env("HEPTA_READOUT_ARTIFACT_SCENARIO", scenario)
        .env("TMPDIR", root)
        .env("TMP", root)
        .env("TEMP", root)
        .output()
        .unwrap();
    let stdout = String::from_utf8(output.stdout).unwrap();
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        output.status.success(),
        "{phase}/{scenario}: {stdout}\n{stderr}"
    );
    serde_json::from_str(
        stdout
            .lines()
            .find_map(|line| {
                line.split_once("READOUT_ARTIFACT_PROCESS_EVIDENCE ")
                    .map(|(_, value)| value)
            })
            .expect("the actual child must emit its own result"),
    )
    .unwrap()
}

#[test]
fn published_g3_readout_restores_in_new_process_with_original_signed_owner_files() {
    for scenario in ["live", "old_revoked", "new_revoked"] {
        let root = tempfile::tempdir().unwrap();
        let published = child(root.path(), "publish", scenario);
        let consumed = child(root.path(), "consume", scenario);
        assert_ne!(published["pid"], consumed["pid"]);
        assert_ne!(published["pid"], std::process::id());
        assert_ne!(consumed["pid"], std::process::id());
        assert_eq!(consumed["process_a"], published["pid"]);
        assert_eq!(consumed["scenario"], scenario);
        assert_eq!(consumed["accepted"], if scenario == "live" { 1 } else { 0 });
        assert_eq!(consumed["rejected"], if scenario == "live" { 3 } else { 1 });
        assert_eq!(consumed["artifact_records"], 3);
        assert_eq!(consumed["b_successful_owner_requests"], 0);
        assert_eq!(consumed["original_payload_and_sidecar_unchanged"], true);
        assert_eq!(consumed["historical_ack_retained"], true);
        println!("READOUT_ARTIFACT_PROCESS_EVIDENCE {published}");
        println!("READOUT_ARTIFACT_PROCESS_EVIDENCE {consumed}");
    }
}

#[test]
#[ignore = "the active C4 parent explicitly runs independent A and B processes"]
fn artifact_process_child() {
    let root = PathBuf::from(std::env::var_os("HEPTA_READOUT_ARTIFACT_ROOT").unwrap());
    let phase = std::env::var("HEPTA_READOUT_ARTIFACT_PHASE").unwrap();
    let scenario = std::env::var("HEPTA_READOUT_ARTIFACT_SCENARIO").unwrap();
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap()
        .block_on(async {
            match phase.as_str() {
                "publish" => process::publish(&root, &scenario).await,
                "consume" => process::consume(&root, &scenario).await,
                _ => panic!("unknown C4 process phase"),
            }
        });
}

#[path = "shared_ridge_registered_adoption.rs"]
mod registered_adoption;
