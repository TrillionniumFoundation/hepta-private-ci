use super::*;
use pretty_assertions::assert_eq;

#[test]
fn opened_append_handle_replays_from_start_and_keeps_the_writer_lock()
-> Result<(), Box<dyn std::error::Error>> {
    let root = tempfile::tempdir()?;
    let path = root.path().join("metrics");
    let file = OpenOptions::new()
        .create_new(true)
        .append(true)
        .read(true)
        .open(&path)?;
    let expected;
    {
        let mut writer = MetricsGroupCommitV1::open_file(file)?;
        writer.stage(MetricSampleV1 {
            scope_digest: Digest32::of_bytes(b"scope"),
            operation_digest: Digest32::of_bytes(b"operation"),
            phase: MetricPhaseV1::Admission,
            latency_micros: 11,
            succeeded: true,
        })?;
        expected = writer.flush()?.expect("one durable row");
    }
    let mut file = OpenOptions::new().append(true).read(true).open(&path)?;
    file.seek(std::io::SeekFrom::End(/*offset*/ 0))?;
    let writer = MetricsGroupCommitV1::open_file(file)?;
    assert_eq!(writer.committed_rows(), 1);
    assert_eq!(writer.committed_groups(), 1);
    assert_eq!(writer.committed_head(), expected.head_digest);
    let other = OpenOptions::new().append(true).read(true).open(&path)?;
    assert!(matches!(
        MetricsGroupCommitV1::open_file(other),
        Err(MetricsJournalErrorV1::WriterUnavailable),
    ));
    let independent = OpenOptions::new().append(true).read(true).open(&path)?;
    assert!(
        independent.try_lock().is_err(),
        "a failed admission cannot unlock the owner"
    );
    drop(independent);
    drop(writer);
    let file = OpenOptions::new().append(true).read(true).open(&path)?;
    assert_eq!(MetricsGroupCommitV1::open_file(file)?.committed_rows(), 1);
    Ok(())
}

#[test]
fn opened_handle_at_eof_cannot_hide_an_incomplete_record() -> Result<(), Box<dyn std::error::Error>>
{
    let root = tempfile::tempdir()?;
    let path = root.path().join("metrics");
    let mut file = OpenOptions::new()
        .create_new(true)
        .append(true)
        .read(true)
        .open(&path)?;
    file.write_all(b"incomplete-record")?;
    let retained = file.try_clone()?;
    assert!(matches!(
        MetricsGroupCommitV1::open_file(file),
        Err(MetricsJournalErrorV1::Corrupt),
    ));
    let independent = OpenOptions::new().append(true).read(true).open(&path)?;
    independent.try_lock()?;
    independent.unlock()?;
    drop(independent);
    assert_eq!(
        retained.metadata()?.len(),
        b"incomplete-record".len() as u64
    );
    assert_eq!(fs::read(&path)?, b"incomplete-record");
    Ok(())
}
