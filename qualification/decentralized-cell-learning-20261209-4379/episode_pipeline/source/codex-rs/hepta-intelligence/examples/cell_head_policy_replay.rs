//! Offline artifact-byte qualification on explicitly recorded Q24 features.
//! This is not a raw-text encoder, authenticated user cohort or OPE evaluation.

use std::collections::BTreeSet;
use std::fs::File;
use std::io::Read;
use std::io::Write;

use codex_hepta_intelligence::decode_cell_head_policy_v1;
use codex_hepta_intelligence::encode_cell_head_policy_v1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

type Result<T = ()> = std::result::Result<T, Box<dyn std::error::Error>>;
const MAX_BYTES: u64 = 16 * 1024 * 1024;

struct RecordedFeatures;
impl SharedEncoderDriver for RecordedFeatures {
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

fn read(path: &str) -> Result<Vec<u8>> {
    let file = File::open(path)?;
    if !file.metadata()?.is_file() {
        return Err("input is not a regular file".into());
    }
    let mut bytes = Vec::new();
    file.take(MAX_BYTES + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_BYTES {
        return Err("input exceeds 16 MiB".into());
    }
    Ok(bytes)
}

fn write_new(path: &str, bytes: &[u8]) -> Result {
    let mut file = File::options().create_new(true).write(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn canonicalize(input: &str, destination: &str) -> Result {
    let bytes = read(input)?;
    let policy = decode_cell_head_policy_v1(&bytes)?;
    let encoded = encode_cell_head_policy_v1(&policy);
    if encoded != bytes {
        return Err("noncanonical policy input".into());
    }
    write_new(destination, &encoded)?;
    println!(
        "artifact_sha256={} head_digest={}",
        Digest32::of_bytes(&encoded),
        policy.head().head_digest()
    );
    Ok(())
}

fn replay(input: &str, features: &str, destination: &str) -> Result {
    let bytes = read(input)?;
    let policy = decode_cell_head_policy_v1(&bytes)?;
    if encode_cell_head_policy_v1(&policy) != bytes {
        return Err("noncanonical policy input".into());
    }
    let feature_bytes = read(features)?;
    let text = std::str::from_utf8(&feature_bytes)?;
    let mut lines = text.lines();
    if lines.next() != Some("hepta.recorded-features.tsv.v1") {
        return Err("wrong recorded feature schema".into());
    }
    let mut rows = Vec::new();
    let mut seen = BTreeSet::new();
    for line in lines {
        if rows.len() == 96 {
            return Err("too many feature rows".into());
        }
        let (name, vector) = line
            .split_once('\t')
            .ok_or("feature row must have two fields")?;
        let request_id = StableId::new(name)?;
        if !seen.insert(request_id.clone()) {
            return Err("duplicate request id".into());
        }
        let values = vector
            .split(',')
            .take(policy.head().input_width() + 1)
            .map(str::parse::<i64>)
            .collect::<std::result::Result<Vec<_>, _>>()?;
        if values.len() != policy.head().input_width() {
            return Err("feature width mismatch".into());
        }
        rows.push((request_id, values));
    }
    if rows.is_empty() {
        return Err("empty recorded feature cohort".into());
    }
    let mut owner = SharedEncoderOwnerV1::new(
        policy.head().encoder_digest(),
        policy.head().generation(),
        RecordedFeatures,
    )?;
    let mut output = format!(
        "hepta.cell-head-policy.replay.v1\nartifact_sha256\t{}\nrecorded_features_sha256\t{}\nfresh_encoder_forwards\t0\nauthority_claimed\tfalse\nrequest_id\tinput_digest\tfeature_digest\thead_digest\taction_digest\tselected_action\tvalue_q24\tuncertainty_q24\tabstain\tlogits_q24\n",
        Digest32::of_bytes(&bytes),
        Digest32::of_bytes(&feature_bytes)
    );
    for (request_id, values) in &rows {
        let batch = owner.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: request_id.clone(),
                generation: policy.head().generation(),
                encoder_digest: policy.head().encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(values),
                input_features_q24: values.clone(),
            },
            std::slice::from_ref(policy.head().cell_id()),
        )?;
        let (action, result) = policy.evaluate(&batch)?;
        let logits = result
            .action_logits_q24
            .iter()
            .map(ToString::to_string)
            .collect::<Vec<_>>()
            .join(",");
        output.push_str(&format!(
            "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\n",
            request_id,
            batch.input_digest(),
            batch.feature_digest(),
            result.head_digest,
            result.action_digest,
            action,
            result.value_q24,
            result.uncertainty_q24,
            result.abstain,
            logits
        ));
    }
    write_new(destination, output.as_bytes())?;
    println!(
        "actual_head_forwards={} artifact_sha256={} recorded_features_sha256={}",
        rows.len(),
        Digest32::of_bytes(&bytes),
        Digest32::of_bytes(&feature_bytes)
    );
    Ok(())
}

fn main() -> Result {
    let arguments = std::env::args().collect::<Vec<_>>();
    match arguments.as_slice() {
        [_, command, input, output] if command == "canonicalize" => canonicalize(input, output),
        [_, command, input, features, output] if command == "replay" => replay(input, features, output),
        _ => Err("usage: cell_head_policy_replay canonicalize input.policy new.policy | replay input.policy features.tsv new-result.tsv".into()),
    }
}
