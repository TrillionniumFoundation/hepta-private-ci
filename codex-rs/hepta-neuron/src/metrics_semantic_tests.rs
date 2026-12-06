use super::*;

use pretty_assertions::assert_eq;

#[test]
fn invalid_later_quantile_cannot_commit_any_part_of_a_group() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("initialize the ledger");
    let first = event(21);
    writer
        .append_group(std::slice::from_ref(&first))
        .expect("commit the preceding group");
    let sequence = writer.recorded_sequence();
    let before = std::fs::read(&fixture.0).expect("committed bytes");
    let later = event(22);
    let mut invalid = event(23);
    invalid.p95_micros = invalid.p99_micros + 1;

    assert_eq!(
        writer.append_group(&[later.clone(), invalid.clone()]),
        Err(NeuronMetricsErrorV1::InvalidEvent)
    );
    assert_eq!(writer.recorded_sequence(), sequence);
    assert_eq!(
        std::fs::read(&fixture.0).expect("bytes after rejection"),
        before
    );
    assert!(!writer.contains_recorded_plan(later.plan_digest));
    assert!(!writer.contains_recorded_plan(invalid.plan_digest));

    // Correcting only the invalid ordering admits the entire original group.
    invalid.p95_micros = invalid.p99_micros;
    let committed = writer
        .append_group(&[later.clone(), invalid.clone()])
        .expect("validation rejection must neither poison nor consume the group");
    assert_eq!(
        (
            committed.first_sequence,
            committed.final_sequence,
            committed.committed_events
        ),
        (sequence + 1, sequence + 2, 2)
    );
    drop(writer);

    let reopened = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("reopen all acknowledged groups");
    assert_eq!(reopened.recorded_sequence(), sequence + 2);
    for metric in [first, later, invalid] {
        assert!(reopened.contains_committed_plan(metric.plan_digest));
    }
}

#[test]
fn wrong_generation_cannot_repair_a_torn_frame_or_retain_the_lock() {
    let fixture = Fixture::new();
    let mut writer = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("initialize the ledger");
    let first = event(31);
    let second = event(32);
    writer
        .append_group(std::slice::from_ref(&first))
        .expect("commit the complete predecessor");
    let committed_length = std::fs::metadata(&fixture.0)
        .expect("predecessor size")
        .len();
    writer
        .append_group(std::slice::from_ref(&second))
        .expect("write a real second frame");
    let full_length = std::fs::metadata(&fixture.0).expect("two-frame size").len();
    drop(writer);

    // Preserve the real second-frame length field, but cut its body in half.
    let partial_frame = (full_length - committed_length) / 2;
    assert!(partial_frame > 4);
    let file = fixture.file();
    file.set_len(committed_length + partial_frame)
        .expect("tear the second frame");
    file.sync_data().expect("persist the torn frame");
    let observer = file
        .try_clone()
        .expect("retain the shared file description");
    let before = std::fs::read(&fixture.0).expect("torn bytes before rejected recovery");
    let different_generation = Generation::new(generation().get() + 1).expect("other generation");
    let rejected = NeuronMetricsGroupCommitWriterV1::open(file, scope(), different_generation);
    assert!(matches!(rejected, Err(NeuronMetricsErrorV1::ScopeMismatch)));
    assert_eq!(
        std::fs::read(&fixture.0).expect("bytes after wrong generation"),
        before
    );

    // The retained clone makes a leaked lock observable to a fresh opener.
    let recovered = NeuronMetricsGroupCommitWriterV1::open(fixture.file(), scope(), generation())
        .expect("the matching generation must acquire the released lock");
    assert!(recovered.recovered_partial_tail());
    assert_eq!(recovered.recorded_sequence(), 1);
    assert!(recovered.contains_committed_plan(first.plan_digest));
    assert!(!recovered.contains_recorded_plan(second.plan_digest));
    assert_eq!(
        std::fs::metadata(&fixture.0).expect("repaired size").len(),
        committed_length
    );
    drop(observer);
}
