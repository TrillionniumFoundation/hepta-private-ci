//! Bounded, one-shot numerical worker. No account, lease, RPC or tool capability.
#![forbid(unsafe_code)]

use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use std::error::Error;
use std::io::Read;

const Q: i64 = 1 << 24;
const QQ: i128 = 1 << 48;
type Counts = [[u64; 2]; 5];
type ResultOf<T> = Result<T, Box<dyn Error>>;

#[derive(Deserialize)]
enum Request {
    Learn(Vec<u8>),
    Score(Counts),
}

fn feature(i: usize) -> Vec<i64> {
    let mut v = vec![0; 5];
    v[i] = Q;
    v
}

fn observe(c: &SparseConfig, contract: &HeadLearningContractV1, turns: &[u8]) -> ResultOf<Counts> {
    if turns.is_empty()
        || turns.len() > 511
        || turns.last() != Some(&0)
        || turns[..turns.len() - 1].iter().any(|k| !matches!(k, 1 | 2))
    {
        return Err("invalid turn sequence".into());
    }
    let scope = Digest32::of_bytes(b"one-local-episode-v1");
    let mut last = None;
    let mut before = Digest32::ZERO;
    let mut index = 0;
    let mut rows = Vec::with_capacity(turns.len());
    for (step, kind) in turns.iter().enumerate() {
        let sequence = u64::try_from(step + 1)?;
        let input = SparseTick {
            scope_digest: scope,
            objective_digest: contract.objective_digest,
            ndu_digest: Digest32::of_bytes(b"diagnostic-only-v1"),
            body_digest: scope,
            input_digest: Digest32::of_bytes(&[u8::try_from(index)?]),
            sequence,
            monotonic_micros: sequence,
            drive_q24: feature(index),
            prediction_q24: vec![0; 5],
        };
        let (next, receipt) = sparse_tick(c, &input, last.as_ref())?;
        if receipt.config_digest != contract.encoder_digest
            || receipt.checkpoint_before != before
            || next.digest() != receipt.checkpoint_after
            || next.sequence() != sequence
            || receipt.activation_q24 != input.drive_q24
            || receipt.authority != AuthorityPosture::DENY_ALL
            || !receipt.requires_calibration
        {
            return Err("invalid sparse receipt".into());
        }
        let mut target = vec![0; 2];
        target[usize::from(*kind != 0)] = Q;
        // Sample ids are scoped to this one call to from_rows. No cross-episode identity.
        rows.push(HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&sequence.to_be_bytes()),
            features_q24: receipt.activation_q24,
            targets_q24: target,
        });
        before = next.digest();
        last = Some(next);
        index = usize::from(*kind) + 2 * usize::from(step > 0);
    }
    let stat = HeadStatisticsV1::from_rows(contract.clone(), &rows)?;
    let mut counts = [[0; 2]; 5];
    for (i, pair) in counts.iter_mut().enumerate() {
        for (j, item) in pair.iter_mut().enumerate() {
            *item = u64::try_from(stat.rhs_q48()[6 * j + i] / QQ)?;
        }
        if i128::from(pair[0] + pair[1]) * QQ != stat.gram_q48()[6 * i + i] {
            return Err("inconsistent Gram".into());
        }
    }
    if stat.sample_count() != turns.len()
        || stat.gram_q48()[35] != i128::try_from(turns.len())? * QQ
    {
        return Err("invalid sample count".into());
    }
    Ok(counts)
}

/// Accept only the post-sparse activation vector already in the named feature space.
struct Activation;
impl SharedEncoderDriver for Activation {
    fn encode(
        &mut self,
        v: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: v.request_id.clone(),
            generation: v.generation,
            encoder_digest: v.encoder_digest,
            input_digest: v.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&v.input_features_q24),
            feature_vector_q24: v.input_features_q24.clone(),
        })
    }
}

fn evaluate(c: &HeadLearningContractV1, counts: Counts) -> ResultOf<Vec<i64>> {
    let total: u128 = counts.iter().flatten().copied().map(u128::from).sum();
    if !(1..=65_536 * 511).contains(&total) {
        return Err("no bounded data".into());
    }
    let mut weights = vec![0; 20];
    for (i, [text, call]) in counts.into_iter().enumerate() {
        let num = i64::try_from(call + 1)? * Q;
        let den = i64::try_from(text + call + 2)?;
        let tool = (num + den / 2) / den;
        weights[i] = Q - tool;
        weights[5 + i] = tool;
    }
    let id = StableId::new("local-visible-cell")?;
    let bias = vec![0; 4];
    let digest = canonical_cell_head_digest_v1(
        &id,
        c.generation,
        c.encoder_digest,
        5,
        2,
        &weights,
        &bias,
        0,
    );
    let head = CellHeadV1::new(
        id.clone(),
        c.generation,
        c.encoder_digest,
        digest,
        5,
        2,
        weights,
        bias,
        0,
    )?;
    c.require_head(&head)?;
    let mut owner = SharedEncoderOwnerV1::new(c.encoder_digest, c.generation, Activation)?;
    let mut scores = vec![];
    for i in 0..5 {
        let input = feature(i);
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("condition-{i}"))?,
            generation: c.generation,
            encoder_digest: c.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        };
        let batch = owner.encode_for_cells(&request, std::slice::from_ref(&id))?;
        let out = head.evaluate(&batch)?;
        if out.head_digest != digest
            || out.action_logits_q24.iter().sum::<i64>() != Q
            || out.abstain
        {
            return Err("invalid diagnostic".into());
        }
        scores.push(out.action_logits_q24[1]);
    }
    Ok(scores)
}

fn main() -> ResultOf<()> {
    let mut bytes = Vec::new();
    std::io::stdin().take(4097).read_to_end(&mut bytes)?;
    if bytes.len() > 4096 {
        return Err("packet cap".into());
    }
    let request: Request = serde_json::from_slice(&bytes)?;
    let generation = Generation::new(1)?;
    let config = SparseConfig {
        model_digest: Digest32::of_bytes(b"prior-assistant-context-v1"),
        normalization_digest: Digest32::of_bytes(b"binary-one-hot-v1"),
        generation,
        width: 5,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: 0,
        eligibility_decay_q24: 0,
    };
    let contract = HeadLearningContractV1 {
        encoder_digest: config.digest()?,
        feature_schema_digest: config.model_digest,
        normalization_digest: config.normalization_digest,
        target_units_digest: Digest32::of_bytes(b"reply-or-call-q24-v1"),
        objective_digest: Digest32::of_bytes(b"next-kind-v1"),
        prior_digest: Digest32::of_bytes(b"add-one-v1"),
        generation,
        feature_width: 5,
        action_ids: vec![StableId::new("reply")?, StableId::new("call")?],
    };
    let counts = match request {
        Request::Learn(turns) => observe(&config, &contract, &turns)?,
        Request::Score(table) => table,
    };
    let scores = evaluate(&contract, counts)?;
    serde_json::to_writer(
        std::io::stdout(),
        &serde_json::json!({"counts":counts,"q24":scores}),
    )?;
    Ok(())
}
