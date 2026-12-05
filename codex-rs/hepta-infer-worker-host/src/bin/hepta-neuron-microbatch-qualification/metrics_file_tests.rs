use codex_hepta_neuron::NeuronBatchMetricV1;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

use super::QualificationMetricsFile;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[test]
fn original_qualification_metrics_reopen_the_durable_record() -> TestResult {
    let directory = tempfile::tempdir()?;
    let (owned, file) = QualificationMetricsFile::create(directory.path())?;
    let scope = Digest32::of_bytes(b"qualification.file-owner.scope");
    let generation = Generation::new(1)?;
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(file, scope, generation)?;
    let commit = writer.append_group(&[NeuronBatchMetricV1 {
        plan_digest: Digest32::of_bytes(b"qualification.file-owner.plan"),
        execution_digest: Digest32::of_bytes(b"qualification.file-owner.execution"),
        request_count: 2,
        elapsed_micros: 20,
        observed_cpu_micros: 0,
        observed_rss_bytes: 0,
        p95_micros: 10,
        p99_micros: 10,
        lock_wait_micros: 0,
        measurements_mask: 0,
    }])?;
    let length = owned.len()?;
    drop(writer);
    let recovered = NeuronMetricsGroupCommitWriterV1::open(owned.reopen()?, scope, generation)?;
    assert_eq!(commit.final_sequence, 1);
    assert_eq!(recovered.recorded_sequence(), commit.final_sequence);
    assert_eq!(owned.len()?, length);
    assert!(!recovered.recovered_partial_tail());
    Ok(())
}

#[cfg(unix)]
#[test]
fn qualification_metrics_are_created_with_private_file_permissions() -> TestResult {
    let directory = tempfile::tempdir()?;
    let (_owned, file) = QualificationMetricsFile::create(directory.path())?;
    assert_eq!(file.metadata()?.permissions().mode() & 0o077, 0);
    Ok(())
}

#[cfg(unix)]
#[test]
fn qualification_metrics_reject_a_replacement_inode_before_header_writes() -> TestResult {
    let directory = tempfile::tempdir()?;
    let (owned, file) = QualificationMetricsFile::create(directory.path())?;
    drop(file);
    std::fs::rename(&owned.path, directory.path().join("original.metrics"))?;
    std::fs::write(&owned.path, [])?;
    std::fs::set_permissions(&owned.path, std::fs::Permissions::from_mode(0o600))?;
    let attempt = owned.reopen().map(|file| {
        NeuronMetricsGroupCommitWriterV1::open(
            file,
            Digest32::of_bytes(b"qualification.replaced.scope"),
            Generation::new(1).expect("generation"),
        )
    });
    let foreign_bytes = std::fs::read(&owned.path)?;
    assert!(
        attempt.is_err() && foreign_bytes.is_empty(),
        "replacement rejected={}, foreign bytes written={}",
        attempt.is_err(),
        foreign_bytes.len()
    );
    Ok(())
}

#[cfg(unix)]
#[test]
fn qualification_metrics_reject_a_symlink_before_external_header_writes() -> TestResult {
    let directory = tempfile::tempdir()?;
    let outside = tempfile::tempdir()?;
    let target = outside.path().join("external.metrics");
    std::fs::write(&target, [])?;
    std::fs::set_permissions(&target, std::fs::Permissions::from_mode(0o600))?;
    let (owned, file) = QualificationMetricsFile::create(directory.path())?;
    drop(file);
    std::fs::rename(&owned.path, directory.path().join("original.metrics"))?;
    std::os::unix::fs::symlink(&target, &owned.path)?;
    let attempt = owned.reopen().map(|file| {
        NeuronMetricsGroupCommitWriterV1::open(
            file,
            Digest32::of_bytes(b"qualification.symlink.scope"),
            Generation::new(1).expect("generation"),
        )
    });
    let external_bytes = std::fs::read(target)?;
    assert!(
        attempt.is_err() && external_bytes.is_empty(),
        "symlink rejected={}, external bytes written={}",
        attempt.is_err(),
        external_bytes.len()
    );
    Ok(())
}
