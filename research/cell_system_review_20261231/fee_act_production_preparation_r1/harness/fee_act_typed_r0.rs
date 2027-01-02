//! Qualification-only caller of the actual typed production calculation API.
//! Exactly 25 saved ACT requests plus 3 actual forecasts, each followed by 5 ACT.
use std::fs::{self, File, OpenOptions};
use std::io::Write;
use std::path::Path;

use codex_hepta_neuron::{FeeAwareActFeeV1, FeeAwareActProbabilitySourceV1,
    FeeAwareActPurposeV1, FeeAwareActRequestV1, GaussianPairwiseForecastPurposeV1,
    GaussianPairwiseForecastRequestV1, GaussianPairwiseFrameV1};
use serde_json::{Value, json};

fn hex(raw: &[u8]) -> String { raw.iter().map(|x| format!("{x:02x}")).collect() }
fn decode(raw: &str) -> Vec<u8> {
    assert_eq!(raw.len() % 2, 0);
    (0..raw.len()).step_by(2).map(|i| u8::from_str_radix(&raw[i..i+2],16).unwrap()).collect()
}
fn write(path: &Path, value: &Value) {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    serde_json::to_writer(&mut file, value).unwrap(); file.write_all(b"\n").unwrap();
    file.flush().unwrap(); file.sync_all().unwrap();
}
fn append(file: &mut File, value: &Value) {
    serde_json::to_writer(&mut *file, value).unwrap(); file.write_all(b"\n").unwrap();
    file.flush().unwrap(); file.sync_all().unwrap();
}
fn act(request: FeeAwareActRequestV1, row: &Value, index: usize,
    origin: Option<&codex_hepta_neuron::GaussianPairwiseForecastV1>,
    intents: &mut File, returns: &mut File) {
    let before = request.clone();
    append(intents, &json!({"ordinal":index,"kind":"ACT", "input_hex":hex(request.as_bytes()),
        "identity_debug":format!("{:?}", request.identity()), "original_ordinal":row["ordinal"],
        "output_before_hex":hex(&[0xa5;96]),"purpose":"DeterministicReplay"}));
    let attempt = request.execute_local_fee_aware_act_native(FeeAwareActPurposeV1::DeterministicReplay);
    append(returns, &json!({"ordinal":index,"kind":"ACT", "input_hex":hex(&attempt.input_bytes),
        "request_after_hex":hex(request.as_bytes()), "identity_debug":format!("{:?}",attempt.identity),
        "raw_status_debug":format!("{:?}",attempt.raw_status), "elapsed_nanos":attempt.elapsed_nanos,
        "source_sha256":attempt.admitted_source_sha256,"archive_sha256":attempt.admitted_archive_sha256,
        "output_before_hex":hex(&attempt.output_before),"output_after_hex":hex(&attempt.output_after),
        "result_debug":format!("{:?}",attempt.result),"purpose_debug":format!("{:?}",attempt.purpose)}));
    assert_eq!(attempt.raw_status, Ok(96));
    assert_eq!(attempt.output_before, [0xa5;96]);
    assert_eq!(attempt.input_bytes.as_slice(), decode(row["input_hex"].as_str().unwrap()).as_slice());
    assert_eq!(attempt.output_after.as_slice(), decode(row["output_hex"].as_str().unwrap()).as_slice());
    assert_eq!(attempt.admitted_source_sha256,
        "243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174");
    assert_eq!(attempt.identity, *request.identity());
    assert_eq!(attempt.purpose, FeeAwareActPurposeV1::DeterministicReplay);
    let reply = attempt.result.unwrap();
    assert_eq!(reply.as_bytes(), &attempt.output_after);
    assert_eq!(reply.verify_request(&request), Ok(()));
    assert_eq!(request, before);
    match origin {
        None => assert_eq!(reply.identity().probability_source, FeeAwareActProbabilitySourceV1::SuppliedBits),
        Some(f) => assert_eq!(reply.identity().probability_source,
            FeeAwareActProbabilitySourceV1::GaussianForecast(f.identity().clone())),
    }
}
fn main() {
    let args: Vec<_> = std::env::args().collect(); assert_eq!(args.len(),3);
    let input = Path::new(&args[1]); let output = Path::new(&args[2]);
    let raw_rows = fs::read(input.join("captured_examples.json")).unwrap();
    let data: Value = serde_json::from_slice(&raw_rows).unwrap();
    let rows = data["rows"].as_array().unwrap(); assert_eq!(rows.len(),25);
    let model = fs::read(input.join("model.bin")).unwrap(); assert_eq!(model.len(),1712);
    fs::create_dir(output).unwrap();
    let mut intents = OpenOptions::new().write(true).create_new(true).open(output.join("INTENTS.jsonl")).unwrap();
    let mut returns = OpenOptions::new().write(true).create_new(true).open(output.join("RETURNS.jsonl")).unwrap();
    let mut ordinal = 0;
    for row in rows {
        act(FeeAwareActRequestV1::decode_transport(&decode(row["input_hex"].as_str().unwrap())).unwrap(),
            row, ordinal, None, &mut intents, &mut returns); ordinal += 1;
    }
    for (name, expected_bits, first) in [
        ("native_seed.bin",0x3fe0_0000_0000_0000_u64,8525_u64),
        ("native_t1.bin",0x3fda_aaaa_aaaa_aaac_u64,8530_u64),
        ("native_t64.bin",0x3f9f_0ff4_d356_61c3_u64,8535_u64),
    ] {
        let raw = fs::read(input.join(name)).unwrap(); assert_eq!(raw.len(),17584);
        let frame = GaussianPairwiseFrameV1::decode_numeric(&raw).unwrap();
        let request = GaussianPairwiseForecastRequestV1::capture(&model,&frame).unwrap();
        let before = request.clone();
        append(&mut intents, &json!({"ordinal":ordinal,"kind":"FORECAST","frame":name,
            "input_hex":hex(request.as_bytes()),"model_hex":hex(&model),"frame_hex":hex(&raw),
            "identity_debug":format!("{:?}",request.identity()),"output_initialization":"zero_8_by_original_method",
            "purpose":"DeterministicReplay"}));
        let attempt = request.execute_local_forecast_native(GaussianPairwiseForecastPurposeV1::DeterministicReplay);
        let actual_output = attempt.result.as_ref().ok().map(|x| hex(&x.as_bytes()));
        // On a failure the old forecast API does not expose its local output.
        // Preserve that absence; never reconstruct a missing native return.
        append(&mut returns, &json!({"ordinal":ordinal,"kind":"FORECAST", "output_hex":actual_output,
            "input_after_hex":hex(request.as_bytes()),"frame_after_hex":hex(frame.as_bytes()),
            "model_after_hex":hex(&model),"identity_debug":format!("{:?}",attempt.identity),
            "result_debug":format!("{:?}",attempt.result),"elapsed_nanos":attempt.elapsed_nanos,
            "archive_sha256":attempt.admitted_archive_sha256}));
        assert_eq!(attempt.identity,*request.identity());
        assert_eq!(attempt.purpose,GaussianPairwiseForecastPurposeV1::DeterministicReplay);
        let forecast = attempt.result.unwrap();
        assert_eq!(forecast.positive_probability_bits(),expected_bits);
        assert_eq!(forecast.verify_request(&request),Ok(()));
        assert_eq!(request,before); assert_eq!(frame.as_bytes(),raw.as_slice()); ordinal += 1;
        for (index,fee) in [FeeAwareActFeeV1::Zero,FeeAwareActFeeV1::OneBasisPoint,
            FeeAwareActFeeV1::FiveBasisPoints,FeeAwareActFeeV1::TenBasisPoints,
            FeeAwareActFeeV1::FiftyBasisPoints].into_iter().enumerate() {
            let row=rows.iter().find(|r| r["ordinal"].as_u64()==Some(first+index as u64)).unwrap();
            let request = FeeAwareActRequestV1::from_forecast(&forecast,fee).unwrap();
            act(request,row,ordinal,Some(&forecast),&mut intents,&mut returns); ordinal += 1;
        }
    }
    assert_eq!(ordinal,43);
    write(&output.join("RESULT.json"), &json!({"schema":"fee-act.production.typed-result.r0",
        "actual_ACT_calls":40,"actual_forecast_calls":3,"records":43,
        "full_ACT_output_bytes":96,"new_samples":0,"owner_calls":0,
        "automatic_retries":0,"warmups":0}));
    File::open(output).unwrap().sync_all().unwrap();
}
