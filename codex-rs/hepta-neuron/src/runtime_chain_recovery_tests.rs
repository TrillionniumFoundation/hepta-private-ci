use pretty_assertions::assert_eq;

use super::*;

#[test]
fn acknowledged_root_and_intermediate_damage_never_repairs_any_chain_file() {
    for mode in ["legacy", "bound"] {
        for damaged in ["journal", "segment-2"] {
            let fixture = Fixture::new();
            let witness = MemoryWitness::default();
            let native = native_config();
            let config = runtime_config(&native);
            let retained_binding = checked(crate::NeuronRuntimeBindingV2::new(
                native.clone(),
                config.clone(),
            ));
            let mut model = FakeModel::new();
            {
                let mut runtime = if mode == "legacy" {
                    checked(NeuronRuntime::bootstrap(
                        fixture.file(),
                        native.clone(),
                        scope(),
                        /*max_records*/ 1,
                        config.clone(),
                        witness.clone(),
                    ))
                } else {
                    checked(NeuronRuntime::bootstrap_bound_v2(
                        fixture.file(),
                        fixture.named_file("binding"),
                        scope(),
                        /*max_records*/ 1,
                        retained_binding.clone(),
                        witness.clone(),
                    ))
                };
                let first =
                    checked(runtime.tick(&mut model, input(/*sequence*/ 1, Digest32::ZERO)));
                checked(runtime.rollover(fixture.named_file("segment-2"), /*max_records*/ 1));
                let second = checked(runtime.tick(
                    &mut model,
                    input(/*sequence*/ 2, first.tick.checkpoint_after),
                ));
                checked(runtime.rollover(fixture.named_file("segment-3"), /*max_records*/ 1));
                checked(runtime.tick(
                    &mut model,
                    input(/*sequence*/ 3, second.tick.checkpoint_after),
                ));
            }
            let damaged_file = fixture.named_file(damaged);
            let length = checked(damaged_file.metadata()).len();
            checked(damaged_file.set_len(length - 1));
            checked(damaged_file.sync_all());
            let before = ["journal", "segment-2", "segment-3", "binding", "operations"]
                .into_iter()
                .filter(|name| fixture.0.join(name).exists())
                .map(|name| (name, checked(fs::read(fixture.0.join(name)))))
                .collect::<Vec<_>>();
            let recovered = match mode {
                "legacy" => NeuronRuntime::recover_chain_root(
                    fixture.file(),
                    native,
                    scope(),
                    /*max_records*/ 1,
                    config,
                    witness.clone(),
                ),
                "bound" => NeuronRuntime::recover_bound_chain_root_v2(
                    fixture.file(),
                    fixture.named_file("binding"),
                    scope(),
                    /*max_records*/ 1,
                    retained_binding,
                    witness.clone(),
                ),
                _ => unreachable!(),
            };
            if damaged == "journal" {
                assert_eq!(
                    recovered.err(),
                    Some(NeuronRuntimeError::Journal(
                        JournalError::AcknowledgedHistoryMissing
                    ))
                );
            } else {
                let mut runtime = checked(recovered);
                assert_eq!(
                    runtime.recover_next_segment(
                        fixture.named_file("segment-2"),
                        /*max_records*/ 1
                    ),
                    Err(NeuronRuntimeError::Journal(
                        JournalError::AcknowledgedHistoryMissing
                    ))
                );
            }
            for (name, bytes) in before {
                assert_eq!(
                    checked(fs::read(fixture.0.join(name))),
                    bytes,
                    "{mode} {damaged} {name}"
                );
            }
            assert_eq!(
                checked(witness.current()).expect("latest witness").sequence,
                3
            );
            assert_eq!(model.calls, 3);
        }
    }
}
