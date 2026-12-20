use super::*;
use serde_json::json;
use std::io::Write;

fn document() -> serde_json::Value {
    let digest = Digest32::of_bytes(b"selected feature pipeline").to_string();
    json!({
        "schema": "hepta.sequence-reader.head.v1", "cell_id": "reader",
        "encoder_digest": digest, "tokenizer_digest": digest, "normalizer_digest": digest,
        "quantization_digest": digest, "preprocessing_digest": digest, "adapter_digest": digest,
        "modality": "text", "attention": "causal", "query_q24": [16777216, 0],
        "key_q24": [0, 16777216], "value_q24": [16777216, 0],
        "local_q24": [0, 16777216], "bias_q24": 0
    })
}

fn file_for(bytes: &[u8]) -> File {
    let mut file = tempfile::tempfile().expect("file");
    file.write_all(bytes).expect("artifact");
    file
}

#[test]
fn artifact_bytes_and_semantic_parameters_have_distinct_stable_identities() {
    let bytes = serde_json::to_vec(&document()).expect("bytes");
    let spaced = serde_json::to_vec_pretty(&document()).expect("spaced bytes");
    let first =
        LoadedSequenceHeadV1::load(file_for(&bytes), Digest32::of_bytes(&bytes)).expect("head");
    let second =
        LoadedSequenceHeadV1::load(file_for(&spaced), Digest32::of_bytes(&spaced)).expect("head");
    assert_ne!(first.artifact_digest(), second.artifact_digest());
    assert_eq!(first.head(), second.head());
    let mut changed = document();
    changed["value_q24"] = json!([0, 16777216]);
    let changed = serde_json::to_vec(&changed).expect("changed parameters");
    let third =
        LoadedSequenceHeadV1::load(file_for(&changed), Digest32::of_bytes(&changed)).expect("head");
    assert_ne!(first.head().digest(), third.head().digest());
}

#[test]
fn selected_bytes_are_verified_and_loaded_parameters_do_not_reread_the_file() {
    let bytes = serde_json::to_vec(&document()).expect("bytes");
    let mut file = file_for(&bytes);
    let head = LoadedSequenceHeadV1::load(
        file.try_clone().expect("handle"),
        Digest32::of_bytes(&bytes),
    )
    .expect("load from zero");
    let original = Arc::clone(head.head());
    file.rewind().expect("rewind");
    file.write_all(b" ").expect("replace fixture byte");
    assert_eq!(head.head(), &original);
    assert!(matches!(
        LoadedSequenceHeadV1::load(file, Digest32::of_bytes(&bytes)),
        Err(SequenceArtifactErrorV1::ContentMismatch)
    ));
}

#[test]
fn strict_document_and_existing_numerical_head_validation_reject_invalid_artifacts() {
    let bytes = serde_json::to_string(&document()).expect("bytes");
    let duplicate = bytes.replacen('{', "{\"cell_id\":\"different\",", 1);
    let mut unknown = document();
    unknown["grant"] = json!("not permitted");
    for invalid in [
        duplicate.into_bytes(),
        serde_json::to_vec(&unknown).expect("unknown"),
    ] {
        assert!(matches!(
            LoadedSequenceHeadV1::load(file_for(&invalid), Digest32::of_bytes(&invalid)),
            Err(SequenceArtifactErrorV1::InvalidDocument)
        ));
    }
    let mut invalid = document();
    invalid["query_q24"] = json!([16777217, 0]);
    let invalid = serde_json::to_vec(&invalid).expect("range");
    assert!(matches!(
        LoadedSequenceHeadV1::load(file_for(&invalid), Digest32::of_bytes(&invalid)),
        Err(SequenceArtifactErrorV1::InvalidHead(
            SequenceReadErrorV3::InvalidHead
        ))
    ));
}

#[test]
fn exact_byte_limit_is_accepted_and_excess_or_nonregular_files_are_rejected() {
    let mut bytes = serde_json::to_vec(&document()).expect("bytes");
    bytes.resize(MAX_ARTIFACT_BYTES as usize, b' ');
    LoadedSequenceHeadV1::load(file_for(&bytes), Digest32::of_bytes(&bytes)).expect("exact limit");
    bytes.push(b' ');
    assert!(matches!(
        LoadedSequenceHeadV1::load(file_for(&bytes), Digest32::of_bytes(&bytes)),
        Err(SequenceArtifactErrorV1::TooLarge)
    ));
    #[cfg(unix)]
    {
        let directory = tempfile::tempdir().expect("directory");
        assert!(matches!(
            LoadedSequenceHeadV1::load(
                File::open(directory.path()).expect("directory handle"),
                Digest32::of_bytes(b"directory")
            ),
            Err(SequenceArtifactErrorV1::NotRegular)
        ));
    }
}
