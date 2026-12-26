use super::*;
use pretty_assertions::assert_eq;
use std::process::Command;

const DIRECTORY: &str = "HEPTA_TRAINING_CRASH_FIXTURE_DIRECTORY";
const PHASE: &str = "HEPTA_TRAINING_CRASH_FIXTURE_PHASE";

#[test]
fn crash_child() -> TestResult {
    let Some(root) = std::env::var_os(DIRECTORY) else {
        return Ok(());
    };
    let phase = std::env::var(PHASE)?;
    let temp = Temp(root.into());
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    temp.write("original-request", &request::encode(&request)?)?;
    let mut journal = temp.open()?;
    let permit = journal.admit(
        &mut learner,
        &request,
        numerical.context(),
        &mut authorization,
    )?;
    if phase == "completed" {
        let completion = permit.run()?;
        temp.write(
            "original-completion",
            &completion::encode(&completion, owners().budget.maximum_frame_payload_bytes)?,
        )?;
        temp.write(
            "original-artifact",
            &completion.artifact.ok_or("missing candidate")?.to_bytes()?,
        )?;
    } else if phase != "admitted" {
        return Err("unknown crash phase".into());
    }
    // Deliberately bypass Drop and all normal unwinding. The parent opens the
    // actual files and independent witness after OS process exit releases locks.
    std::process::exit(42)
}

#[test]
fn actual_process_exit_preserves_unknown_and_exact_completed_readback() -> TestResult {
    for phase in ["admitted", "completed"] {
        let temp = Temp::new()?;
        let child = Command::new(std::env::current_exe()?)
            .args([
                "--exact",
                "cell_head_training::budgeted::tests::crash::crash_child",
                "--nocapture",
            ])
            .env(DIRECTORY, &temp.0)
            .env(PHASE, phase)
            .output()?;
        assert_eq!(
            child.status.code(),
            Some(42),
            "{}",
            String::from_utf8_lossy(&child.stderr)
        );
        let request = request::decode(&fs::read(temp.0.join("original-request"))?)?;
        let bytes_before = fs::read(temp.0.join("training"))?;
        let mut cold = temp.open()?;
        let state = cold.readback(&request)?;
        if phase == "completed" {
            let CellHeadTrainingStatusV1::Completed {
                completion: restored,
                ..
            } = &state
            else {
                return Err("missing original process result".into());
            };
            assert_eq!(
                completion::encode(restored, owners().budget.maximum_frame_payload_bytes)?,
                fs::read(temp.0.join("original-completion"))?
            );
            assert_eq!(
                restored
                    .artifact
                    .as_ref()
                    .ok_or("missing cold ordinary artifact")?
                    .to_bytes()?,
                fs::read(temp.0.join("original-artifact"))?
            );
        } else {
            assert!(matches!(
                state,
                CellHeadTrainingStatusV1::AdmittedUnknown(_)
            ));
            let (numerical, mut authorization) = numerical(&temp, "candidate")?;
            let mut fresh = numerical.learner()?;
            assert!(matches!(
                cold.admit(
                    &mut fresh,
                    &request,
                    numerical.context(),
                    &mut authorization
                ),
                Err(E::AttemptAlreadyAdmitted)
            ));
            assert!(fresh.attempt_receipt().is_none());
            assert_eq!(authorization.reads, (0, 0));
        }
        assert_eq!(cold.readback(&request)?, state);
        assert_eq!(
            crate::journal_lock::snapshot_bytes(&mut cold.store.file)?,
            bytes_before
        );
    }
    Ok(())
}
