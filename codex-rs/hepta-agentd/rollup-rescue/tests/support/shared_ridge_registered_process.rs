//! Actual independent A/B process invocation; the ignored helper is called by
//! this active parent and is not an unexecuted coverage placeholder.
use super::*;

#[path = "shared_ridge_registered_consumer.rs"]
mod consumer;
#[path = "shared_ridge_registered_publisher.rs"]
mod publisher;

fn child(root: &Path, phase: &str, scenario: &str) -> serde_json::Value {
    let (_, module) = module_path!().split_once("::").unwrap();
    let name = format!("{module}::registered_process_child");
    let output = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", &name, "--ignored", "--nocapture"])
        .env("HEPTA_REGISTERED_READOUT_ROOT", root)
        .env("HEPTA_REGISTERED_READOUT_PHASE", phase)
        .env("HEPTA_REGISTERED_READOUT_SCENARIO", scenario)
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
                line.split_once("REGISTERED_READOUT_PROCESS_EVIDENCE ")
                    .map(|(_, value)| value)
            })
            .expect("the actual process must emit its own result"),
    )
    .unwrap()
}

#[test]
fn registered_g3_recovers_in_independent_process_without_refit_resign_or_republication() {
    for scenario in ["live", "old_revoked", "new_revoked"] {
        let root = tempfile::tempdir().unwrap();
        let adopted = child(root.path(), "adopt", scenario);
        let recovered = child(root.path(), "recover", scenario);
        assert_ne!(adopted["pid"], recovered["pid"]);
        assert_ne!(adopted["pid"], std::process::id());
        assert_ne!(recovered["pid"], std::process::id());
        assert_eq!(recovered["process_a"], adopted["pid"]);
        assert_eq!(recovered["scenario"], scenario);
        assert_eq!(
            recovered["accepted"],
            if scenario == "live" { 1 } else { 0 }
        );
        assert_eq!(
            recovered["rejected"],
            if scenario == "live" { 2 } else { 1 }
        );
        assert_eq!(recovered["artifact_records"], 3);
        assert_eq!(recovered["b_successful_owner_requests"], 0);
        assert_eq!(
            recovered["original_payload_sidecars_and_journal_prefix_unchanged"],
            true
        );
        assert_eq!(recovered["ledger_frontier_unchanged"], true);
        assert_eq!(recovered["historical_adoption_retained"], true);
        println!("REGISTERED_READOUT_PROCESS_EVIDENCE {adopted}");
        println!("REGISTERED_READOUT_PROCESS_EVIDENCE {recovered}");
    }
}

#[test]
#[ignore = "the active C5 parent explicitly invokes actual independent A and B processes"]
fn registered_process_child() {
    let root = PathBuf::from(std::env::var_os("HEPTA_REGISTERED_READOUT_ROOT").unwrap());
    let phase = std::env::var("HEPTA_REGISTERED_READOUT_PHASE").unwrap();
    let scenario = std::env::var("HEPTA_REGISTERED_READOUT_SCENARIO").unwrap();
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap()
        .block_on(async {
            match phase.as_str() {
                "adopt" => publisher::adopt(&root, &scenario).await,
                "recover" => consumer::recover(&root, &scenario).await,
                _ => panic!("unknown C5 process phase"),
            }
        });
}
