//! Pair descendants execute through the existing population owner, not a second
//! journal or a fabricated inference receipt for inherited state.
use super::*;
use pretty_assertions::assert_eq;

type Run = CellPopulationRunV1<FileAnchorWitnessStore, Kernel>;
const VALUE: &[u8] = include_bytes!("../fixtures/phase_pair_gate_value_v1.json");

#[path = "cell_population_pair_clone_rejection_tests.rs"]
mod rejection;

fn parent_run(fixture: &Fixture, source: &Spec) -> Run {
    checked(Run::open_with_kernel(
        fixture.file(JOURNAL),
        fixture.witness(),
        vec![source.clone()],
        /*max_records*/ 64,
    ))
}

fn head(spec: &Spec) -> PhasePairGateValueHeadV1 {
    checked(PhasePairGateValueHeadV1::parse_numeric(
        VALUE,
        spec.definition.native.kernel(),
    ))
}

#[test]
fn phase_pair_population_clone_advances_branches_reads_value_and_reopens_exactly() {
    let fixture = Fixture::new();
    let children_fixture = Fixture::new();
    let source = source_spec();
    let mut parent = parent_run(&fixture, &source);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let input = request("population-source", START, [1, 2], Goal::Slow);
    let receipt = checked(parent.step(
        &CellRoleEncoderV1(&encoder),
        &mut transport,
        input.clone(),
        || START,
    ));
    let original = checked(parent.snapshot(&source.scope));
    let state = original
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    let parent_value =
        checked(parent.current_phase_pair_value(&input, &head(&source), d("pair-clock"), START));
    let targets = vec![
        child(&source, "population-left", state.digest()),
        child(&source, "population-right", state.digest()),
    ];
    let genesis = checked(parent.prepare_phase_pair_clone_genesis(
        &source.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
        id("population-clone"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    let mut children = checked(Run::open_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let lineage = checked(children.phase_pair_clone_genesis_receipt());
    let versions = children.version_vector().to_vec();
    let initial = targets
        .iter()
        .map(|spec| checked(children.snapshot(&spec.scope)))
        .collect::<Vec<_>>();
    assert_eq!(lineage.source_checkpoint_digest, state.digest());
    for (index, spec) in targets.iter().enumerate() {
        let inherited = initial[index]
            .checkpoint
            .as_ref()
            .unwrap_or_else(|| panic!("missing child"));
        assert_eq!(inherited.probability_bits(), state.probability_bits());
        assert_eq!(inherited.program_state_bits(), state.program_state_bits());
        assert_eq!(
            (inherited.sequence(), inherited.monotonic_micros()),
            (state.sequence(), START)
        );
        let invented = branch_request(spec, "population-source", START, [1, 2], Goal::Slow);
        assert!(
            children
                .current_phase_pair_value(&invented, &head(spec), d("pair-clock"), START)
                .is_err()
        );
    }
    let time = START + 100_000;
    let inputs = [
        branch_request(&targets[0], "left-next", time, [2, 2], Goal::Keep),
        branch_request(&targets[1], "right-next", time, [0, 0], Goal::Keep),
    ];
    let mut receipts = Vec::new();
    let mut advice = Vec::new();
    for index in 0..2 {
        receipts.push(checked(children.step(
            &CellRoleEncoderV1(&encoder),
            &mut transport,
            inputs[index].clone(),
            || time,
        )));
        advice.push(checked(children.current_phase_pair_value(
            &inputs[index],
            &head(&targets[index]),
            d("pair-clock"),
            time,
        )));
        assert_eq!(receipts[index].authority, AuthorityPosture::DENY_ALL);
        if index == 0 {
            assert_eq!(checked(children.snapshot(&targets[1].scope)), initial[1]);
        }
    }
    assert_eq!(
        (advice[0].choice, advice[1].choice),
        (PhasePairGateChoiceV1::Act, PhasePairGateChoiceV1::Abstain)
    );
    assert_eq!(checked(parent.snapshot(&source.scope)), original);
    checked(parent.revalidate_current_phase_pair_value(
        &input,
        &head(&source),
        &parent_value,
        d("pair-clock"),
        START,
    ));
    let next_parent = request("parent-next", time, [2, 0], Goal::Keep);
    checked(parent.step(
        &CellRoleEncoderV1(&encoder),
        &mut transport,
        next_parent.clone(),
        || time,
    ));
    assert!(
        parent
            .revalidate_current_phase_pair_value(
                &input,
                &head(&source),
                &parent_value,
                d("pair-clock"),
                START,
            )
            .is_err()
    );
    checked(parent.current_phase_pair_value(&next_parent, &head(&source), d("pair-clock"), time));
    let saved = targets
        .iter()
        .map(|spec| checked(children.snapshot(&spec.scope)))
        .collect::<Vec<_>>();
    let before = retained(&children_fixture);
    let contacts = (encoder.0.get(), transport.calls);
    drop(children);
    let mut children = checked(Run::reopen_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        source,
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(children.version_vector(), versions.as_slice());
    assert_eq!(
        checked(children.phase_pair_clone_genesis_receipt()),
        lineage
    );
    for index in 0..2 {
        assert_eq!(
            checked(children.snapshot(&targets[index].scope)),
            saved[index]
        );
        checked(children.revalidate_current_phase_pair_value(
            &inputs[index],
            &head(&targets[index]),
            &advice[index],
            d("pair-clock"),
            time,
        ));
        assert_eq!(
            checked(children.step(
                &CellRoleEncoderV1(&encoder),
                &mut transport,
                inputs[index].clone(),
                || time + 50
            )),
            receipts[index]
        );
    }
    assert_eq!(retained(&children_fixture), before);
    assert_eq!((encoder.0.get(), transport.calls), contacts);
    assert_eq!(contacts, (4, 4));
    save_evidence(
        "population-clone-value",
        &[("parent", &fixture), ("children", &children_fixture)],
        &format!(
            "lineage={lineage:?}\ninitial={initial:?}\nfinal={saved:?}\nadvice={advice:?}\ncontacts={contacts:?}\n"
        ),
    );
}
