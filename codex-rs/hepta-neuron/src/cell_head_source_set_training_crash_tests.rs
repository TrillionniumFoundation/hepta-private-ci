use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::process::Command;

const DIRECTORY: &str = "HEPTA_STRICT_SOURCE_SET_CRASH_DIRECTORY";
const PHASE: &str = "HEPTA_STRICT_SOURCE_SET_CRASH_PHASE";

#[test]
fn strict_crash_child() -> TestResult {
    let Some(root) = std::env::var_os(DIRECTORY) else {
        return Ok(());
    };
    let phase = std::env::var(PHASE)?;
    let temp = Temp(root.into());
    let (n, sources) = setup(&temp, "candidate")?;
    let owners = sources.owners(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    temp.write("strict-original-request", &request::encode(&request)?)?;
    let mut journal = open(&temp, owners.clone())?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let mut authority = Authority::install(&temp, &preview)?;
    let permit = journal.admit(&mut learner, &request, &n.binding, &mut authority)?;
    if phase == "completed" {
        let completion = permit.run()?;
        temp.write(
            "strict-original-completion",
            &super::super::super::source_set_completion::encode_for(
                COMPLETION,
                &completion,
                owners.budget.maximum_frame_payload_bytes,
            )?,
        )?;
        temp.write(
            "strict-original-artifact",
            &completion
                .artifact
                .ok_or("missing strict candidate")?
                .to_bytes()?,
        )?;
    } else if phase != "admitted" {
        return Err("unknown strict crash phase".into());
    }
    // Bypass Drop/unwinding; only OS exit releases original file/witness locks.
    std::process::exit(42)
}

#[test]
fn actual_process_exit_cold_reads_strict_unknown_or_exact_completion_without_refitting()
-> TestResult {
    for phase in ["admitted", "completed"] {
        let temp = Temp::new()?;
        let child = Command::new(std::env::current_exe()?)
            .args([
                "--exact",
                "cell_head_training::source_set_training::tests::crash::strict_crash_child",
                "--nocapture",
            ])
            .env(DIRECTORY, &temp.0)
            .env(PHASE, phase)
            .output()?;
        assert_eq!(
            child.status.code(),
            Some(42),
            "stdout={} stderr={}",
            String::from_utf8_lossy(&child.stdout),
            String::from_utf8_lossy(&child.stderr)
        );
        let (n, sources) = setup(&temp, "candidate")?;
        let owners = sources.owners(&n)?;
        let request = request::decode(&fs::read(temp.0.join("strict-original-request"))?)?;
        let before = fs::read(temp.0.join("strict-training"))?;
        let mut journal = open(&temp, owners.clone())?;
        let status = journal.readback(&request)?;
        match &status {
            CellHeadSourceSetTrainingStatusV1::Completed { completion, .. }
                if phase == "completed" =>
            {
                assert_eq!(
                    super::super::super::source_set_completion::encode_for(
                        COMPLETION,
                        completion,
                        owners.budget.maximum_frame_payload_bytes
                    )?,
                    fs::read(temp.0.join("strict-original-completion"))?
                );
                assert_eq!(
                    completion
                        .artifact
                        .as_ref()
                        .ok_or("missing cold artifact")?
                        .to_bytes()?,
                    fs::read(temp.0.join("strict-original-artifact"))?
                );
            }
            CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_) if phase == "admitted" => {
                let mut fresh = sources.learner(&n)?;
                // No authority call is necessary to refuse a cold UNKNOWN.
                let scratch = Temp::new()?;
                let mut empty = open(&scratch, owners)?;
                let preview = empty.preview(&fresh, &request, &n.binding)?;
                let mut authority = Authority::install(&scratch, &preview)?;
                assert!(matches!(
                    journal.admit(&mut fresh, &request, &n.binding, &mut authority),
                    Err(E::AttemptAlreadyAdmitted)
                ));
                assert_eq!(authority.reads, [0; 4]);
                assert_eq!(authority.consumer_entries, 0);
                assert!(fresh.attempt_receipt().is_none());
            }
            _ => return Err("cold strict state did not match original process phase".into()),
        }
        assert_eq!(journal.readback(&request)?, status);
        assert_eq!(
            crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
            before
        );
    }
    Ok(())
}
