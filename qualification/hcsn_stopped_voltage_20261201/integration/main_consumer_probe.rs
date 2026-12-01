use codex_hepta_bellman_operator::{LoadedTabularOperatorV1, TabularPayloadError, TabularPayloadPinV1};
use codex_hepta_types::{Digest32, Generation};

fn main() {
    let args: Vec<_> = std::env::args_os().collect();
    let bytes = std::fs::read(&args[1]).expect("read candidate from isolated producer");
    let pin: Digest32 = std::fs::read_to_string(&args[2])
        .expect("read separately captured producer digest").trim().parse().expect("parse digest");
    assert_eq!(pin, Digest32::of_bytes(&bytes));
    // The negative decoder test has no selection authority. Only the content
    // hash is consumed before the actual tabular decoder rejects the format.
    let request = TabularPayloadPinV1 {
        payload_digest: pin,
        artifact_digest: Digest32::ZERO,
        objective_digest: Digest32::ZERO,
        dataset_digest: Digest32::ZERO,
        sensor_core_digest: Digest32::ZERO,
        training_profile_digest: Digest32::ZERO,
        generation: Generation::new(2).expect("generation"),
    };
    let actual = LoadedTabularOperatorV1::from_pinned_payload(&bytes, &request);
    assert_eq!(actual.unwrap_err(), TabularPayloadError::Encoding);
    println!("bytes={} digest={} decoder=Encoding prediction_calls=0", bytes.len(), pin);
}
