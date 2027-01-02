//! Interaction with the separately frozen mechanical value-head artifact.
//! These observations grant no action or device-control authority.
use super::*;
use pretty_assertions::assert_eq;

const VALUE: &[u8] = include_bytes!("../fixtures/phase_pair_gate_value_v1.json");

#[test]
fn phase_pair_clone_value_rebinds_generation_and_tracks_independent_branches() {
    let fixture = Fixture::new();
    let children_fixture = Fixture::new();
    let source = source_spec();
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = open_parent(&fixture, &source);
    let source_receipt = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("source", START, [1, 2], Goal::Slow),
    );
    let saved_parent = checked(parent.snapshot(&source.scope));
    let p = saved_parent
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    let parent_config = source.definition.native.kernel();
    let parent_head = checked(PhasePairGateValueHeadV1::parse_numeric(
        VALUE,
        parent_config,
    ));
    let parent_advice =
        checked(parent_head.advise(p, parent_config.clock_epoch(), p.monotonic_micros()));
    let targets = vec![
        child(&source, "left", p.digest()),
        child(&source, "right", p.digest()),
    ];
    let genesis = checked(parent.prepare_phase_pair_clone_genesis(
        &source.scope,
        &source_receipt.operation_id,
        source_receipt.semantic_request_digest,
        id("clone-value"),
        targets.clone(),
    ));
    let mut owner = checked(Journal::open_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let initial = targets
        .iter()
        .map(|target| checked(owner.snapshot(&target.scope)))
        .collect::<Vec<_>>();
    let heads = targets
        .iter()
        .map(|target| {
            checked(PhasePairGateValueHeadV1::parse_numeric(
                VALUE,
                target.definition.native.kernel(),
            ))
        })
        .collect::<Vec<_>>();
    let mut inherited = Vec::new();
    for (index, target) in targets.iter().enumerate() {
        let state = initial[index]
            .checkpoint
            .as_ref()
            .unwrap_or_else(|| panic!("missing child"));
        let clock = target.definition.native.kernel().clock_epoch();
        assert!(
            parent_head
                .advise(state, clock, state.monotonic_micros())
                .is_err()
        );
        let advice = checked(heads[index].advise(state, clock, state.monotonic_micros()));
        assert_eq!(
            (
                advice.artifact_digest,
                advice.expected_net_value_bits,
                advice.choice
            ),
            (
                parent_advice.artifact_digest,
                parent_advice.expected_net_value_bits,
                parent_advice.choice
            )
        );
        assert_ne!(advice.head_digest, parent_advice.head_digest);
        assert_ne!(advice.config_digest, parent_advice.config_digest);
        assert_ne!(advice.checkpoint_digest, parent_advice.checkpoint_digest);
        // Inheritance keeps the original observation time; it cannot be retimed.
        assert!(
            heads[index]
                .advise(state, clock, state.monotonic_micros() + 1)
                .is_err()
        );
        checked(heads[index].revalidate(&advice, state, clock, state.monotonic_micros()));
        inherited.push(advice);
    }
    // Equal sibling numeric configs share the head identity; their distinct
    // checkpoints still prevent one branch's advice from validating on another.
    assert_eq!(inherited[0].head_digest, inherited[1].head_digest);
    let right_initial = initial[1]
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing right"));
    assert!(
        heads[1]
            .revalidate(
                &inherited[0],
                right_initial,
                targets[1].definition.native.kernel().clock_epoch(),
                right_initial.monotonic_micros()
            )
            .is_err()
    );
    assert_eq!((encoder.0.get(), transport.calls), (1, 1));
    let time = START + 100_000;
    commit(
        &mut owner,
        &targets[0],
        &encoder,
        &mut transport,
        branch_request(&targets[0], "left-observation", time, [2, 2], Goal::Keep),
    );
    assert_eq!(checked(owner.snapshot(&targets[1].scope)), initial[1]);
    let left_saved = checked(owner.snapshot(&targets[0].scope));
    commit(
        &mut owner,
        &targets[1],
        &encoder,
        &mut transport,
        branch_request(&targets[1], "right-observation", time, [0, 0], Goal::Keep),
    );
    assert_eq!(checked(owner.snapshot(&targets[0].scope)), left_saved);
    let saved = targets
        .iter()
        .map(|target| checked(owner.snapshot(&target.scope)))
        .collect::<Vec<_>>();
    let mut advanced = Vec::new();
    for (index, target) in targets.iter().enumerate() {
        let state = saved[index]
            .checkpoint
            .as_ref()
            .unwrap_or_else(|| panic!("missing advanced child"));
        let clock = target.definition.native.kernel().clock_epoch();
        assert_eq!(state.program_state_bits(), &[1]);
        assert!(
            heads[index]
                .revalidate(&inherited[index], state, clock, time)
                .is_err()
        );
        let advice = checked(heads[index].advise(state, clock, time));
        checked(heads[index].revalidate(&advice, state, clock, time));
        advanced.push(advice);
    }
    assert_ne!(
        advanced[0].expected_net_value_bits,
        advanced[1].expected_net_value_bits
    );
    assert_eq!(
        (advanced[0].choice, advanced[1].choice),
        (PhasePairGateChoiceV1::Act, PhasePairGateChoiceV1::Abstain)
    );
    assert_eq!(checked(parent.snapshot(&source.scope)), saved_parent);
    assert_eq!((encoder.0.get(), transport.calls), (3, 3));
    save_evidence(
        "clone-value-interaction",
        &[("source", &fixture), ("children", &children_fixture)],
        &format!(
            "parent={parent_advice:?}\ninherited={inherited:?}\nadvanced={advanced:?}\ninitial={initial:?}\nfinal={saved:?}\ntransport_calls=3\n"
        ),
    );
}
