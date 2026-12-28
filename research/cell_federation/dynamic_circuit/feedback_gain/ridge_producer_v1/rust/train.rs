//! Exactly one actual observation and one fresh proposal; no manual candidate.
use codex_hepta_neuron::MemoryCellEditConstraintV1;
use codex_hepta_neuron::MemoryCellEditGoalV1;
use codex_hepta_neuron::MemoryCellEditRequestV1;
use codex_hepta_neuron::MemoryCellRidgeEpochV1;
use codex_hepta_neuron::MemoryCellRidgeMutationV1;
use codex_hepta_neuron::MemoryCellRidgeObservationV1;
use codex_hepta_neuron::MemoryCellRidgeProposalRequestV1;
use codex_hepta_neuron::MemoryCellRidgeProposalV1;
use codex_hepta_neuron::MemoryCellRidgeStateV1;
use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

use crate::candidate;
use crate::encode;
use crate::journal::Api;
use crate::journal::Journal;
use crate::source;
use crate::wire::digest;
use crate::wire::Request;
use crate::wire::PROFILE;
use crate::wire::Q;
use crate::wire::S;

pub fn run(request: &Request, journal: &mut Journal) -> Result<Value, String> {
    let loaded = source::load(request, journal)?;
    let observed = source::predict_then_present(&loaded, request, journal)?;
    let epoch = MemoryCellRidgeEpochV1 {
        epoch: digest(&request.epoch_id)?,
        encoder: digest(&request.source.selected.encoder_digest)?,
        preprocessor: digest(&request.source.selected.preprocessor_digest)?,
        target_projection: digest(&request.target_projection_digest)?,
        objective: digest(&request.objective_digest)?,
        source_scope: digest(&request.candidate_source_recipe)?,
        lambda_raw: Q as u64,
        identity_capacity: 1,
    };
    let epoch_input = json!({"anchor_digest": loaded.artifact.digest().to_string(),
        "epoch": request.epoch_id, "encoder": request.source.selected.encoder_digest,
        "preprocessor": request.source.selected.preprocessor_digest,
        "target_projection": request.target_projection_digest,
        "objective": request.objective_digest, "source_scope": request.candidate_source_recipe,
        "lambda_raw": Q, "identity_capacity": 1});
    let (_, state) = journal.call(
        Api::RidgeNew,
        epoch_input,
        || MemoryCellRidgeStateV1::new(&loaded.artifact, epoch),
        |_| json!({"state_created": true}),
    )?;
    let mut state = state.map_err(|error| format!("ridge_state_new:{error}"))?;
    let before = state.snapshot();
    journal.record(
        "state_snapshot",
        json!({"phase": "before_observation",
        "snapshot": encode::snapshot(&before)}),
    )?;
    let observation = MemoryCellRidgeObservationV1 {
        identity: digest(&request.observation_id)?,
        source_binding: observed.source_binding,
        input_q12: loaded.query.clone(),
        target_logits_q24: observed.targets.clone(),
        weight: 1,
    };
    let observation_input = json!({
        "expected_epoch": before.epoch_binding.to_string(), "expected_revision": before.revision,
        "identity": request.observation_id, "source_binding": observed.source_binding.to_string(),
        "input_q12": loaded.query, "target_logits_q24": observed.targets, "weight": 1});
    let (_, mutation) = journal.call(
        Api::RidgeObserve,
        observation_input,
        || state.observe(before.epoch_binding, before.revision, observation),
        |value| json!({"mutation": format!("{value:?}")}),
    )?;
    let mutation = mutation.map_err(|error| format!("ridge_observe:{error}"))?;
    if mutation != MemoryCellRidgeMutationV1::Applied {
        return Err("fresh_observation_was_not_applied".to_owned());
    }
    let after = state.snapshot();
    journal.record(
        "state_snapshot",
        json!({"phase": "after_observation",
        "snapshot": encode::snapshot(&after)}),
    )?;
    if before.revision != 0
        || after.revision != 1
        || before.active_identities != 0
        || after.active_identities != 1
        || after.lifetime_identities != 1
        || after.epoch_binding != before.epoch_binding
    {
        return Err("actual_ridge_state_lifecycle".to_owned());
    }
    let proposal_request = MemoryCellRidgeProposalRequestV1 {
        expected_epoch: after.epoch_binding,
        expected_revision: after.revision,
        expected_active_digest: loaded.artifact.digest(),
        active_generation: request.source.selected.generation,
        minimum_objective_improvement: i128::from(24 * Q),
        hard_guards: MemoryCellEditRequestV1 {
            encoder_digest: digest(&request.source.selected.encoder_digest)?,
            objective_digest: digest(&request.objective_digest)?,
            constraints: vec![MemoryCellEditConstraintV1 {
                input_q12: loaded.query.clone(),
                goal: MemoryCellEditGoalV1::ReplaceLogitsQ24(observed.targets.clone()),
            }],
            maximum_delta_l2: 3.0 / S as f64,
            maximum_raw_logit_delta_q24: 4 * S,
            maximum_constraint_residual_q24: 2 * S,
        },
    };
    let proposal_input = json!({
        "expected_epoch": after.epoch_binding.to_string(), "expected_revision": after.revision,
        "expected_active_digest": loaded.artifact.digest().to_string(),
        "active_generation": request.source.selected.generation,
        "input_q12": loaded.query, "goal": "replace_logits_q24",
        "target_logits_q24": observed.targets, "limits": encode::limits()});
    let (_, proposal) = journal.call(
        Api::RidgePropose,
        proposal_input,
        || state.propose(&loaded.artifact, &proposal_request),
        |value| match value {
            MemoryCellRidgeProposalV1::NoUpdate(receipt) => {
                json!({"kind": "no_update", "receipt": encode::receipt(receipt)})
            }
            MemoryCellRidgeProposalV1::Candidate { artifact, receipt } => {
                json!({"kind": "candidate", "artifact_bytes": artifact.len(),
                    "artifact_sha256": Digest32::of_bytes(artifact).to_string(),
                    "receipt": encode::receipt(receipt)})
            }
        },
    )?;
    let mut outcome = match proposal {
        Err(error) => {
            json!({"status": "refused", "phase": "ridge_propose", "reason": error.to_string(),
            "owner_adoption_authorized": false, "source_use_authority_granted": false})
        }
        Ok(MemoryCellRidgeProposalV1::NoUpdate(receipt)) => {
            json!({"status": "no_update", "proposal_receipt": encode::receipt(&receipt),
                "owner_adoption_authorized": false, "source_use_authority_granted": false})
        }
        Ok(MemoryCellRidgeProposalV1::Candidate { artifact, receipt }) => {
            candidate::publish(&artifact, &receipt, request, journal)?
        }
    };
    let object = outcome.as_object_mut().ok_or("outcome_object")?;
    object.insert("prelabel_prediction".to_owned(), observed.prediction);
    object.insert(
        "source_binding".to_owned(),
        json!(observed.source_binding.to_string()),
    );
    object.insert(
        "state_after_observation".to_owned(),
        encode::snapshot(&after),
    );
    object.insert("limits".to_owned(), encode::limits());
    object.insert(
        "profile_sha256".to_owned(),
        json!(Digest32::of_bytes(PROFILE).to_string()),
    );
    object.insert("ordinary_execute_runtime_receipt".to_owned(), Value::Null);
    Ok(outcome)
}
