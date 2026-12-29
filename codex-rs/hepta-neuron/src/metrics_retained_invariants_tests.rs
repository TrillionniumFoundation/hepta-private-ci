use super::*;

use pretty_assertions::assert_eq;

#[test]
fn invalid_latency_quantiles_preserve_committed_bytes_and_sequence() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("open");
    let committed = event(/*value*/ 1);
    let receipt = writer
        .append_group(std::slice::from_ref(&committed))
        .expect("seed committed metric");
    drop(writer);
    let before = std::fs::read(&fixture.0).expect("committed bytes");

    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("reopen");
    let mut invalid = event(/*value*/ 2);
    invalid.p95_micros = invalid.p99_micros + 1;
    assert_eq!(
        writer.append_group(std::slice::from_ref(&invalid)),
        Err(NeuronMetricsErrorV1::InvalidEvent)
    );
    assert_eq!(writer.recorded_sequence(), receipt.final_sequence);
    assert_eq!(writer.completed_execution_count(), 1);
    assert!(writer.contains_committed_plan(committed.plan_digest));
    assert!(!writer.contains_recorded_plan(invalid.plan_digest));
    drop(writer);
    assert_eq!(std::fs::read(&fixture.0).expect("rejected bytes"), before);
}

#[test]
fn wrong_generation_reopen_preserves_committed_bytes_and_original_owner() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("open");
    let committed = event(/*value*/ 1);
    let receipt = writer
        .append_group(std::slice::from_ref(&committed))
        .expect("seed committed metric");
    drop(writer);
    let before = std::fs::read(&fixture.0).expect("committed bytes");

    assert!(matches!(
        NeuronMetricsGroupCommitWriterV1::open(
            fixture.file(),
            scope(),
            Generation::new(/*value*/ 2).expect("different generation"),
        ),
        Err(NeuronMetricsErrorV1::ScopeMismatch)
    ));
    assert_eq!(std::fs::read(&fixture.0).expect("rejected bytes"), before);

    let writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("original generation reopens");
    assert_eq!(writer.recorded_sequence(), receipt.final_sequence);
    assert_eq!(writer.completed_execution_count(), 1);
    assert!(writer.contains_committed_plan(committed.plan_digest));
    drop(writer);
    assert_eq!(std::fs::read(&fixture.0).expect("reopened bytes"), before);
}
