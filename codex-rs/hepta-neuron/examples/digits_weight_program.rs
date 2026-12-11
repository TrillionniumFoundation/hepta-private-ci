//! Research weight program with exact preservation of old action/value/uncertainty rows.
use std::error::Error;
use std::fs;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
const WIDTH: usize = 64;

fn scaled(value: i64, numerator: i64) -> Result<i64> {
    let product = i128::from(value) * i128::from(numerator);
    // Fixed denominator two; exact integer ties round away from zero.
    let rounded = (product + product.signum()) / 2;
    let result = i64::try_from(rounded)?;
    if result.unsigned_abs() > MAX_CELL_HEAD_Q24_V1 as u64 {
        return Err("scaled weight outside native range".into());
    }
    Ok(result)
}

fn main() -> Result<()> {
    let started = Instant::now();
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 6 {
        return Err("usage: digits_weight_program PARENT CHILD SCALE_NUMERATOR BIAS_Q24 NEW_OUTPUT_DIRECTORY".into());
    }
    let numerator: i64 = args[3].parse()?;
    let offset: i64 = args[4].parse()?;
    if ![2, 3, 4, 6].contains(&numerator) || ![0, 1_677_722, 3_355_443, 5_033_165].contains(&offset)
    {
        return Err("calibration outside fixed research grid".into());
    }
    let parent_bytes = fs::read(&args[1])?;
    let child_bytes = fs::read(&args[2])?;
    let parent = CellHeadArtifactV1::from_bytes(&parent_bytes)?.into_head();
    let child = CellHeadArtifactV1::from_bytes(&child_bytes)?.into_head();
    if parent.input_width() != WIDTH
        || parent.action_width() != 10
        || child.input_width() != WIDTH
        || child.action_width() != 10
        || parent.cell_id() != child.cell_id()
        || parent.encoder_digest() != child.encoder_digest()
        || child.generation() != parent.generation().next()?
        || parent.abstain_threshold_q24() != child.abstain_threshold_q24()
    {
        return Err("incompatible source artifacts".into());
    }
    let mut weights = parent.weights_q24().to_vec();
    let mut bias = parent.bias_q24().to_vec();
    for row in 5..10 {
        for column in 0..WIDTH {
            weights[row * WIDTH + column] =
                scaled(child.weights_q24()[row * WIDTH + column], numerator)?;
        }
        bias[row] = scaled(child.bias_q24()[row], numerator)? - offset;
    }
    let delta: Vec<u64> = weights
        .iter()
        .chain(&bias)
        .zip(parent.weights_q24().iter().chain(parent.bias_q24()))
        .map(|(actual, old)| actual.abs_diff(*old))
        .collect();
    let changed = delta.iter().filter(|value| **value != 0).count();
    let l1_delta: u128 = delta.iter().map(|value| u128::from(*value)).sum();
    let generation = parent.generation().next()?;
    let digest = canonical_cell_head_digest_v1(
        parent.cell_id(),
        generation,
        parent.encoder_digest(),
        WIDTH,
        /*action_width*/ 10,
        &weights,
        &bias,
        parent.abstain_threshold_q24(),
    );
    let artifact = CellHeadArtifactV1::from_head(CellHeadV1::new(
        parent.cell_id().clone(),
        generation,
        parent.encoder_digest(),
        digest,
        WIDTH,
        /*action_width*/ 10,
        weights,
        bias,
        parent.abstain_threshold_q24(),
    )?);
    let output = Path::new(&args[5]);
    fs::create_dir(output)?;
    let bytes = artifact.to_bytes()?;
    let path = output.join("artifact.json");
    let mut stream = fs::File::create_new(&path)?;
    stream.write_all(&bytes)?;
    stream.sync_all()?;
    let cold = CellHeadArtifactV1::from_bytes(&fs::read(&path)?)?;
    if cold != artifact {
        return Err("cold readback changed weight program output".into());
    }
    for row in [0, 1, 2, 3, 4, 10, 11] {
        if cold.head().weights_q24()[row * WIDTH..(row + 1) * WIDTH]
            != parent.weights_q24()[row * WIDTH..(row + 1) * WIDTH]
            || cold.head().bias_q24()[row] != parent.bias_q24()[row]
        {
            return Err("preserved row differs after cold load".into());
        }
    }
    let result = json!({
        "schema":"hepta.digits-native-weight-program.v1", "authority":"DENY_ALL",
        "parent_artifact_sha256":Digest32::of_bytes(&parent_bytes).to_string(),
        "source_child_artifact_sha256":Digest32::of_bytes(&child_bytes).to_string(),
        "artifact_sha256":Digest32::of_bytes(&bytes).to_string(), "head_digest":digest.to_string(),
        "scale_numerator":numerator, "scale_denominator":2, "bias_subtract_q24":offset,
        "q24_scale":Q, "preserved_rows":[0,1,2,3,4,10,11], "changed_rows":[5,6,7,8,9],
        "changed_scalars":changed, "l1_parameter_delta_q24":l1_delta.to_string(),
        "cold_readback_equal":true, "elapsed_before_result_write_nanos":started.elapsed().as_nanos(),
        "scope":"editor loads no labels; source child fitting and program search costs are additional"
    });
    fs::write(
        output.join("RESULT.json"),
        serde_json::to_vec_pretty(&result)?,
    )?;
    println!("{}", serde_json::to_string(&result)?);
    Ok(())
}
