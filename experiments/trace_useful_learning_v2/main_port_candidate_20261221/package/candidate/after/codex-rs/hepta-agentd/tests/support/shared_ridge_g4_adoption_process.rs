//! A closes its real owners; B uses their original files and public bootstrap.
use super::*;
#[path = "shared_ridge_g4_adoption_publisher.rs"]
mod publisher;
#[path = "shared_ridge_g4_adoption_consumer.rs"]
mod consumer;

fn nine_input_paths(
    slot: &Path, artifacts: &Path, owner: &LearningArtifactOwnerService,
    payload_files: [&str; 3],
) -> Vec<(&'static str, PathBuf)> {
    let receipt = owner.current_registry_view(50).unwrap().receipt();
    let snapshot = artifacts.join("registries").join(format!(
        "{}-{}.snapshot", receipt.head_digest, receipt.file_digest,
    ));
    let mut paths = Vec::new();
    for (roles, restore, payload) in [
        (["g2.restore", "g2.snapshot", "g2.payload"], "g2.restore", payload_files[0]),
        (["g3.restore", "g3.snapshot", "g3.payload"], "g3.restore", payload_files[1]),
        (["g4.restore", "g4.snapshot", "g4.payload"], "g4.restore", payload_files[2]),
    ] {
        paths.push((roles[0], slot.join(restore)));
        paths.push((roles[1], snapshot.clone()));
        paths.push((roles[2], artifacts.join("payloads").join(payload)));
    }
    paths
}
fn input_manifest(paths: &[(&str, PathBuf)]) -> serde_json::Value {
    assert_eq!(paths.len(), 9);
    serde_json::Value::Array(paths.iter().map(|(role, path)| {
        let bytes = fs::read(path).unwrap();
        serde_json::json!({"role":role,"path":path,"bytes":bytes.len(),
            "sha256":Digest32::of_bytes(&bytes).to_string()})
    }).collect())
}
fn input_file(paths: &[(&str, PathBuf)], role: &str) -> File {
    File::open(&paths.iter().find(|(name, _)| *name == role).unwrap().1).unwrap()
}
fn nine_files(paths: &[(&str, PathBuf)]) -> RidgeReadoutRestoreFilesV4 {
    RidgeReadoutRestoreFilesV4 {
        ancestor_g3: RidgeReadoutRestoreFilesV3 {
            predecessor_restore: input_file(paths, "g2.restore"),
            predecessor_snapshot: input_file(paths, "g2.snapshot"),
            predecessor_payload: input_file(paths, "g2.payload"),
            candidate_restore: input_file(paths, "g3.restore"),
            candidate_snapshot: input_file(paths, "g3.snapshot"),
            candidate_payload: input_file(paths, "g3.payload"),
        },
        candidate_restore: input_file(paths, "g4.restore"),
        candidate_snapshot: input_file(paths, "g4.snapshot"),
        candidate_payload: input_file(paths, "g4.payload"),
    }
}


fn child(root: &Path, phase: &str, scenario: &str) -> serde_json::Value {
    let (_, module) = module_path!().split_once("::").unwrap();
    let name = format!("{module}::g4_adoption_process_child");
    let output = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", &name, "--ignored", "--nocapture"])
        .env("HEPTA_G4_ADOPTION_ROOT", root).env("HEPTA_G4_ADOPTION_PHASE", phase)
        .env("HEPTA_G4_ADOPTION_SCENARIO", scenario)
        .env("TMPDIR", root).env("TMP", root).env("TEMP", root).output().unwrap();
    let evidence = root.join(format!("g4-{phase}-{scenario}"));
    fs::create_dir(&evidence).unwrap();
    fs::write(evidence.join("stdout.log"), &output.stdout).unwrap();
    fs::write(evidence.join("stderr.log"), &output.stderr).unwrap();
    fs::write(evidence.join("status.json"), serde_json::to_vec_pretty(&serde_json::json!({
        "controller_pid":std::process::id(),"phase":phase,"scenario":scenario,
        "exit_code":output.status.code(),"success":output.status.success(),
    })).unwrap()).unwrap();
    let stdout = String::from_utf8(output.stdout).unwrap();
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(output.status.success(), "{phase}/{scenario}: {stdout}\n{stderr}");
    serde_json::from_str(stdout.lines().find_map(|line| line.split_once("G4_ADOPTION_PROCESS_EVIDENCE ")
        .map(|(_, value)| value)).expect("real process evidence")).unwrap()
}
#[test]
fn g4_native_owner_recovers_in_independent_process_with_original_nine_files_and_no_new_adoption() {
    for scenario in ["live", "old_revoked", "g3_revoked", "g4_revoked"] {
        let evidence = std::env::var_os("HEPTA_C75_PROCESS_EVIDENCE_DIR");
        let temporary = if let Some(directory) = &evidence {
            tempfile::Builder::new().prefix(&format!("g4-adopt-{scenario}-")).tempdir_in(directory).unwrap()
        } else { tempfile::tempdir().unwrap() };
        let (root, _cleanup) = if evidence.is_some() {
            (temporary.keep(), None)
        } else { (temporary.path().to_path_buf(), Some(temporary)) };
        let adopted = child(&root, "adopt", scenario);
        let recovered = child(&root, "recover", scenario);
        assert_ne!(adopted["pid"], recovered["pid"]);
        assert_ne!(adopted["pid"], std::process::id());
        assert_ne!(recovered["pid"], std::process::id());
        assert_eq!(recovered["process_a"], adopted["pid"]);
        assert_eq!(recovered["scenario"], scenario);
        assert_eq!(recovered["accepted"], if scenario == "live" { 1 } else { 0 });
        assert_eq!(recovered["rejected"], 1);
        assert_eq!(recovered["artifact_records"], 4);
        assert_eq!(recovered["b_successful_owner_requests"], 0);
        assert_eq!(recovered["original_journal_prefix_unchanged"], true);
        assert_eq!(recovered["ledger_frontier_unchanged"], true);
        assert_eq!(recovered["historical_adoption_retained"], true);
        assert_eq!(recovered["historical_ack_retained"], true);
        assert_eq!(recovered["all_nine_input_files_unchanged"], true);
        assert_eq!(recovered["nine_input_files"], adopted["nine_input_files"]);
        assert_eq!(recovered["nine_input_files"].as_array().unwrap().len(), 9);
        assert_eq!(recovered["distinct_input_paths"], 7);
        println!("G4_ADOPTION_PROCESS_EVIDENCE {adopted}");
        println!("G4_ADOPTION_PROCESS_EVIDENCE {recovered}");
    }
}
#[tokio::test]
#[ignore = "the active C75 test invokes actual A/B processes explicitly"]
async fn g4_adoption_process_child() {
    let root = PathBuf::from(std::env::var_os("HEPTA_G4_ADOPTION_ROOT").expect("explicit root"));
    let phase = std::env::var("HEPTA_G4_ADOPTION_PHASE").unwrap();
    let scenario = std::env::var("HEPTA_G4_ADOPTION_SCENARIO").unwrap();
    match phase.as_str() {
        "adopt" => publisher::adopt(&root, &scenario).await,
        "recover" => consumer::recover(&root, &scenario).await,
        _ => panic!("unknown explicit phase"),
    }
}
