//! Requires a separately pinned private fixture extracted from the retained
//! E64 ZIP. The ignored status is explicit: ordinary unit tests do not claim
//! that the original vectors were available or that this check ran.

use std::fs::File;
use std::io::Read;
use std::path::Path;

use pretty_assertions::assert_eq;
use serde_json::Value;

use super::*;

const E64_REV: &str = "f9972ac22e696a105c482202646979e33e4b5a1e";
const ARCHIVE_SHA: &str = "bf8aec643d9de8058c22e4c51fc26481d1ee0b33ffd6eb31c756e5aa2797b3fd";
const E64_LOCK: &str = "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623";
const WORKER_SHA: &str = "02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79";
const WIRE_ORDER: [&str; 4] = ["text", "image", "audio", "video"];
const STEM_ORDER: [&str; 4] = ["text", "audio", "image", "video"];

fn hex(raw: &[u8]) -> String {
    raw.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn unhex(value: &str, expected_bytes: usize) -> Vec<u8> {
    assert_eq!(value.len(), expected_bytes * 2);
    assert!(
        value
            .bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
    );
    value
        .as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            let digit = |c: u8| if c <= b'9' { c - b'0' } else { c - b'a' + 10 };
            (digit(pair[0]) << 4) | digit(pair[1])
        })
        .collect()
}

fn text(value: &Value) -> &str {
    match value.as_str() {
        Some(value) => value,
        None => panic!("expected a string in the pinned fixture"),
    }
}

fn array(value: &Value) -> &[Value] {
    match value.as_array() {
        Some(value) => value,
        None => panic!("expected an array in the pinned fixture"),
    }
}

fn integer(value: &Value) -> i64 {
    match value.as_i64() {
        Some(value) => value,
        None => panic!("expected an integer in the pinned fixture"),
    }
}

fn verify_pin(body: &[u8], value: &Value) {
    assert_eq!(integer(&value["bytes"]), body.len() as i64);
    assert_eq!(
        text(&value["sha256"]),
        hex(Digest32::of_bytes(body).as_array())
    );
}

fn read_fixture() -> (Value, String) {
    let path = must(std::env::var("HEPTA_E64_UNIT_FIXTURE"));
    let expected = must(std::env::var("HEPTA_E64_UNIT_FIXTURE_SHA256"));
    let _ = unhex(&expected, /*expected_bytes*/ 32);
    let path = Path::new(&path);
    assert!(path.is_absolute());
    assert_eq!(must(path.canonicalize()), path.to_path_buf());
    let file = must(File::open(path));
    assert!(must(file.metadata()).is_file());
    assert!(must(file.metadata()).len() <= 1_048_576);
    let mut body = Vec::new();
    must(file.take(/*limit*/ 1_048_577).read_to_end(&mut body));
    assert!(body.len() <= 1_048_576);
    assert_eq!(hex(Digest32::of_bytes(&body).as_array()), expected);
    (must(serde_json::from_slice(&body)), expected)
}

#[test]
#[ignore = "requires the original E64 private ZIP fixture and its accepted whole SHA256"]
fn saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet() {
    let (fixture, fixture_sha) = read_fixture();
    assert_eq!(
        text(&fixture["schema"]),
        "hepta.e64.saved-unit-f32le-fixture.v1"
    );
    assert_eq!(text(&fixture["archive"]["sha256"]), ARCHIVE_SHA);
    assert_eq!(integer(&fixture["archive"]["bytes"]), 1_747_280);
    assert_eq!(text(&fixture["model_revision"]), E64_REV);
    assert_eq!(text(&fixture["runtime_lock_sha256"]), E64_LOCK);
    assert_eq!(text(&fixture["worker_sha256"]), WORKER_SHA);
    assert_eq!(text(&fixture["wire_dtype"]), "F32LE");
    assert_eq!(text(&fixture["selected_tensor"]), "masked_mean_l2_unit");
    assert_eq!(fixture["bank_shape"], serde_json::json!([16, 4, 768]));
    assert_eq!(fixture["wire_order"], serde_json::json!(WIRE_ORDER));
    assert_eq!(fixture["new_encoder_forwards"], 0);
    assert_eq!(fixture["learned_projection_provided"], false);
    let packets = array(&fixture["packets"]);
    assert_eq!(packets.len(), 16);

    // Fixed test transform, not a learned adapter: both rows touch all 768
    // coordinates. |output| <= 768*8/1024 = 6 for any admitted Q24 input.
    // There is no identity/truncation masquerading as learned projection.
    let test_weights: Vec<i64> = (0..768)
        .map(|_| Q / 1024)
        .chain((0..768).map(|i| if i % 2 == 0 { Q / 1024 } else { -Q / 1024 }))
        .collect();
    let stem = must(MultimodalStemProjectionV1::new(
        gen1(),
        STEM_ORDER
            .iter()
            .map(|name| {
                test_projector(
                    name,
                    /*width*/ 768,
                    /*output_width*/ 2,
                    test_weights.clone(),
                )
            })
            .collect(),
    ));
    let tensor = id("e64.masked-mean-l2-unit.f32le");
    let source_model = Digest32::of_bytes(
        format!("google/embeddinggemma-2@{E64_REV};runtime-lock={E64_LOCK}").as_bytes(),
    );
    let source_contract = Digest32::of_bytes(
        b"e64.saved-unit.v1;F32LE;rank1=768;wire=text,image,audio,video;all-coordinates;scale=1",
    );
    let binding = must(MultimodalF32BindingV1::new(
        &stem,
        source_model,
        source_contract,
        Fixture::encoder(),
        STEM_ORDER
            .iter()
            .map(|name| ModalityF32SpecV1 {
                modality_id: id(name),
                tensor_id: tensor.clone(),
            })
            .collect(),
    ));
    let mut owner = owner(CaptureDriver::default());
    let mut verified_words = 0_usize;
    for (packet_index, packet) in packets.iter().enumerate() {
        assert_eq!(integer(&packet["packet_index"]), packet_index as i64);
        let vectors = array(&packet["vectors"]);
        assert_eq!(vectors.len(), 4);
        let mut bytes = Vec::new();
        let mut references = Vec::new();
        for (mode, vector) in WIRE_ORDER.iter().zip(vectors) {
            assert_eq!(text(&vector["modality"]), *mode);
            let body = unhex(
                text(&vector["unit_f32le_hex"]),
                /*expected_bytes*/ 3072,
            );
            verify_pin(&body, &vector["unit"]);
            let expected: Vec<_> = array(&vector["expected_q24"]).iter().map(integer).collect();
            assert_eq!(expected.len(), 768);
            for (chunk, &wanted) in body.chunks_exact(4).zip(&expected) {
                let bits = u32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]);
                assert_eq!(must(f32_word_to_q24_v1(bits)), wanted);
                verified_words += 1;
            }
            bytes.push(body);
            references.push(expected);
        }
        verify_pin(&bytes.concat(), &packet["embedding"]);
        let names: Vec<_> = WIRE_ORDER.iter().map(|name| id(name)).collect();
        let inputs: Vec<_> = names
            .iter()
            .zip(&bytes)
            .map(|(name, body)| ModalityF32InputV1 {
                modality_id: name,
                tensor_id: &tensor,
                shape: &[768],
                values_f32le: body,
            })
            .collect();
        let request = MultimodalF32RequestV1 {
            generation: gen1(),
            source_model_digest: source_model,
            source_contract_digest: source_contract,
            inputs: &inputs,
        };
        let batch = must(binding.encode_for_cells(
            &mut owner,
            id(&format!("test-packet:{packet_index}")),
            &stem,
            &request,
            &[id("test-cell:a"), id("test-cell:b")],
        ));
        let mut expected = Vec::new();
        for name in STEM_ORDER {
            let Some(slot) = WIRE_ORDER.iter().position(|mode| *mode == name) else {
                panic!("test modality map missing");
            };
            let values = &references[slot];
            expected.push(values.iter().sum::<i64>() / 1024);
            expected.push(
                values
                    .iter()
                    .enumerate()
                    .map(|(i, &x)| if i % 2 == 0 { x } else { -x })
                    .sum::<i64>()
                    / 1024,
            );
        }
        expected.extend([0; 4]);
        assert_eq!(batch.input().stem().missing_mask(), 0);
        assert_eq!(
            batch.input().stem().feature_vector_q24(),
            expected.as_slice()
        );
        assert_eq!(
            batch.batch().features().feature_vector_q24(),
            expected.as_slice()
        );
    }
    assert_eq!(verified_words, 49_152);

    // A real raw pooled vector must not enter the scale-one numeric path.
    // This deliberate mislabelling checks the range gate beyond metadata.
    let raw = &fixture["first_raw"];
    assert_eq!(text(&raw["modality"]), "text");
    let raw_bytes = unhex(text(&raw["f32le_hex"]), /*expected_bytes*/ 3072);
    verify_pin(&raw_bytes, &raw["pin"]);
    let name = id("text");
    let inputs = [ModalityF32InputV1 {
        modality_id: &name,
        tensor_id: &tensor,
        shape: &[768],
        values_f32le: &raw_bytes,
    }];
    let request = MultimodalF32RequestV1 {
        generation: gen1(),
        source_model_digest: source_model,
        source_contract_digest: source_contract,
        inputs: &inputs,
    };
    let coordinate = must(usize::try_from(integer(&raw["first_bad_coordinate"])));
    let word = must(u32::try_from(integer(&raw["first_bad_word"])));
    assert_eq!(
        binding.encode_for_cells(
            &mut owner,
            id("test-raw-reject"),
            &stem,
            &request,
            &[id("test-cell:a")]
        ),
        Err(MultimodalF32Error::Word {
            modality: "text".into(),
            coordinate,
            word,
            cause: F32Q24InputError::OutOfRange,
        }),
    );
    assert_eq!(owner.into_driver().calls, 16);
    println!(
        "{}",
        serde_json::json!({
            "schema": "hepta.e64.saved-unit-seam-check.v1", "fixture_sha256": fixture_sha,
            "saved_packets": 16, "saved_unit_words_verified": verified_words,
            "test_driver_calls": 16, "new_neural_encoder_forwards": 0,
            "learned_projection_or_model_quality_established": false,
            "raw_pooled_scale_one_rejected": true,
        })
    );
}
