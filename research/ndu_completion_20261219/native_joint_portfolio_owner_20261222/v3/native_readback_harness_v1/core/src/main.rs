#[path = "../../shared/wire.rs"]
mod wire;
use codex_hepta_bellman_operator::{
    FrozenJointEntropicTargetV1, JointEntropicError, WorldModelSampleV1,
    evaluate_joint_entropic, fit_joint_transition_model,
};
use codex_hepta_types::{Digest32, FixedQ32, StableId};
use wire::{Reader, Result, ensure};

fn run() -> Result<()> {
    let mut input = Reader::stdin("HEPTA_NATIVE_TARGET_READBACK_V1")?;
    let case = input.id()?;
    let producer = input.digest()?;
    let graph = input.digest()?;
    let target_id = input.id()?;
    let contract = input.digest()?;
    let eta_word = input.word()?;
    let eta = f64::from_bits(eta_word);
    let expected_digest = input.digest()?;
    let count: usize = input.number()?;
    ensure((1..=129).contains(&count), "ENTRY_LIMIT")?;
    let mut entries = Vec::with_capacity(count);
    for _ in 0..count { entries.push((input.id()?, f64::from_bits(input.word()?))); }
    input.end()?;
    // This is the actual public constructor from the pinned Native crate.
    let target = FrozenJointEntropicTargetV1::new(target_id.clone(), contract, eta, entries.clone())?;
    println!("BIND\t{case}\t{producer}\t{graph}");
    for (state, expected) in &entries {
        let actual = target.continuation_value(state).ok_or("ENTRY_MISSING")?;
        println!("ENTRY\t{state}\t{:016x}", actual.to_bits());
        ensure(actual.to_bits() == expected.to_bits(), "ENTRY_WORD_MISMATCH")?;
    }
    let terminal = StableId::new("mp1.terminal")?;
    ensure(target.continuation_value(&terminal).map(f64::to_bits) == Some(0), "TERMINAL_WORD")?;
    ensure(target.continuation_value(&StableId::new("readback.unbound")?).is_none(),
           "UNKNOWN_CONTINUATION_NOT_NONE")?;
    // One declared synthetic probe exposes the actual object's private digest
    // through a public estimate. It is not the graph law or an owner decision.
    let state = StableId::new("readback.probe.state")?;
    let action = StableId::new("readback.probe.action")?;
    let model = fit_joint_transition_model(
        StableId::new("readback.probe.model")?,
        Digest32::of_bytes(b"hepta.readback.probe.dataset.v1"),
        vec![WorldModelSampleV1 {
            sample_id: StableId::new("readback.probe.sample")?,
            state_id: state.clone(), action_id: action.clone(), next_state_id: terminal,
            outcome: FixedQ32::from_raw(0),
            evidence_digest: Digest32::of_bytes(b"hepta.readback.probe.evidence.v1"),
        }],
    )?;
    let estimate = evaluate_joint_entropic(&model, &state, &action, &target)?;
    println!("TARGET\t{}\t{}\t{:016x}\t{}", estimate.target_id, estimate.contract_digest,
             estimate.eta.to_bits(), estimate.target_digest);
    ensure(estimate.target_id == target_id && estimate.contract_digest == contract
           && estimate.eta.to_bits() == eta_word && estimate.target_digest == expected_digest,
           "ACTUAL_NATIVE_TARGET_BINDING_MISMATCH")?;
    ensure(estimate.source.sample_count == 1 && estimate.source.atoms.len() == 1
           && estimate.source.atoms[0].count == 1 && estimate.source.atoms[0].outcome.raw() == 0
           && estimate.source.atoms[0].next_state_id.as_str() == "mp1.terminal",
           "ACTUAL_PROBE_LAW_MISMATCH")?;
    println!("PROBE\t{}\t{:016x}\t{}\t{}", estimate.source.model_digest,
             estimate.value_f64.to_bits(), estimate.numerical_error_bound.is_none(),
             estimate.population_error_bound.is_none());
    ensure(estimate.numerical_error_bound.is_none() && estimate.population_error_bound.is_none(),
           "PINNED_NATIVE_ERROR_FIELDS_CHANGED")?;
    if case.as_str() == "v3_adaptive_original" {
        let mut reversed = entries.clone();
        reversed.reverse();
        let other = FrozenJointEntropicTargetV1::new(target_id.clone(), contract, eta, reversed)?;
        let other_estimate = evaluate_joint_entropic(&model, &state, &action, &other)?;
        ensure(other_estimate.target_digest == expected_digest, "REORDERED_DIGEST_MISMATCH")?;
        println!("CHECK\treversed_constructor_order\ttrue");
        let mut duplicated = entries.clone();
        duplicated.push(entries[0].clone());
        ensure(matches!(FrozenJointEntropicTargetV1::new(target_id.clone(), contract, eta, duplicated),
                        Err(JointEntropicError::DuplicateContinuation(_))), "DUPLICATE_NOT_REJECTED")?;
        println!("CHECK\tduplicate_entry_rejected\ttrue");
        ensure(matches!(FrozenJointEntropicTargetV1::new(target_id.clone(), contract, 0.0, entries.clone()),
                        Err(JointEntropicError::InvalidEta)), "ZERO_ETA_NOT_REJECTED")?;
        println!("CHECK\tzero_eta_rejected\ttrue");
        let mut nonfinite = entries.clone();
        nonfinite[0].1 = f64::NAN;
        ensure(matches!(FrozenJointEntropicTargetV1::new(target_id.clone(), contract, eta, nonfinite),
                        Err(JointEntropicError::NonfiniteContinuation)), "NONFINITE_NOT_REJECTED")?;
        println!("CHECK\tnonfinite_entry_rejected\ttrue");
        ensure(matches!(FrozenJointEntropicTargetV1::new(target_id, Digest32::ZERO, eta, entries),
                        Err(JointEntropicError::EmptyContractDigest)), "ZERO_CONTRACT_NOT_REJECTED")?;
        println!("CHECK\tzero_contract_rejected\ttrue");
    }
    println!("DONE\t{count}");
    Ok(())
}
fn main() { wire::main_result(run()); }
