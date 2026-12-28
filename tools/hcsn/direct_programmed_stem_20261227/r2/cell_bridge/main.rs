//! Invoke a real local provider through canonical shared-owner and CellHead
//! types. These records qualify a research integration, not production adoption.
mod process_driver;

use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use process_driver::ProcessSharedEncoderDriver;
use serde_json::json;
use serde_json::Value;
use std::fs;
use std::path::PathBuf;
use std::str::FromStr;
use std::time::Duration;

const Q24: i64 = 1 << 24;

fn head(
    id: StableId,
    generation: Generation,
    encoder: Digest32,
    action_columns: &[usize],
) -> Result<CellHeadV1, Box<dyn std::error::Error>> {
    let action_width = action_columns.len();
    let mut weights = vec![0; (action_width + 2) * 8];
    for (row, column) in action_columns.iter().copied().enumerate() {
        weights[row * 8 + column] = if column >= 3 { 4 * Q24 } else { Q24 };
    }
    weights[action_width * 8 + 5] = 4 * Q24;
    // This channel is the model's non-ready probability, not an empirically
    // calibrated confidence or utility variance estimate.
    weights[(action_width + 1) * 8] = -Q24;
    let mut bias = vec![0; action_width + 2];
    bias[action_width + 1] = Q24;
    let digest = canonical_cell_head_digest_v1(
        &id,
        generation,
        encoder,
        /*input_width*/ 8,
        action_width,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q24,
    );
    Ok(CellHeadV1::new(
        id,
        generation,
        encoder,
        digest,
        /*input_width*/ 8,
        action_width,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q24,
    )?)
}

fn run() -> Result<Value, Box<dyn std::error::Error>> {
    let path = std::env::args()
        .nth(1)
        .ok_or("expected configuration JSON path")?;
    let raw = fs::read(path)?;
    if raw.len() > 1024 * 1024 {
        return Err("configuration exceeds bound".into());
    }
    let cfg: Value = serde_json::from_slice(&raw)?;
    let encoder = Digest32::from_str(cfg["model_identity"].as_str().ok_or("model_identity")?)?;
    let generation = Generation::new(cfg["generation"].as_u64().ok_or("generation")?)?;
    let expected_revision = cfg["expected_revision"]
        .as_u64()
        .ok_or("expected_revision")?;
    let argv: Option<Vec<String>> = cfg["provider_argv"]
        .as_array()
        .ok_or("provider_argv")?
        .iter()
        .map(|v| v.as_str().map(str::to_owned))
        .collect();
    let driver = ProcessSharedEncoderDriver {
        argv: argv.ok_or("provider_argv string array")?,
        cwd: PathBuf::from(cfg["provider_cwd"].as_str().ok_or("provider_cwd")?),
        provider_scope: cfg["provider_scope"]
            .as_str()
            .ok_or("provider_scope")?
            .to_owned(),
        generation,
        encoder_digest: encoder,
        expected_revision,
        timeout: Duration::from_secs(30),
        attempted_calls: 0,
        successful_calls: 0,
        indeterminate: false,
        receipts: Vec::new(),
    };
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, driver)?;
    let roles = ["predictor", "decision", "value"];
    let ids: Vec<_> = roles
        .iter()
        .map(|role| StableId::new(format!("cell:hcsn:{role}")))
        .collect::<Result<_, _>>()?;
    let heads = [
        head(ids[0].clone(), generation, encoder, &[1, 2])?,
        head(ids[1].clone(), generation, encoder, &[3, 4])?,
        head(ids[2].clone(), generation, encoder, &[5])?,
    ];
    let stale = head(ids[1].clone(), generation.next()?, encoder, &[3, 4])?;
    let wrong_cell = head(
        StableId::new("cell:hcsn:absent")?,
        generation,
        encoder,
        &[3, 4],
    )?;
    let prefix = cfg["request_prefix"].as_str().ok_or("request_prefix")?;
    let inputs = cfg["inputs_q24"].as_array().ok_or("inputs_q24")?;
    if inputs.is_empty() || inputs.len() > 256 {
        return Err("input batch bound".into());
    }
    let mut rows = Vec::new();
    let mut rejection_records = Vec::new();
    for (index, input) in inputs.iter().enumerate() {
        let values: Option<Vec<i64>> = input
            .as_array()
            .ok_or("input array")?
            .iter()
            .map(Value::as_i64)
            .collect();
        let values = values.ok_or("input integers")?;
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("{prefix}:{index}"))?,
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        };
        let mut wrong_generation = request.clone();
        wrong_generation.generation = generation.next()?;
        let mut wrong_digest = request.clone();
        wrong_digest.input_digest = Digest32::of_bytes(b"wrong-input");
        let mut wrong_encoder = request.clone();
        wrong_encoder.encoder_digest = Digest32::of_bytes(b"wrong-encoder");
        for (label, bad) in [
            ("generation", wrong_generation),
            ("input_digest", wrong_digest),
            ("encoder", wrong_encoder),
        ] {
            let err = owner
                .encode_for_cells(&bad, &ids)
                .err()
                .ok_or("bad request accepted")?;
            rejection_records.push(json!({"index":index,"case":label,"error":format!("{err:?}")}));
        }
        let err = owner
            .encode_for_cells(&request, &[ids[0].clone(), ids[0].clone()])
            .err()
            .ok_or("duplicate cell accepted")?;
        rejection_records
            .push(json!({"index":index,"case":"duplicate_cell","error":format!("{err:?}")}));
        let batch_result = owner.encode_for_cells(&request, &ids);
        if cfg["expect_indeterminate"].as_bool() == Some(true) {
            let first_error = batch_result.err().ok_or("fault response accepted")?;
            let second_error = owner
                .encode_for_cells(&request, &ids)
                .err()
                .ok_or("poisoned driver accepted another invocation")?;
            let first_label = format!("{first_error:?}");
            let second_label = format!("{second_error:?}");
            let driver = owner.into_driver();
            if first_label != "Driver(Indeterminate)"
                || second_label != "Driver(Indeterminate)"
                || !driver.indeterminate
                || driver.attempted_calls != 1
                || driver.successful_calls != 0
                || driver.expected_revision != expected_revision
            {
                return Err("indeterminate call was not fenced".into());
            }
            return Ok(json!({
                "schema":"hcsn.canonical-shared-bridge.fault.v1",
                "first_error":first_label,"second_error":second_label,
                "attempted_physical_calls":driver.attempted_calls,
                "successful_physical_calls":driver.successful_calls,
                "expected_revision_unchanged":driver.expected_revision,
                "requires_original_operation_reconciliation":true,
                "invocations":driver.receipts,
            }));
        }
        let batch = batch_result?;
        let first = batch
            .features_for_cell(&ids[0])
            .ok_or("missing first cell")?;
        let shared = ids.iter().all(|id| {
            batch
                .features_for_cell(id)
                .is_some_and(|v| std::ptr::eq(first.as_ptr(), v.as_ptr()) && first.len() == v.len())
        });
        if !shared {
            return Err("canonical shared storage was copied".into());
        }
        let mut outputs = Vec::new();
        for (role, head) in roles.iter().zip(&heads) {
            let output = head.evaluate(&batch)?;
            outputs.push(json!({"role":role,"cell_id":output.cell_id.as_str(),
                "head_digest":output.head_digest.to_string(),"action_digest":output.action_digest.to_string(),
                "action_logits_q24":output.action_logits_q24.as_ref(),"value_q24":output.value_q24,
                "non_ready_q24":output.uncertainty_q24,"abstain":output.abstain}));
        }
        for (label, bad_head) in [
            ("stale_head_generation", &stale),
            ("unlisted_cell", &wrong_cell),
        ] {
            let err = bad_head.evaluate(&batch).err().ok_or("bad head accepted")?;
            rejection_records.push(json!({"index":index,"case":label,"error":format!("{err:?}")}));
        }
        rows.push(json!({"request_id":request.request_id.as_str(),"input_q24":request.input_features_q24,
            "features_q24":batch.feature_vector_q24(),"feature_digest":batch.feature_digest().to_string(),
            "all_three_cells_share_same_slice":shared,"heads":outputs}));
    }
    let driver = owner.into_driver();
    if driver.attempted_calls != inputs.len() as u64
        || driver.successful_calls != inputs.len() as u64
    {
        return Err("physical execution count does not equal accepted request count".into());
    }
    Ok(
        json!({"schema":"hcsn.canonical-shared-bridge.qualification.v1",
        "configuration_digest":Digest32::of_bytes(&raw).to_string(),
        "model_identity":encoder.to_string(),"generation":generation.get(),
        "initial_revision":expected_revision,"final_revision":driver.expected_revision,
        "attempted_physical_calls":driver.attempted_calls,"successful_physical_calls":driver.successful_calls,
        "canonical_roles":["Predictor","Decision","Value"],"production_adoption":false,
        "inference_control_authority":false,"rows":rows,"rejections":rejection_records,"invocations":driver.receipts}),
    )
}

fn main() {
    match run() {
        Ok(value) => println!(
            "{}",
            serde_json::to_string_pretty(&value).expect("JSON output")
        ),
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(1);
        }
    }
}
