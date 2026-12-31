//! Owner-derived projection facts, distinct from authorization for a new step.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn original_projection_checks_full_target_and_order_without_writes_before_and_after_reopen() {
    let source = Source::new();
    let children = children();
    let targets: Vec<_> = children.iter().map(|child| child.partition.clone()).collect();
    let genesis = checked(source.prepare(children.clone()));
    let identity = genesis.identity();
    let fixture = Fixture::new();
    let run = checked(TraceRun::open_with_split_genesis(
        fixture.file("children"), fixture.witness(), genesis, /*max_records*/ 64,
    ));
    let journal = checked(fs::read(fixture.0.join("children")));
    let witness = checked(fs::read(fixture.0.join("witness")));
    let verify = |run: &TraceRun| {
        for child in &children {
            let original = &child.partition;
            let model = source.spec.definition.native.model_digest;
            let width = source.spec.definition.native.width;
            assert_eq!(
                checked(run.check_split_projection(original, model, width, &child.indices)),
                identity,
            );
            let mut reversed = child.indices.clone();
            reversed.reverse();
            for (model, width, indices) in [
                (d("different model"), width, child.indices.as_slice()),
                (model, width + 1, child.indices.as_slice()),
                (model, width, reversed.as_slice()),
            ] {
                assert_eq!(
                    run.check_split_projection(original, model, width, indices),
                    Err(CellExecutionError::IncompatibleBundle),
                );
            }
            for field in 0..5 {
                let mut changed = original.clone();
                match field {
                    0 => changed.writer_epoch += 1,
                    1 => changed.source_frontier = d("replacement frontier"),
                    2 => changed.definition.runtime.model_manifest_digest = d("replacement model"),
                    3 => changed.definition.candidates.swap(0, 1),
                    _ => changed.definition.bundle_digest = d("replacement bundle"),
                }
                assert!(run.check_split_projection(&changed, model, width, &child.indices).is_err());
            }
            assert_eq!(
                run.check_split_projection(original, model, width, &[]),
                Err(CellExecutionError::CapacityExceeded),
            );
        }
    };
    verify(&run);
    drop(run);
    let run = checked(TraceRun::reopen_with_split_genesis(
        fixture.file("children"), fixture.witness(), source.spec.clone(),
        targets, identity, /*max_records*/ 64,
    ));
    verify(&run);
    assert_eq!(checked(fs::read(fixture.0.join("children"))), journal);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    // In particular, the cold check observes the retained Q61 state, not a
    // projection through lossy Q24 followed by a fabricated checkpoint.
    assert_eq!(
        checked(run.snapshot(&children[0].partition.scope))
            .checkpoint.expect("original child").trace_q61(),
        &[8, 2],
    );
}

#[test]
fn projection_observation_keeps_original_genesis_after_child_progress() {
    let source = Source::new();
    let children = children();
    let genesis = checked(source.prepare(children.clone()));
    let original = genesis.identity();
    let fixture = Fixture::new();
    let mut run = checked(TraceRun::open_with_split_genesis(
        fixture.file("children"), fixture.witness(), genesis, /*max_records*/ 64,
    ));
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    let child = &children[0];
    let input = raw_input(&child.partition, "after-genesis", /*time*/ 13, &[3, 1]);
    checked(run.step(&encoder, &mut model, input, || 13));
    let bytes = checked(fs::read(fixture.0.join("children")));
    assert_eq!(
        checked(run.check_split_projection(
            &child.partition,
            source.spec.definition.native.model_digest,
            source.spec.definition.native.width,
            &child.indices,
        )),
        original,
    );
    assert_eq!(model.0, 1);
    assert_eq!(checked(fs::read(fixture.0.join("children"))), bytes);
}
