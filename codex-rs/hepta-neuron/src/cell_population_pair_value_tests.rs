//! Consumer integration through the real population journal and existing value
//! artifact. Fixture clocks/transports are not device or authority qualification.
use super::*;
use codex_hepta_types::CellRoleV1;
use pretty_assertions::assert_eq;

const VALUE: &[u8] = include_bytes!("../fixtures/phase_pair_gate_value_v1.json");
type Run = CellPopulationRunV1<FileAnchorWitnessStore, CellMixedKernelV1>;

#[path = "cell_population_pair_value_recovery_tests.rs"]
mod recovery;

fn open_run(fixture: &Fixture) -> Run {
    checked(Run::open_with_kernel(
        fixture.file(JOURNAL),
        fixture.witness(),
        table(),
        /*max_records*/ 64,
    ))
}

fn value_head() -> PhasePairGateValueHeadV1 {
    checked(PhasePairGateValueHeadV1::parse_numeric(
        VALUE,
        &pair().native,
    ))
}

#[test]
fn phase_pair_population_value_reads_original_commit_peer_progress_and_cold_reopen() {
    let fixture = Fixture::new();
    let mut run = open_run(&fixture);
    let encoder = MixedEncoder::new();
    let mut transport = MixedTransport::new();
    let head = value_head();
    let first = request("pair-first", START, [2, 2], Goal::Keep);
    assert_eq!(
        run.current_phase_pair_value(&first, &head, d("pair-clock"), START),
        Err(CellExecutionError::CommitConflict)
    );
    let receipt = checked(run.step(&encoder, &mut transport, first.clone(), || START));
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let advice = checked(run.current_phase_pair_value(&first, &head, d("pair-clock"), START));
    let saved = checked(run.snapshot(&first.scope));
    assert_eq!(
        advice,
        checked(head.advise(pair_state(&saved), d("pair-clock"), START))
    );
    assert_eq!(advice.checkpoint_digest, receipt.checkpoint_after);
    let before_reads = retained(&fixture);
    checked(run.revalidate_current_phase_pair_value(
        &first,
        &head,
        &advice,
        d("pair-clock"),
        START,
    ));
    assert_eq!(retained(&fixture), before_reads);

    let peer = peer_request("peer-first", START);
    checked(run.step(&encoder, &mut transport, peer.clone(), || START));
    assert_eq!(checked(run.snapshot(&first.scope)), saved);
    assert_eq!(
        checked(run.current_phase_pair_value(&first, &head, d("pair-clock"), START)),
        advice
    );
    assert_eq!(
        run.current_phase_pair_value(&peer, &head, d("pair-clock"), START),
        Err(CellExecutionError::IncompatibleBundle)
    );
    let before_reopen = retained(&fixture);
    let contacts = transport.contacts(&encoder);
    drop(run);
    let mut run = open_run(&fixture);
    assert_eq!(retained(&fixture), before_reopen);
    assert_eq!(
        checked(run.step(&encoder, &mut transport, first.clone(), || START + 80)),
        receipt
    );
    checked(run.revalidate_current_phase_pair_value(
        &first,
        &head,
        &advice,
        d("pair-clock"),
        START,
    ));
    assert_eq!(retained(&fixture), before_reopen);
    assert_eq!(transport.contacts(&encoder), contacts);
    assert_eq!(contacts, (1, 1, 1, 1, 0, 0));
    save_evidence(
        "population-value-reopen",
        &[("population", &fixture)],
        &format!("receipt={receipt:?}\nadvice={advice:?}\ncontacts={contacts:?}\n"),
    );
}

#[test]
fn phase_pair_population_value_role_mixed_contexts_reject_cross_partition_advice() {
    let fixture = Fixture::new();
    let scopes = [scope("run1"), {
        let mut value = scope("run1");
        value.cell_id = id("other-pair");
        value
    }];
    let table = scopes
        .iter()
        .map(|scope| {
            let mut definition = pair().into_mixed();
            definition.cell_id = scope.cell_id.clone();
            let (mut role, metrics) =
                super::super::super::roles::describe(&definition, CellRoleV1::Value);
            role.scope_digest = scope.digest();
            partition(
                checked(definition.bind_role(CellFamilyV1::Control, scope, role, metrics)),
                scope.clone(),
            )
        })
        .collect();
    let mut run = checked(CellPopulationRunV1::open_with_kernel(
        fixture.file(JOURNAL),
        fixture.witness(),
        table,
        /*max_records*/ 64,
    ));
    let encoder = MixedEncoder::new();
    let mut transport = MixedTransport::new();
    let head = value_head();
    let mut inputs = Vec::new();
    let mut observed = Vec::new();
    for scope in scopes {
        let mut input = request("same-operation-label", START, [2, 2], Goal::Keep);
        input.scope = scope;
        let receipt = checked(run.step(
            &CellRoleEncoderV1(&encoder),
            &mut transport,
            input.clone(),
            || START,
        ));
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(
            checked(run.role_for(&input.scope)),
            Some((CellFamilyV1::Control, CellRoleV1::Value))
        );
        observed.push(checked(run.current_phase_pair_value(
            &input,
            &head,
            d("pair-clock"),
            START,
        )));
        inputs.push(input);
    }
    assert_eq!(observed[0].head_digest, observed[1].head_digest);
    assert_eq!(
        observed[0].expected_net_value_bits,
        observed[1].expected_net_value_bits
    );
    assert_ne!(observed[0].checkpoint_digest, observed[1].checkpoint_digest);
    let retained_before = retained(&fixture);
    for index in 0..2 {
        checked(run.revalidate_current_phase_pair_value(
            &inputs[index],
            &head,
            &observed[index],
            d("pair-clock"),
            START,
        ));
        assert_eq!(
            run.revalidate_current_phase_pair_value(
                &inputs[index],
                &head,
                &observed[1 - index],
                d("pair-clock"),
                START,
            ),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    assert_eq!(retained(&fixture), retained_before);
    assert_eq!(transport.contacts(&encoder), (2, 0, 2, 0, 0, 0));
    save_evidence(
        "population-value-role-contexts",
        &[("population", &fixture)],
        &format!("inputs={inputs:?}\nadvice={observed:?}\n"),
    );
}
