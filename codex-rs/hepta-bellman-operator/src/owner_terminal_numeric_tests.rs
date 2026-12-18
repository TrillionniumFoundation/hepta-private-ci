//! The output is a signed-ledger fixture observation, not production data.
use super::*;
use std::fmt::Write as _;

fn hex_bytes(value: &[u8]) -> String {
    let mut result = String::with_capacity(2 * value.len());
    for byte in value {
        write!(result, "{byte:02x}").unwrap();
    }
    result
}

fn hex_id(value: &StableId) -> String {
    hex_bytes(value.as_str().as_bytes())
}

fn pairs_json(pairs: &[OwnerTerminalPairV1]) -> String {
    pairs.iter().map(|pair| format!(
        "{{\"episode_id_hex\":\"{}\",\"decision_record_id_hex\":\"{}\",\"decision_event_digest\":\"{}\",\"outcome_record_id_hex\":\"{}\",\"outcome_event_digest\":\"{}\"}}",
        hex_id(&pair.episode_id), hex_id(&pair.decision_record_id), pair.decision_event_digest,
        hex_id(&pair.outcome_record_id), pair.outcome_event_digest,
    )).collect::<Vec<_>>().join(",")
}

fn emit_numeric_case(
    candidate: &FrozenOwnerTerminalJointV1,
    observation: &crate::OwnerTerminalNumericObservationV1,
) {
    let point = observation.point();
    let estimate = &point.estimate;
    let source = &estimate.source;
    let plan = &candidate.frozen.plan;
    let atoms = source.atoms.iter().map(|atom| {
        let sources = atom.sources.iter().map(|row| format!(
            "{{\"sample_id_hex\":\"{}\",\"evidence_digest\":\"{}\"}}",
            hex_id(&row.sample_id), row.evidence_digest,
        )).collect::<Vec<_>>().join(",");
        format!("{{\"next_state_id_hex\":\"{}\",\"reward_q32_raw\":{},\"count\":{},\"probability_q32_raw\":{},\"sources\":[{}]}}",
            hex_id(&atom.next_state_id), atom.outcome.raw(), atom.count, atom.probability.raw(), sources)
    }).collect::<Vec<_>>().join(",");
    let weights = estimate
        .tilted_weights_f64
        .iter()
        .map(|value| format!("\"{:016x}\"", value.to_bits()))
        .collect::<Vec<_>>()
        .join(",");
    let declaration = format!(
        "{{\"artifact_id_hex\":\"{}\",\"producer_id_hex\":\"{}\",\"generation\":{},\"objective_digest\":\"{}\",\"dataset_digest\":\"{}\",\"sensor_core_digest\":\"{}\",\"training_profile_digest\":\"{}\",\"minimum_samples_per_cell\":{},\"frozen_at\":{},\"fitted_at\":{},\"state_id_hex\":\"{}\",\"terminal_boundary_id_hex\":\"{}\"}}",
        hex_id(&plan.artifact_id),
        hex_id(&plan.producer_id),
        plan.generation.get(),
        plan.objective_digest,
        plan.dataset_digest,
        plan.sensor_core_digest,
        plan.training_profile_digest,
        plan.minimum_samples_per_cell,
        candidate.frozen.frozen_at,
        candidate.fitted_at,
        hex_id(&candidate.state_id),
        hex_id(&candidate.terminal_boundary_id),
    );
    let source_json = format!(
        "{{\"model_id_hex\":\"{}\",\"dataset_digest\":\"{}\",\"model_digest\":\"{}\",\"state_id_hex\":\"{}\",\"action_id_hex\":\"{}\",\"sample_count\":{},\"estimate_digest\":\"{}\",\"synthetic\":{},\"authority_grants_any\":{},\"atoms\":[{}]}}",
        hex_id(&source.model_id),
        source.dataset_digest,
        source.model_digest,
        hex_id(&source.state_id),
        hex_id(&source.action_id),
        source.sample_count,
        source.estimate_digest,
        source.synthetic,
        source.authority.grants_any(),
        atoms,
    );
    let estimate_json = format!(
        "{{\"scheme\":\"{}\",\"target_id_hex\":\"{}\",\"target_digest\":\"{}\",\"contract_digest\":\"{}\",\"eta_f64_bits\":\"{:016x}\",\"value_f64_bits\":\"{:016x}\",\"tilted_weights_f64_bits\":[{}],\"weight_sum_f64_bits\":\"{:016x}\",\"output_digest\":\"{}\",\"numerical_error_bound\":null,\"population_error_bound\":null,\"authority_grants_any\":{}}}",
        estimate.scheme,
        hex_id(&estimate.target_id),
        estimate.target_digest,
        estimate.contract_digest,
        estimate.eta.to_bits(),
        estimate.value_f64.to_bits(),
        weights,
        estimate.weight_sum_f64.to_bits(),
        estimate.output_digest,
        estimate.authority.grants_any(),
    );
    println!(
        "HEPTA_OWNER_NUMERIC_V1 {{\"schema\":\"owner-terminal-rust-numeric-observation-v1\",\"fixture_only\":true,\"input_json_hex\":\"{}\",\"input_sha256\":\"{}\",\"observation_digest\":\"{}\",\"owner_scheme\":\"{}\",\"owner_binding_digest\":\"{}\",\"owner_output_digest\":\"{}\",\"evaluated_at\":{},\"terminal_boundary_id_hex\":\"{}\",\"owner_declaration\":{},\"all_source_pairs\":[{}],\"source_pairs\":[{}],\"estimate\":{},\"source\":{}}}",
        hex_bytes(observation.input_json().as_bytes()),
        observation.input_digest(),
        observation.observation_digest(),
        point.scheme,
        point.owner_binding_digest,
        point.output_digest,
        point.evaluated_at,
        hex_id(&point.terminal_boundary_id),
        declaration,
        pairs_json(&candidate.pairs),
        pairs_json(&point.source_pairs),
        estimate_json,
        source_json,
    );
}

#[test]
fn actual_owner_numeric_reference_binding_has_exact_counts_and_input_words() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    let one = FixedQ32::ONE.raw();
    for (name, action, raw) in [
        ("nr-low", "read", -one),
        ("nr-high-a", "read", one),
        ("nr-high-b", "read", one),
        ("ns-a", "abstain", 0),
        ("ns-b", "abstain", 0),
    ] {
        collect(&mut owner, name, action, raw);
    }
    let frozen = freeze(&owner, "numeric-binding-dataset", /*minimum*/ 2);
    let before = owner.snapshot().unwrap();
    for eta in [1.0 / 1024.0, 0.7, 16.0] {
        let candidate = fit_terminal_joint_from_owner_v1(
            &owner,
            frozen.clone(),
            eta,
            /*now*/ 50,
            &control(),
        )
        .unwrap();
        for action in ["read", "abstain"] {
            let observation = candidate
                .observe_numeric_from_owner_v1(&owner, &id(action), /*now*/ 50, &control())
                .unwrap();
            let estimate = &observation.point().estimate;
            assert_eq!(estimate.eta.to_bits(), eta.to_bits());
            assert_eq!(
                estimate.source.sample_count,
                if action == "read" { 3 } else { 2 }
            );
            assert_eq!(
                observation.input_digest(),
                Digest32::of_bytes(observation.input_json().as_bytes())
            );
            assert_eq!(
                (
                    estimate.numerical_error_bound,
                    estimate.population_error_bound
                ),
                (None, None)
            );
            assert!(!estimate.authority.grants_any());
            assert!(!estimate.source.authority.grants_any());
            assert_eq!(owner.snapshot().unwrap(), before);
            emit_numeric_case(&candidate, &observation);
        }
    }
}

#[test]
fn numeric_observation_preserves_owner_correction_and_work_admission() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    collect(&mut owner, "bound-r", "read", FixedQ32::ONE.raw());
    collect(&mut owner, "bound-s", "abstain", /*raw*/ 0);
    let candidate = fit_terminal_joint_from_owner_v1(
        &owner,
        freeze(&owner, "numeric-gates", /*minimum*/ 1),
        /*eta*/ 1.0,
        /*now*/ 50,
        &control(),
    )
    .unwrap();
    let work = candidate
        .frozen
        .dataset
        .snapshot
        .source_record_digests
        .len()
        + 5 * candidate.frozen.plan.samples.len();
    let (too_small, _) = WorkControlV1::new(60_000, (work - 1) as u64).unwrap();
    assert!(matches!(
        candidate.observe_numeric_from_owner_v1(&owner, &id("read"), 50, &too_small),
        Err(OwnerTerminalJointError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    ));
    let (cancelled, cancellation) = WorkControlV1::new(60_000, work as u64).unwrap();
    cancellation.cancel();
    assert!(matches!(
        candidate.observe_numeric_from_owner_v1(&owner, &id("read"), 50, &cancelled),
        Err(OwnerTerminalJointError::WorkControl(
            WorkControlError::Cancelled
        ))
    ));
    append_outcome(
        &mut owner,
        observation("bound-corrected", "bound-r", 0, Some("bound-r.outcome")),
    );
    assert!(matches!(
        candidate.observe_numeric_from_owner_v1(&owner, &id("read"), 50, &control()),
        Err(OwnerTerminalJointError::Ledger(_))
    ));
}
