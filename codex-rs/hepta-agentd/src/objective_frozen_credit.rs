//! Signed owner declarations enter only the frozen, no-authority product path.
use codex_hepta_agent_protocol::frozen_credit::FrozenCreditBatchV1;
use codex_hepta_agent_protocol::frozen_credit::FrozenCreditPreviewV1;
use codex_hepta_agent_protocol::frozen_credit::FrozenCreditSplit;
use codex_hepta_neuron::EligibilityTraceSampleV1;
use codex_hepta_neuron::ParameterGroupMapV1;
use codex_hepta_neuron::PlasticityTrustRegionV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_neuron::TemporalCreditArmV1;
use codex_hepta_neuron::TemporalCreditContractV1;
use codex_hepta_neuron::TemporalEligibilityActionV1;
use codex_hepta_neuron::TemporalFeedbackV1;
use codex_hepta_neuron::TemporalSplitV1;
use codex_hepta_neuron::accumulate_frozen_temporal_credit_q24;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::str::FromStr;

const Q: i64 = 1 << 24;

fn digest(text: &str) -> Result<Digest32, String> {
    let value = Digest32::from_str(text).map_err(|error| error.to_string())?;
    if value.is_zero() {
        return Err("empty observation receipt digest".to_string());
    }
    Ok(value)
}

pub(crate) fn propose(
    batch: &FrozenCreditBatchV1,
    owner_scope: Digest32,
    objective: Digest32,
    model: Digest32,
    signed_body: Digest32,
    generation: u64,
) -> Result<FrozenCreditPreviewV1, String> {
    let count = usize::from(batch.global_training_count);
    if batch.rows.is_empty() || batch.rows.len() > 64 || batch.rows.len() > count || count > 1024 {
        return Err("invalid local or global training count".to_string());
    }
    let normalization = Digest32::of_bytes(b"hepta:signed-square-root-two-direction:v1");
    let config = SparseConfig {
        model_digest: model,
        normalization_digest: normalization,
        generation: Generation::new(generation).map_err(|error| error.to_string())?,
        width: 5,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 5,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q,
        eligibility_decay_q24: 0,
    };
    let mut actions = Vec::with_capacity(batch.rows.len());
    let mut feedback = Vec::with_capacity(batch.rows.len());
    for row in &batch.rows {
        let probabilities = row.probability_q24;
        if row.observed_group > 2
            || probabilities.iter().any(|p| !(0..=Q).contains(p))
            || probabilities[0] + probabilities[1] > Q
        {
            return Err("invalid label or group probabilities".to_string());
        }
        if row
            .signed_drive_q24
            .iter()
            .any(|drive| !(-2 * Q..=2 * Q).contains(drive))
        {
            return Err("signed drive outside bounded cell profile".to_string());
        }
        let source = digest(&row.source_receipt_digest)?;
        let effect = digest(&row.feedback_receipt_digest)?;
        let id = StableId::new(&row.action_id).map_err(|error| error.to_string())?;
        let split = match row.split {
            FrozenCreditSplit::Training => TemporalSplitV1::Training,
            FrozenCreditSplit::FrozenEvaluation => TemporalSplitV1::FrozenEvaluation,
        };
        let mut eligibility = Vec::with_capacity(2);
        let mut checkpoints = [0; 64];
        for (index, &value) in row.signed_drive_q24.iter().enumerate() {
            let mut drive = vec![0; 5];
            drive[usize::from(value < 0)] = value.abs();
            let tick = SparseTick {
                scope_digest: owner_scope,
                objective_digest: objective,
                ndu_digest: normalization,
                body_digest: signed_body,
                input_digest: source,
                sequence: 1,
                monotonic_micros: 1,
                drive_q24: drive,
                prediction_q24: vec![0; 5],
            };
            let (cell, signal) =
                sparse_tick(&config, &tick, None).map_err(|error| error.to_string())?;
            if signal.authority != AuthorityPosture::DENY_ALL {
                return Err("unexpected cell authority".to_string());
            }
            let trace = EligibilityTraceSampleV1::from_checkpoint(&cell);
            eligibility.push(trace.eligibility_q24()[0] - trace.eligibility_q24()[1]);
            checkpoints[32 * index..32 * (index + 1)]
                .copy_from_slice(trace.checkpoint_digest().as_array());
        }
        let checkpoint = Digest32::of_bytes(&checkpoints);
        actions.push(TemporalEligibilityActionV1 {
            action_id: id.clone(),
            owner_scope_digest: owner_scope,
            model_digest: model,
            source_receipt_digest: source,
            action_checkpoint_digest: checkpoint,
            generation,
            sequence: row.action_sequence,
            split,
            eligibility_q24: eligibility,
        });
        let modulator_q24 = (0..2)
            .map(|i| i64::from(usize::from(row.observed_group) == i + 1) * Q - probabilities[i])
            .collect();
        feedback.push(TemporalFeedbackV1 {
            action_id: id,
            owner_scope_digest: owner_scope,
            model_digest: model,
            source_receipt_digest: source,
            action_checkpoint_digest: checkpoint,
            feedback_receipt_digest: effect,
            generation,
            available_sequence: row.feedback_sequence,
            split,
            modulator_q24,
        });
    }
    let groups: Vec<_> = ["direction.1", "direction.2"]
        .into_iter()
        .enumerate()
        .map(|(i, name)| {
            let mut projection = vec![0; 2];
            projection[i] = Q;
            Ok::<_, String>(ParameterGroupMapV1 {
                group_id: StableId::new(name).map_err(|error| error.to_string())?,
                eligibility_projection_q24: projection.clone(),
                modulator_projection_q24: projection,
            })
        })
        .collect::<Result<_, _>>()?;
    let denominator = 2 * i64::from(batch.global_training_count);
    let contract = TemporalCreditContractV1 {
        owner_scope_digest: owner_scope,
        model_digest: model,
        generation,
        cutoff_sequence: batch.cutoff_sequence,
        maximum_feedback_lag: 1,
        decay_q24: Q,
        trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: (Q + denominator / 2) / denominator,
            maximum_group_delta_q24: 4 * Q,
            maximum_global_l1_q24: 4 * Q,
        },
    };
    let receipt = accumulate_frozen_temporal_credit_q24(
        &actions,
        &feedback,
        &groups,
        contract,
        TemporalCreditArmV1::Routed,
    )
    .map_err(|error| error.to_string())?;
    if receipt.authority != AuthorityPosture::DENY_ALL
        || receipt.group_deltas.len() != 2
        || receipt.matched_feedback_count as usize != batch.rows.len()
    {
        return Err("unexpected credit authority, shape, or unmatched observation".to_string());
    }
    Ok(FrozenCreditPreviewV1 {
        signed_body_digest: signed_body.to_string(),
        causal_training_digest: receipt.causal_training_digest.to_string(),
        delta_q24: [
            receipt.group_deltas[0].delta_q24,
            receipt.group_deltas[1].delta_q24,
        ],
        matched_feedback_count: receipt.matched_feedback_count,
    })
}

#[cfg(test)]
#[path = "objective_frozen_credit_tests.rs"]
mod tests;
