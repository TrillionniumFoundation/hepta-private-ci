//! Existing CellHead SUM-ridge and the original integer evaluation kernel.
use super::schema::FitCost;
use super::schema::Q;
use super::schema::Result;
use super::transport;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}
fn features(head: &CellHeadV1, episode_id: &str, values: [i64; 4]) -> Result<SharedFeatureBatchV1> {
    let mut owner = SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), Identity)?;
    let values = values.to_vec();
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(format!("sparse-row-{}", &episode_id[..16]))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}
fn identity(task: &str, pair: [u8; 2], code: u8, query: i8) -> Result<(StableId, Digest32)> {
    if ![-1, 1].contains(&query) {
        return Err("query branch".into());
    }
    let cell = StableId::new(format!(
        "sparse-{task}-{code}-{}-{}-{query}",
        pair[0], pair[1]
    ))?;
    let mut domain = transport::profile(pair, code)?.as_array().to_vec();
    domain.extend_from_slice(b"/receiver4-query-head-v1/");
    domain.push(query as u8);
    Ok((cell, Digest32::of_bytes(&domain)))
}
pub fn fit(
    task: &str,
    pair: [u8; 2],
    code: u8,
    query: i8,
    rows: &[(String, [i64; 4], i64)],
    source_digest: Digest32,
) -> Result<(Vec<u8>, FitCost)> {
    let (cell, encoder) = identity(task, pair, code, query)?;
    let generation = Generation::new(/*value*/ 1)?;
    let weights = vec![0; 12];
    let bias = vec![0, 0, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 4, /*action_width*/ 1, &weights,
        &bias, /*abstain_threshold_q24*/ Q,
    );
    let parent = CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 4, /*action_width*/ 1,
        weights, bias, /*abstain_threshold_q24*/ Q,
    )?;
    let samples = rows
        .iter()
        .map(|(id, values, target)| -> Result<_> {
            Ok(CellHeadFitSampleV1 {
                row_id: id.parse()?,
                source_digest,
                features: features(&parent, id, *values)?,
                targets_q24: vec![*target, *target],
            })
        })
        .collect::<Result<Vec<_>>>()?;
    let plan = CellHeadRidgePlanV1 {
        ridge: 0.01,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 1_000_000,
    };
    let fitted = fit_cell_head_ridge(&parent, &plan, &samples)?;
    let receipt = fitted.receipt();
    let child = fitted.artifact().head();
    if receipt.authority != AuthorityPosture::DENY_ALL
        || child.weights_q24()[8..] != parent.weights_q24()[8..]
        || child.bias_q24()[2] != parent.bias_q24()[2]
        || child.abstain_threshold_q24() != parent.abstain_threshold_q24()
    {
        return Err("native fit changed frozen uncertainty or authority".into());
    }
    let cost = FitCost {
        training_rows: receipt.training_rows,
        training_digest: receipt.training_digest.to_string(),
        plan_digest: receipt.plan_digest.to_string(),
        head_digest: receipt.candidate_head_digest.to_string(),
        payload_bytes_bound: receipt.solver_payload_bytes_bound,
        multiply_adds: receipt.solver_multiply_adds,
        condition_estimate: receipt.condition_estimate,
        maximum_relative_residual: receipt.maximum_relative_residual,
        fit_elapsed_nanos: receipt.fit_elapsed_nanos,
        solver_elapsed_nanos: receipt.solver_elapsed_nanos,
        authority_deny_all: true,
    };
    Ok((fitted.artifact().to_bytes()?, cost))
}
pub fn decode(bytes: &[u8], task: &str, pair: [u8; 2], code: u8, query: i8) -> Result<CellHeadV1> {
    let head = CellHeadArtifactV1::from_bytes(bytes)?.into_head();
    let (cell, encoder) = identity(task, pair, code, query)?;
    if head.cell_id() != &cell
        || head.encoder_digest() != encoder
        || head.generation().get() != 2
        || head.input_width() != 4
        || head.action_width() != 1
        || head.weights_q24()[8..] != [0; 4]
        || head.bias_q24()[2] != Q / 2
        || head.abstain_threshold_q24() != Q
    {
        return Err("frozen native head shape".into());
    }
    Ok(head)
}
pub fn predict(head: &CellHeadV1, episode_id: &str, values: [i64; 4]) -> Result<i64> {
    let observed = head.evaluate(&features(head, episode_id, values)?)?;
    if observed.uncertainty_q24 != Q / 2
        || observed.abstain
        || observed.action_logits_q24[0] != observed.value_q24
    {
        return Err("native prediction channel/frozen uncertainty".into());
    }
    Ok(observed.value_q24)
}
