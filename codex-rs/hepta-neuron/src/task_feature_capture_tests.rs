//! Synthetic bit-preserving parser regressions, not actual CLIP captures.

use super::*;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

fn must<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("feature capture fixture: {error:?}"),
    }
}
fn hash(text: &str) -> String {
    Digest32::of_bytes(text.as_bytes()).to_string()
}
fn fixture() -> Value {
    let mut rows = Vec::new();
    let mut archive = Vec::new();
    for image in 0..4 {
        let class = if image < 2 { 3 } else { 5 };
        for prompt in 0..2 {
            let mut words = vec![0_u32; TASK_FEATURE_CAPTURE_WIDTH_V1];
            words[0] = (if prompt == 0 { 1.0_f32 } else { -1.0_f32 }).to_bits();
            words[1] = (-0.0_f32).to_bits();
            words[512] = (if class == 3 { 1.0_f32 } else { -1.0_f32 }).to_bits();
            words[1024] = (f32::from_bits(words[0]) * f32::from_bits(words[512])).to_bits();
            words[1536] = (f32::from_bits(words[0]) - f32::from_bits(words[512]))
                .abs()
                .to_bits();
            words[2048] = words[1024];
            for word in &words {
                archive.extend_from_slice(&word.to_le_bytes());
            }
            rows.push(json!({
                "sample_id":format!("sample:{image}:{prompt}"),
                "source_digest":hash(&format!("source:{image}:{prompt}")),
                "image_group_sha256":hash(&format!("image:{image}")),
                "feature_archive_digest":"",
                "source_record_index":image,
                "image_class":class, "prompt_index":prompt,
                "target_class":u8::from(class == [3, 5][prompt]),
                "present_mask":3, "feature_words_bits":words,
            }));
        }
    }
    let archive = Digest32::of_bytes(&archive).to_string();
    for row in &mut rows {
        row["feature_archive_digest"] = json!(archive);
    }
    let mut value = json!({
        "schema":"hepta.native-task-loss.features.v1","split":"training",
        "task_id":"cat-dog-image-text-match-v1",
        "feature_identity":{
            "encoder_sha256":hash("synthetic-encoder"),"checkpoint_revision":"a".repeat(40),
            "preprocess_sha256":hash("synthetic-preprocess"),"generation":1,
            "scope_id":"synthetic-capture-tests","purpose":"qualification","revocation_epoch":0
        },
        "feature_layout":LAYOUT,"encoder_dimension":512,"feature_width":2049,"task_count":2,
        "source_batch_name":"data_batch_1","source_batch_sha256":hash("batch1"),
        "source_archive_sha256":hash("archive"),"producer_recipe_sha256":hash("recipe"),
        "feature_archive_digest":archive,"prompts":PROMPTS,"rows":rows,
    });
    // Both fields are externally pinned; this fixture does not claim a producer receipt.
    value["feature_identity"]["generation"] = json!(1);
    value
}
fn parse(value: &Value) -> Result<TaskFeatureCaptureV1, TaskFeatureCaptureErrorV1> {
    let bytes = must(serde_json::to_vec(value));
    TaskFeatureCaptureV1::from_json(&bytes, Digest32::of_bytes(&bytes))
}

#[test]
fn preserves_exact_words_and_binds_labels_order_and_split() {
    let value = fixture();
    let parsed = must(parse(&value));
    assert_eq!(parsed.split(), TaskFeatureCaptureSplitV1::Training);
    let expected: Vec<Vec<u32>> = must(serde_json::from_value(json!(
        value["rows"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|row| row["feature_words_bits"].clone())
            .collect::<Vec<_>>()
    )));
    let actual: Vec<Vec<u32>> = parsed
        .rows()
        .iter()
        .map(|row| row.feature_words().iter().map(|x| x.to_bits()).collect())
        .collect();
    assert_eq!(actual, expected);
    assert_eq!(
        parsed.rows()[0].feature_words()[1].to_bits(),
        (-0.0_f32).to_bits()
    );
    assert_eq!(
        parsed
            .rows()
            .iter()
            .map(super::TaskFeatureCaptureRowV1::target_class)
            .collect::<Vec<_>>(),
        vec![1, 0, 1, 0, 0, 1, 0, 1]
    );
}

#[test]
fn whole_json_pin_precedes_parsing_and_feature_archive_is_separate() {
    let mut value = fixture();
    let bytes = must(serde_json::to_vec(&value));
    assert_eq!(
        TaskFeatureCaptureV1::from_json(&bytes, Digest32::of_bytes(b"wrong")).err(),
        Some(TaskFeatureCaptureErrorV1::Digest)
    );
    value["rows"][0]["feature_words_bits"][0] = json!(0);
    assert_eq!(
        parse(&value).err(),
        Some(TaskFeatureCaptureErrorV1::Archive)
    );
}

#[test]
fn rejects_duplicate_keys_unknown_fields_and_out_of_range_array() {
    let value = fixture();
    let mut bytes = must(serde_json::to_vec(&value));
    bytes.pop();
    bytes.extend_from_slice(b",\"task_count\":2}");
    assert_eq!(
        TaskFeatureCaptureV1::from_json(&bytes, Digest32::of_bytes(&bytes)).err(),
        Some(TaskFeatureCaptureErrorV1::Json)
    );
    let mut value = fixture();
    value["unknown"] = json!(0);
    assert_eq!(parse(&value).err(), Some(TaskFeatureCaptureErrorV1::Json));
    let mut value = fixture();
    must(
        value["rows"][0]["feature_words_bits"]
            .as_array_mut()
            .ok_or("words array"),
    )
    .push(json!(0));
    assert_eq!(parse(&value).err(), Some(TaskFeatureCaptureErrorV1::Json));
}

#[test]
fn rejects_wrong_target_mask_nonfinite_or_split_batch_pair() {
    for (field, replacement, expected) in [
        (
            "target_class",
            json!(0),
            TaskFeatureCaptureErrorV1::Contract,
        ),
        (
            "present_mask",
            json!(1),
            TaskFeatureCaptureErrorV1::Contract,
        ),
    ] {
        let mut value = fixture();
        value["rows"][0][field] = replacement;
        assert_eq!(parse(&value).err(), Some(expected));
    }
    let mut value = fixture();
    value["rows"][0]["feature_words_bits"][0] = json!(f32::INFINITY.to_bits());
    assert_eq!(
        parse(&value).err(),
        Some(TaskFeatureCaptureErrorV1::Feature)
    );
    let mut value = fixture();
    value["split"] = json!("validation");
    assert_eq!(
        parse(&value).err(),
        Some(TaskFeatureCaptureErrorV1::Contract)
    );
}

#[test]
fn rejects_reordered_duplicate_or_inconsistent_image_groups() {
    let mut value = fixture();
    must(value["rows"].as_array_mut().ok_or("rows array")).swap(0, 1);
    assert_eq!(parse(&value).err(), Some(TaskFeatureCaptureErrorV1::Group));
    let mut value = fixture();
    value["rows"][2]["sample_id"] = value["rows"][0]["sample_id"].clone();
    assert_eq!(parse(&value).err(), Some(TaskFeatureCaptureErrorV1::Source));
    let mut value = fixture();
    value["rows"][2]["image_group_sha256"] = value["rows"][0]["image_group_sha256"].clone();
    assert_eq!(parse(&value).err(), Some(TaskFeatureCaptureErrorV1::Group));
}

#[test]
fn file_cap_is_checked_before_hash_or_json_work() {
    let bytes = vec![b' '; TASK_FEATURE_CAPTURE_MAX_BYTES_V1 + 1];
    assert_eq!(
        TaskFeatureCaptureV1::from_json(&bytes, Digest32::of_bytes(b"pin")).err(),
        Some(TaskFeatureCaptureErrorV1::Bounds)
    );
    let mut value = fixture();
    value["feature_identity"]["scope_id"] = json!("x".repeat(129));
    assert_eq!(
        parse(&value).err(),
        Some(TaskFeatureCaptureErrorV1::Identity)
    );
}
