//! One prescribed end-to-end pass; no model/optimizer or timing search here.
use codex_hcsn_event_bridge::BridgeSource;
use codex_hcsn_event_bridge::EventStemDriver;
use codex_hcsn_event_bridge::consumer;
use codex_hcsn_event_bridge::source_pins;
use codex_hcsn_event_bridge::wire::Context;
use codex_hcsn_event_bridge::wire::Frame;
use codex_hcsn_event_bridge::wire::Projection;
use codex_hcsn_event_bridge::wire::Q24;
use codex_hcsn_event_bridge::wire::Result;
use codex_hcsn_event_bridge::wire::pin;
use codex_hcsn_event_bridge::wire::q24;
use codex_hcsn_event_bridge::wire::require;
use codex_hcsn_event_bridge::wire::verified;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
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

fn check(report: &mut Value, name: &str, passed: bool, details: Value) -> Result<()> {
    report["checks"]
        .as_array_mut()
        .ok_or("checks array")?
        .push(json!({"name":name,"passed":passed,"details":details}));
    require(passed, name)
}

fn negative_controls(
    report: &mut Value,
    raw: &[u8],
    context: &Context,
    spec: &[u8],
    spec_pin: &str,
) -> Result<()> {
    let original: Value = serde_json::from_slice(raw).map_err(|e| e.to_string())?;
    let mutations = [
        ("schema", json!("unsupported")),
        (
            "checkpoint",
            json!(Digest32::of_bytes(b"wrong").to_string()),
        ),
        ("source", json!(Digest32::of_bytes(b"wrong").to_string())),
        ("profile", json!(Digest32::of_bytes(b"wrong").to_string())),
        ("session", json!("wrong-session")),
        ("generation", json!(context.generation + 1)),
        ("start_event", json!(context.start_event + 1)),
        (
            "before_state",
            json!(Digest32::of_bytes(b"wrong").to_string()),
        ),
        (
            "after_state",
            json!(Digest32::of_bytes(b"wrong").to_string()),
        ),
        ("width", json!(context.width + 1)),
    ];
    for (name, value) in mutations {
        let mut altered = original.clone();
        if name == "schema" {
            altered[name] = value;
        } else {
            altered["context"][name] = value;
        }
        let encoded = serde_json::to_vec(&altered).map_err(|e| e.to_string())?;
        let rejected =
            Frame::decode(&encoded, &Digest32::of_bytes(&encoded).to_string(), context).is_err();
        check(
            report,
            &format!("honestly_hashed_wrong_{name}"),
            rejected,
            json!({}),
        )?;
    }
    for (name, bits) in [
        ("nan", f32::NAN.to_bits()),
        ("infinite", f32::INFINITY.to_bits()),
        ("hidden_over8", 8.001_f32.to_bits()),
    ] {
        let mut altered = original.clone();
        altered["hidden"][0] = json!(bits);
        let encoded = serde_json::to_vec(&altered).map_err(|e| e.to_string())?;
        check(
            report,
            name,
            Frame::decode(&encoded, &Digest32::of_bytes(&encoded).to_string(), context).is_err(),
            json!({}),
        )?;
    }
    let mut altered = original.clone();
    altered["inputs"][0] = json!(1.001_f32.to_bits());
    let encoded = serde_json::to_vec(&altered).map_err(|e| e.to_string())?;
    check(
        report,
        "input_over1",
        Frame::decode(&encoded, &Digest32::of_bytes(&encoded).to_string(), context).is_err(),
        json!({}),
    )?;
    let mut altered = original.clone();
    altered["hidden"].as_array_mut().ok_or("hidden")?.pop();
    let encoded = serde_json::to_vec(&altered).map_err(|e| e.to_string())?;
    check(
        report,
        "malformed_array_count",
        Frame::decode(&encoded, &Digest32::of_bytes(&encoded).to_string(), context).is_err(),
        json!({}),
    )?;
    let frame_pin = Digest32::of_bytes(raw).to_string();
    let frame = Frame::decode(raw, &frame_pin, context)?;
    check(
        report,
        "wrong_raw_frame_pin",
        Frame::decode(raw, &Digest32::of_bytes(b"wrong").to_string(), context).is_err(),
        json!({}),
    )?;
    check(
        report,
        "wrong_raw_projection_pin",
        Projection::decode(spec, &Digest32::of_bytes(b"wrong").to_string(), &frame).is_err(),
        json!({}),
    )?;
    let mut wide = frame.clone();
    wide.context.width = 1025;
    let wide_raw = serde_json::to_vec(&wide).map_err(|e| e.to_string())?;
    check(
        report,
        "source_width_over1024",
        Frame::decode(
            &wide_raw,
            &Digest32::of_bytes(&wide_raw).to_string(),
            &wide.context,
        )
        .is_err(),
        json!({}),
    )?;
    let mut projection: Value = serde_json::from_slice(spec).map_err(|e| e.to_string())?;
    projection["outputs"] = json!(513);
    let projection_raw = serde_json::to_vec(&projection).map_err(|e| e.to_string())?;
    check(
        report,
        "projection_width_over512",
        Projection::decode(
            &projection_raw,
            &Digest32::of_bytes(&projection_raw).to_string(),
            &frame,
        )
        .is_err(),
        json!({}),
    )?;
    let mut changed_history = frame.clone();
    changed_history.context.before_state = Digest32::of_bytes(b"other-state").to_string();
    let mut changed_cursor = frame.clone();
    changed_cursor.context.start_event += 1;
    check(
        report,
        "history_and_cursor_bound",
        frame.input_digest(0)? != changed_history.input_digest(0)?
            && frame.input_digest(0)? != changed_cursor.input_digest(0)?,
        json!({}),
    )?;
    let mut driver = EventStemDriver::new(
        BridgeSource {
            frame_bytes: raw,
            frame_sha256: &frame_pin,
            context,
            projection_bytes: spec,
            projection_sha256: spec_pin,
            row: 0,
        },
        identity(&frame, spec_pin, 0)?,
        10,
        100,
    )?;
    let mut request = driver.request();
    request.request_id = StableId::new("wrong-request").map_err(|e| e.to_string())?;
    let rejected = driver.encode(&request).is_err();
    check(
        report,
        "native_request_rejects_without_cache_change",
        rejected && driver.cached_entries() == 0 && driver.projection_attempts == 0,
        json!({"encode_attempts":driver.encode_attempts,"projection_attempts":driver.projection_attempts}),
    )?;
    Ok(())
}

fn run(directory: &Path, cases_pin: &str, report: &mut Value) -> Result<()> {
    let raw = bytes(directory, "CASES.json", 1_048_576)?;
    let cases: Cases = verified(&raw, cases_pin, 1_048_576)?;
    require(cases.cases.len() == 2, "prescribed case count")?;
    for (value, expected) in [
        (0.5, 0),
        (-0.5, 0),
        (1.5, 2),
        (-1.5, -2),
        (2.5, 2),
        (-2.5, -2),
    ] {
        check(
            report,
            &format!("ties_even_{value}"),
            q24(((value / Q24 as f64) as f32).to_bits(), 8.0)? == expected,
            json!({}),
        )?;
    }
    for case in cases.cases {
        let raw = bytes(directory, &case.frame_path, 1_048_576)?;
        let frame = Frame::decode(&raw, &case.frame_sha256, &case.context)?;
        require(
            case.projections.len() == 2 && case.context.steps == 4,
            "prescribed rows/projections",
        )?;
        let mut projection_ids = Vec::new();
        for specification in case.projections {
            let spec = bytes(directory, &specification.path, 8_388_608)?;
            require(
                specification.expected_q24.len() == 4 && specification.expected_f32.len() == 4,
                "reference rows",
            )?;
            for row in 0..4 {
                let driver = EventStemDriver::new(
                    BridgeSource {
                        frame_bytes: &raw,
                        frame_sha256: &case.frame_sha256,
                        context: &case.context,
                        projection_bytes: &spec,
                        projection_sha256: &specification.sha256,
                        row,
                    },
                    identity(&frame, &specification.sha256, row)?,
                    10,
                    100,
                )?;
                let output = consumer::consume(driver, pin(&case.context.checkpoint)?)?;
                let reference = &specification.expected_f32[row];
                require(reference.len() == 4, "reference width")?;
                let error = output
                    .features_q24
                    .iter()
                    .zip(reference)
                    .map(|(q, y)| (*q as f64 / Q24 as f64 - y).abs())
                    .fold(0.0, f64::max);
                let passed = output.features_q24 == specification.expected_q24[row]
                    && output.echo_q24 == output.features_q24
                    && output.negate_q24
                        == output.features_q24.iter().map(|v| -v).collect::<Vec<_>>()
                    && error <= 0.0002
                    && output.shared_allocation
                    && output.encode_attempts == 1
                    && output.projection_attempts == 1
                    && output.cache_entries == 1
                    && output.borrowed_authority_deny_all
                    && output.rejected_wrong_head_generation
                    && output.rejected_revoked_access
                    && output.rejected_stale_lease;
                if row == 0 {
                    projection_ids.push(output.request_encoder_digest.clone());
                }
                report["rows"].as_array_mut().ok_or("rows")?.push(json!({"case":case.name,"projection":specification.name,
                    "row":row,"provenance":case.provenance,"maximum_f32_error":error,"output":output}));
                check(
                    report,
                    &format!(
                        "{}:{}:{row}:actual_native_consumers",
                        case.name, specification.name
                    ),
                    passed,
                    json!({"maximum_f32_error":error}),
                )?;
            }
            if case.name == "fresh_tiny" && specification.name == "new" {
                negative_controls(report, &raw, &case.context, &spec, &specification.sha256)?;
            }
        }
        check(
            report,
            &format!("{}:old_new_encoder_identity_differs", case.name),
            projection_ids.len() == 2 && projection_ids[0] != projection_ids[1],
            json!({"ids":projection_ids}),
        )?;
    }
    Ok(())
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let mut report = json!({"schema":"hepta.hcsn.native-event-consumer-qualification.v1","passed":false,"checks":[],"rows":[]});
    let outcome = if args.len() == 3 {
        run(Path::new(&args[1]), &args[2], &mut report)
    } else {
        Err(
            "usage: qualify-event-bridge evidence-directory independently-retained-cases-sha256"
                .to_string(),
        )
    };
    match outcome {
        Ok(()) => report["passed"] = json!(true),
        Err(error) => report["error"] = json!(error),
    }
    println!(
        "{}",
        serde_json::to_string_pretty(&report).unwrap_or_else(|_| "{\"passed\":false}".to_string())
    );
    if report["passed"] != true {
        std::process::exit(1);
    }
}
