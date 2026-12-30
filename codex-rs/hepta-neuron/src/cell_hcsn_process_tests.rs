use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;

const ROOT_ENV: &str = "HEPTA_HCSN_RENEWAL_PROCESS_ROOT";
const PHASE_ENV: &str = "HEPTA_HCSN_RENEWAL_PROCESS_PHASE";

fn state_json(owner: &HcsnJournal) -> serde_json::Value {
    let snapshot = checked(owner.snapshot(&scope("run1")));
    let state = snapshot
        .checkpoint
        .unwrap_or_else(|| panic!("missing HCSN state"));
    serde_json::json!({
        "revision": snapshot.revision,
        "checkpoint": state.digest().to_string(),
        "state_q56": state.states_q56(),
        "boundary_q24": state.boundary_q24().collect::<Vec<_>>(),
        "sequence": state.sequence(),
        "monotonic_micros": state.monotonic_micros(),
        "model_time_q24": state.model_time_q24(),
    })
}

#[test]
#[ignore = "subprocess entry point exercised by hcsn_independent_process_reopen_matches_continuous_state"]
fn hcsn_process_entrypoint() {
    let path = std::path::PathBuf::from(checked(std::env::var_os(ROOT_ENV).ok_or("missing root")));
    let phase = checked(std::env::var(PHASE_ENV));
    // The parent owns removal. A child failure must not erase its journal.
    let fixture = std::mem::ManuallyDrop::new(Fixture(path));
    let definition = hcsn_definition();
    let encoder = HcsnEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let before_bytes = if phase == "resume" {
        Some(checked(std::fs::read(fixture.0.join(FILE))))
    } else {
        None
    };
    let mut owner = checked(hcsn_open(&fixture, definition.clone()));
    let before = match phase.as_str() {
        "seed" => {
            for (operation, time, observation) in [("initial", 10, 0), ("second", 20, 1)] {
                hcsn_commit(
                    &mut owner,
                    &definition,
                    &encoder,
                    &mut model,
                    request(operation, time, observation),
                );
            }
            serde_json::Value::Null
        }
        "resume" => {
            assert_eq!(
                Some(checked(std::fs::read(fixture.0.join(FILE)))),
                before_bytes
            );
            let before = state_json(&owner);
            let replay = checked(enter_cell_step(
                &definition,
                &owner,
                &encoder,
                request("second", 20, 1),
                /*now_micros*/ 30,
            ));
            assert!(matches!(replay, CellStepEntryV1::Replayed(_)));
            assert_eq!((encoder.0.get(), model.calls, model.reads), (0, 0, 0));
            hcsn_commit(
                &mut owner,
                &definition,
                &encoder,
                &mut model,
                request("third", 1000, 8),
            );
            before
        }
        _ => panic!("unknown child phase"),
    };
    let evidence = serde_json::json!({
        "pid": std::process::id(), "before": before, "after": state_json(&owner),
        "model_fixture_calls": model.calls, "model_readbacks": model.reads,
        "encoder_calls": encoder.0.get(), "features": model.features,
    });
    let mut file = checked(
        std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(fixture.0.join(format!("{phase}.json"))),
    );
    checked(file.write_all(&checked(serde_json::to_vec_pretty(&evidence))));
    checked(file.sync_all());
}

#[test]
fn hcsn_independent_process_reopen_matches_continuous_state() {
    let continuous = Fixture::new();
    let restarted = Fixture::new();
    let definition = hcsn_definition();
    let encoder = HcsnEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let mut owner = checked(hcsn_open(&continuous, definition.clone()));
    for (operation, time, observation) in
        [("initial", 10, 0), ("second", 20, 1), ("third", 1000, 8)]
    {
        hcsn_commit(
            &mut owner,
            &definition,
            &encoder,
            &mut model,
            request(operation, time, observation),
        );
    }
    let mut children = Vec::new();
    for phase in ["seed", "resume"] {
        let output = checked(
            std::process::Command::new(checked(std::env::current_exe()))
                .args([
                    "--exact",
                    "cell_journal::tests::temporal::hcsn::process::hcsn_process_entrypoint",
                    "--ignored",
                    "--nocapture",
                ])
                .env(ROOT_ENV, &restarted.0)
                .env(PHASE_ENV, phase)
                .output(),
        );
        assert!(
            output.status.success(),
            "child {phase}: {} {}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        let evidence: serde_json::Value = checked(serde_json::from_slice(&checked(std::fs::read(
            restarted.0.join(format!("{phase}.json")),
        ))));
        children.push(evidence);
    }
    assert_ne!(children[0]["pid"], children[1]["pid"]);
    assert_ne!(children[0]["pid"], serde_json::json!(std::process::id()));
    assert_eq!(children[0]["after"], children[1]["before"]);
    assert_eq!(state_json(&owner), children[1]["after"]);
    assert_eq!(children[0]["model_fixture_calls"], 2);
    assert_eq!(children[1]["model_fixture_calls"], 1);
    assert_eq!(children[1]["model_readbacks"], 0);
    let reopened = checked(hcsn_open(&restarted, definition));
    assert_eq!(
        checked(owner.snapshot(&scope("run1"))),
        checked(reopened.snapshot(&scope("run1")))
    );
    println!(
        "HCSN_RENEWAL_PROCESS_EVIDENCE {}",
        serde_json::json!({"children": children, "parent_pid": std::process::id()})
    );
}
