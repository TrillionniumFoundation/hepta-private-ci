//! Positive owner and cell readout from reassembled ACT rows.
use codex_hcsn_event_bridge::BridgeSource;
use codex_hcsn_event_bridge::EventStemDriver;
use codex_hcsn_event_bridge::source_pins;
use codex_hcsn_event_bridge::wire::Context;
use codex_hcsn_event_bridge::wire::Frame;
use codex_hcsn_event_bridge::wire::Q24;
use codex_hcsn_event_bridge::wire::Result;
use codex_hcsn_event_bridge::wire::require;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;
use std::path::Component;
use std::path::Path;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Cases {
    cases: Vec<Case>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    name: String,
    provenance: String,
    context: Context,
    frame_path: String,
    frame_sha256: String,
    projections: Vec<Spec>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Spec {
    name: String,
    path: String,
    sha256: String,
    expected_q24: Vec<Vec<i64>>,
    expected_f32: Vec<Vec<f64>>,
}

fn bytes(directory: &Path, relative: &str, limit: usize) -> Result<Vec<u8>> {
    require(
        Path::new(relative)
            .components()
            .all(|c| matches!(c, Component::Normal(_))),
        "evidence path",
    )?;
    let path = directory.join(relative);
    let metadata = std::fs::symlink_metadata(&path).map_err(|e| e.to_string())?;
    require(
        metadata.is_file() && metadata.len() <= limit as u64,
        "bounded evidence file",
    )?;
    std::fs::read(path).map_err(|e| e.to_string())
}

fn identity(frame: &Frame, projection_pin: &str, row: usize) -> Result<SharedFeatureIdentityV2> {
    let pins = source_pins(&frame.context, projection_pin)?;
    Ok(SharedFeatureIdentityV2 {
        principal_id: StableId::new("qualification-principal").map_err(|e| e.to_string())?,
        purpose_id: StableId::new("numeric-bridge-qualification").map_err(|e| e.to_string())?,
        scope_id: StableId::new("native-event-bridge-scope").map_err(|e| e.to_string())?,
        generation: Generation::new(frame.context.generation).map_err(|e| e.to_string())?,
        authority_epoch: 1,
        encoder_digest: pins.encoder_digest,
        tokenizer_digest: pins.tokenizer_digest,
        preprocessor_digest: pins.preprocessor_digest,
        normalizer_digest: pins.normalizer_digest,
        quantization_digest: pins.quantization_digest,
        source_frontier_digest: Digest32::of_bytes(b"independent-qualification-source-frontier"),
        input_digest: frame.input_digest(row)?,
    })
}

fn consume(driver: EventStemDriver) -> Result<serde_json::Value> {
    let request = driver.request();
    let ids = [
        StableId::new("cell:echo").map_err(|e| e.to_string())?,
        StableId::new("cell:negate").map_err(|e| e.to_string())?,
    ];
    let mut owner = SharedEncoderOwnerV1::new(request.encoder_digest, request.generation, driver)
        .map_err(|error| error.to_string())?;
    let batch = owner
        .encode_for_cells(&request, &ids)
        .map_err(|error| error.to_string())?;
    let driver = owner.into_driver();
    let snapshot = driver.snapshot().ok_or("missing actual cache snapshot")?;
    let values = batch.feature_vector_q24();
    require(
        values.len() == 4 && values == snapshot.features_q24.as_ref(),
        "consumer feature shape",
    )?;
    let shared = batch
        .features_for_cell(&ids[0])
        .ok_or("missing echo")?
        .as_ptr()
        == batch
            .features_for_cell(&ids[1])
            .ok_or("missing negate")?
            .as_ptr();
    let mut outputs = Vec::new();
    for (index, id) in ids.iter().enumerate() {
        let mut weights = vec![0; 24];
        for row in 0..4 {
            weights[row * 4 + row] = if index == 0 { Q24 } else { -Q24 };
        }
        let bias = vec![0, 0, 0, 0, 0, Q24];
        let head_digest = canonical_cell_head_digest_v1(
            id,
            request.generation,
            request.encoder_digest,
            4,
            4,
            &weights,
            &bias,
            Q24,
        );
        let head = CellHeadV1::new(
            id.clone(),
            request.generation,
            request.encoder_digest,
            head_digest,
            4,
            4,
            weights,
            bias,
            Q24,
        )
        .map_err(|error| error.to_string())?;
        let output = head.evaluate(&batch).map_err(|error| error.to_string())?;
        require(
            output.value_q24 == 0 && output.uncertainty_q24 == Q24 && !output.abstain,
            "declared auxiliary rows",
        )?;
        outputs.push(output.action_logits_q24.to_vec());
    }
    require(
        shared
            && outputs[0].as_slice() == values
            && outputs[1].iter().zip(values).all(|(a, b)| *a == -*b),
        "two cells",
    )?;
    require(driver.cached_entries() == 1, "snapshot")?;
    Ok(
        json!({"q24":values,"echo":outputs[0],"negate":outputs[1],"shared":shared,"cache":driver.cached_entries()}),
    )
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    require(args.len() == 3, "expected directory and cases SHA-256")?;
    let directory = Path::new(&args[1]);
    let src = bytes(directory, "CASES.json", 2_000_000)?;
    require(
        Digest32::of_bytes(&src) == codex_hcsn_event_bridge::wire::pin(&args[2])?,
        "index pin",
    )?;
    let cases: Cases = serde_json::from_slice(&src).map_err(|e| e.to_string())?;
    let mut records = Vec::new();
    for case in cases.cases {
        let raw = bytes(directory, &case.frame_path, 8_388_608)?;
        let frame = Frame::decode(&raw, &case.frame_sha256, &case.context)?;
        require(
            case.context.steps == 4 && !case.provenance.is_empty(),
            "case",
        )?;
        for spec in case.projections {
            let packed = bytes(directory, &spec.path, 8_388_608)?;
            for row in 0..4 {
                let driver = EventStemDriver::new(
                    BridgeSource {
                        frame_bytes: &raw,
                        frame_sha256: &case.frame_sha256,
                        context: &case.context,
                        projection_bytes: &packed,
                        projection_sha256: &spec.sha256,
                        row,
                    },
                    identity(&frame, &spec.sha256, row)?,
                    10,
                    100,
                )?;
                let result = consume(driver)?;
                require(
                    result["q24"] == json!(spec.expected_q24[row])
                        && spec.expected_f32[row].len() == 4,
                    "native reference",
                )?;
                records
                    .push(json!({"case":case.name,"version":spec.name,"row":row,"result":result}));
            }
        }
    }
    require(records.len() == 16, "retained rows")?;
    println!("{}", json!(records));
    Ok(())
}
