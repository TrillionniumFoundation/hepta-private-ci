use super::*;
use pretty_assertions::assert_eq;

#[test]
fn trust_policy_byte_parser_preserves_the_original_durable_input_bound() {
    let trust = policy(&key(41), &key(43));
    let mut bytes = trust.to_json_bytes().expect("canonical trust policy");
    let read_bound = crate::durable::MAX_SMALL_FILE_BYTES;
    assert!(bytes.len() < read_bound);
    bytes.resize(read_bound, b' ');

    let decoded = CellSplitTargetHostEvidenceTrustPolicyV1::from_json_bytes(&bytes)
        .expect("valid policy at the original byte bound");
    assert_eq!(decoded.host_keys, trust.host_keys);
    assert_eq!(decoded.observer_keys, trust.observer_keys);

    bytes.push(b' ');
    assert!(matches!(
        CellSplitTargetHostEvidenceTrustPolicyV1::from_json_bytes(&bytes),
        Err(CellSplitTargetHostEvidenceErrorV1::Invalid(reason))
            if reason == "target-host trust policy exceeds its read bound"
    ));
}
