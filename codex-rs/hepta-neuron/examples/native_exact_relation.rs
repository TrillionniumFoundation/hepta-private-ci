//! Exact numerical relation only: no execution, provenance or authority proof.
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

#[path = "support/native_exact_relation_math.rs"]
mod math;
const Q: i64 = 1 << 24;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    id: String,
    features_q24: Vec<i64>,
    action: usize,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    profile: String,
    encoder_context: String,
    source_context: String,
    input_width: usize,
    action_width: usize,
    parent_action_weights_q24: Vec<i64>,
    parent_action_bias_q24: Vec<i64>,
    ridge: f64,
    maximum_solver_payload_bytes: u64,
    maximum_solver_multiply_adds: u64,
    train: Vec<Row>,
    validation: Vec<Row>,
}

fn require(value: bool, message: &'static str) -> Result<()> {
    if value { Ok(()) } else { Err(message.into()) }
}

fn read(path: &Path, limit: u64) -> Result<Vec<u8>> {
    let file = fs::File::open(path)?;
    let metadata = file.metadata()?;
    require(
        metadata.is_file() && metadata.len() <= limit,
        "bounded regular input",
    )?;
    let mut data = Vec::new();
    file.take(limit + 1).read_to_end(&mut data)?;
    require(data.len() as u64 <= limit, "input grew past byte limit")?;
    Ok(data)
}

fn validate(
    source: &Input,
    parent: &CellHeadV1,
    candidate: &CellHeadV1,
    relation: &str,
) -> Result<()> {
    let (d, k) = (source.input_width, source.action_width);
    require(
        (1..=4096).contains(&d) && (1..=16).contains(&k),
        "dimension bound",
    )?;
    require(
        source.profile == "native-dual-head-study-v1"
            && !source.encoder_context.is_empty()
            && source.encoder_context.len() <= 4096
            && !source.source_context.is_empty()
            && source.source_context.len() <= 4096
            && source.maximum_solver_payload_bytes > 0
            && source.maximum_solver_multiply_adds > 0,
        "declared input profile",
    )?;
    require(
        source.ridge.is_finite() && source.ridge > 0.0 && source.ridge <= 1_000_000.0,
        "positive bounded ridge",
    )?;
    for artifact in [parent, candidate] {
        require(
            artifact.input_width() == d && artifact.action_width() == k,
            "head dimension",
        )?;
        require(
            artifact.weights_q24().len() == (k + 2) * d && artifact.bias_q24().len() == k + 2,
            "head parameter shape",
        )?;
        require(
            artifact
                .weights_q24()
                .iter()
                .chain(artifact.bias_q24())
                .all(|v| (-8 * Q..=8 * Q).contains(v)),
            "head parameter range",
        )?;
    }
    require(
        parent.weights_q24()[..k * d] == source.parent_action_weights_q24
            && parent.bias_q24()[..k] == source.parent_action_bias_q24,
        "declared parent",
    )?;
    require(
        parent.weights_q24()[k * d..] == candidate.weights_q24()[k * d..]
            && parent.bias_q24()[k..] == candidate.bias_q24()[k..]
            && parent.abstain_threshold_q24() == candidate.abstain_threshold_q24(),
        "frozen channels",
    )?;
    require(
        parent.cell_id() == candidate.cell_id()
            && parent.encoder_digest() == candidate.encoder_digest()
            && parent.encoder_digest() == Digest32::of_bytes(source.encoder_context.as_bytes()),
        "head identity",
    )?;
    match relation {
        "native_successor" => require(
            candidate.generation() == parent.generation().next()?,
            "next generation",
        )?,
        "standalone_parameter_readback" => require(
            candidate.generation() == parent.generation(),
            "same generation only",
        )?,
        _ => return Err("unknown numerical artifact relation".into()),
    }
    for split in [&source.train, &source.validation] {
        require((1..=256).contains(&split.len()), "row count bound")?;
        for row in split {
            require(
                !row.id.is_empty()
                    && row.id.len() <= 128
                    && row.features_q24.len() == d
                    && row.action < k
                    && row
                        .features_q24
                        .iter()
                        .all(|v| (-8 * Q..=8 * Q).contains(v)),
                "row boundary",
            )?;
        }
    }
    Ok(())
}

fn dot(row: &Row, head: &CellHeadV1, action: usize) -> i128 {
    let d = head.input_width();
    row.features_q24
        .iter()
        .zip(&head.weights_q24()[action * d..(action + 1) * d])
        .map(|(&x, &w)| i128::from(x) * i128::from(w))
        .sum::<i128>()
        + i128::from(head.bias_q24()[action]) * i128::from(Q)
}

fn kernel(source: &Input, head: &CellHeadV1, scores: &Value, prefix: &str) -> Result<()> {
    let k = source.action_width;
    for (split, rows) in [("train", &source.train), ("validation", &source.validation)] {
        let observed = scores[format!("{prefix}_{split}")]
            .as_array()
            .ok_or("score array")?;
        require(observed.len() == rows.len(), "score row count")?;
        for (row, actual) in rows.iter().zip(observed) {
            let actual = actual.as_array().ok_or("score row array")?;
            require(actual.len() == k, "action score count")?;
            for action in 0..k + 2 {
                let value = dot(row, head, action) / i128::from(Q);
                require(
                    (-i128::from(8 * Q)..=i128::from(8 * Q)).contains(&value),
                    "native output range refusal",
                )?;
                require(
                    action != k + 1 || value >= 0,
                    "native negative uncertainty refusal",
                )?;
                if action < k {
                    require(
                        actual[action].as_i64() == Some(i64::try_from(value)?),
                        "integer kernel mismatch",
                    )?;
                }
            }
        }
    }
    Ok(())
}

fn verify(
    source: &Input,
    parent: &CellHeadV1,
    candidate: &CellHeadV1,
    parent_scores: &Value,
    candidate_scores: &Value,
    relation: &str,
) -> Result<Value> {
    let start = Instant::now();
    validate(source, parent, candidate, relation)?;
    kernel(source, parent, parent_scores, "parent")?;
    let prefix = if relation == "native_successor" {
        "candidate"
    } else {
        "parent"
    };
    kernel(source, candidate, candidate_scores, prefix)?;
    let kernel_nanos = start.elapsed().as_nanos();
    let mut result = math::objective(source, parent, candidate)?;
    result["artifact_relation"] = json!(relation);
    result["scope"] = json!(
        "exact declared numerical relation, not execution, provenance, authority or usefulness"
    );
    result["model_update_lineage_verified"] = json!(false);
    result["integer_kernel_all_rows_equal"] = json!(true);
    result["full_head_output_bounds_checked"] = json!(true);
    result["validation_and_kernel_nanos"] = json!(kernel_nanos);
    result["verify_nanos"] = json!(start.elapsed().as_nanos());
    Ok(result)
}

fn run(args: &[std::ffi::OsString]) -> Result<()> {
    require(
        args.len() == 8,
        "usage: native_exact_relation INPUT PARENT CANDIDATE PARENT_SCORES CANDIDATE_SCORES MODE NEW_RESULT",
    )?;
    let started = Instant::now();
    let source: Input = serde_json::from_slice(&read(Path::new(&args[1]), 32 * 1024 * 1024)?)?;
    let parent =
        CellHeadArtifactV1::from_bytes(&read(Path::new(&args[2]), 1024 * 1024)?)?.into_head();
    let candidate =
        CellHeadArtifactV1::from_bytes(&read(Path::new(&args[3]), 1024 * 1024)?)?.into_head();
    let parent_scores: Value =
        serde_json::from_slice(&read(Path::new(&args[4]), 4 * 1024 * 1024)?)?;
    let candidate_scores: Value =
        serde_json::from_slice(&read(Path::new(&args[5]), 4 * 1024 * 1024)?)?;
    let relation = args[6].to_str().ok_or("UTF-8 relation required")?;
    let mut result = verify(
        &source,
        &parent,
        &candidate,
        &parent_scores,
        &candidate_scores,
        relation,
    )?;
    result["elapsed_nanos_before_result_write"] = json!(started.elapsed().as_nanos());
    let bytes = serde_json::to_vec_pretty(&result)?;
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(Path::new(&args[7]))?;
    file.write_all(&bytes)?;
    file.sync_all()?;
    println!("{}", serde_json::to_string(&result)?);
    Ok(())
}

fn main() {
    if let Err(error) = run(&std::env::args_os().collect::<Vec<_>>()) {
        eprintln!("exact numerical relation refused: {error}");
        std::process::exit(/*code*/ 1);
    }
}

#[cfg(test)]
#[path = "support/native_exact_relation_tests.rs"]
mod tests;
