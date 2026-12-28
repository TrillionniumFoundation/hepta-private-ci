//! Explicit two-version cold-read qualification, using the existing real fitter.
//! Exported files are test-only readback copies, never transferable live permits.

use super::super::CellHeadTrainingJournalV1;
use super::super::CellHeadTrainingStatusV1;
use super::super::codec;
use super::super::completion;
use super::super::request;
use super::support::*;
use crate::*;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::{self};
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

fn fixture_root() -> TestResult<PathBuf> {
    Ok(PathBuf::from(
        std::env::var_os("HEPTA_RAW_PROFILE_FIXTURE_ROOT")
            .ok_or("HEPTA_RAW_PROFILE_FIXTURE_ROOT is required for explicit compatibility runs")?,
    ))
}

fn retain_stage(
    journal: &mut CellHeadTrainingJournalV1<FileAnchorWitnessStore>,
    directory: &Path,
) -> TestResult {
    fs::create_dir(directory)?;
    for (name, bytes) in [
        (
            "training",
            crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
        ),
        ("training-witness", journal.store.witness.snapshot_bytes()?),
    ] {
        let mut destination = File::create_new(directory.join(name))?;
        destination.write_all(&bytes)?;
        destination.sync_all()?;
    }
    #[cfg(unix)]
    File::open(directory)?.sync_all()?;
    Ok(())
}

#[test]
#[ignore = "explicit baseline export; requires a fresh qualification output directory"]
fn export_original_raw_files() -> TestResult {
    let root = fixture_root()?;
    fs::create_dir(&root)?;
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let permit = journal.admit(
        &mut learner,
        &request,
        numerical.context(),
        &mut authorization,
    )?;
    retain_stage(permit.journal, &root.join("admitted"))?;
    let original = permit.run()?;
    assert_eq!(authorization.reads, (2, 2));
    assert_eq!(learner.attempt_receipt(), Some(&original.attempt));
    assert!(matches!(
        original.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    retain_stage(&mut journal, &root.join("completed"))?;
    let CellHeadTrainingStatusV1::Completed {
        admission,
        completion: restored,
    } = journal.readback(&request)?
    else {
        return Err("missing original completion".into());
    };
    assert_eq!(*restored, original);
    for (name, bytes) in [
        ("request.json", request::encode(&request)?),
        ("admission.json", codec::encode_admission(&admission)?),
        (
            "completion.json",
            completion::encode(&original, owners().budget.maximum_frame_payload_bytes)?,
        ),
        (
            "artifact.json",
            original
                .artifact
                .as_ref()
                .ok_or("missing actual artifact")?
                .to_bytes()?,
        ),
    ] {
        let mut file = File::create_new(root.join(name))?;
        file.write_all(&bytes)?;
        file.sync_all()?;
    }
    #[cfg(unix)]
    File::open(&root)?.sync_all()?;
    println!("RAW_ORIGINAL_FIT {original:?}");
    verify_original_files(&root)
}

#[test]
#[ignore = "explicit new-version cold read of retained baseline bytes"]
fn cold_read_original_raw_files() -> TestResult {
    verify_original_files(&fixture_root()?)
}

fn verify_original_files(root: &Path) -> TestResult {
    let request_bytes = fs::read(root.join("request.json"))?;
    let request = request::decode(&request_bytes)?;
    assert_eq!(request::encode(&request)?, request_bytes);
    let admission_bytes = fs::read(root.join("admission.json"))?;
    let completion_bytes = fs::read(root.join("completion.json"))?;
    let artifact_bytes = fs::read(root.join("artifact.json"))?;
    for stage in ["admitted", "completed"] {
        let temp = Temp::new()?;
        let original_file = fs::read(root.join(stage).join("training"))?;
        let original_witness = fs::read(root.join(stage).join("training-witness"))?;
        temp.write("training", &original_file)?;
        temp.write("training-witness", &original_witness)?;
        let mut journal = temp.open()?;
        // Cold readback creates no learner, authorization adapter, or live permit.
        let state = journal.readback(&request)?;
        match (stage, state) {
            ("admitted", CellHeadTrainingStatusV1::AdmittedUnknown(admission)) => {
                assert_eq!(codec::encode_admission(&admission)?, admission_bytes);
            }
            (
                "completed",
                CellHeadTrainingStatusV1::Completed {
                    admission,
                    completion: result,
                },
            ) => {
                assert_eq!(codec::encode_admission(&admission)?, admission_bytes);
                assert_eq!(
                    completion::encode(&result, owners().budget.maximum_frame_payload_bytes)?,
                    completion_bytes
                );
                assert_eq!(
                    result
                        .artifact
                        .as_ref()
                        .ok_or("lost cold artifact")?
                        .to_bytes()?,
                    artifact_bytes
                );
            }
            _ => return Err("original lifecycle state did not survive cold read".into()),
        }
        assert_eq!(
            crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
            original_file
        );
        assert_eq!(journal.store.witness.snapshot_bytes()?, original_witness);
        println!(
            "RAW_LEGACY_COLD_READ stage={stage} journal={} witness={} admission={} completion={}",
            Digest32::of_bytes(&original_file),
            Digest32::of_bytes(&original_witness),
            Digest32::of_bytes(&admission_bytes),
            Digest32::of_bytes(&completion_bytes)
        );
    }
    Ok(())
}
