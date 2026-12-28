//! Numeric codec coverage only; these values are not owner admission fixtures.
use std::collections::BTreeMap;

use super::super::FixedAnchorRidgeMemberV1;
use super::super::FixedAnchorRidgeSnapshotV1;
use super::*;
use crate::NumericObservationRidgeProfileV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_types::StableId;

#[test]
fn exact_i128_moments_exceeding_u64_survive_staged_file_roundtrip() {
    let id = |text: &str| StableId::new(text).unwrap();
    let profile = NumericObservationRidgeProfileV1::new(
        id("numeric-codec"),
        vec![id("x")],
        vec![id("a")],
        /*regularization_q24*/ 1 << 24,
    )
    .unwrap();
    let rows: Vec<_> = (0_u64..2048)
        .map(|index| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&index.to_be_bytes()),
            features_q24: vec![-(8 << 24)],
            targets_q24: vec![1 << 24],
        })
        .collect();
    let statistics = HeadStatisticsV1::from_rows(profile.contract().unwrap(), &rows).unwrap();
    assert!(statistics.gram_q48()[0] > i128::from(u64::MAX));
    assert!(statistics.rhs_q48()[0] < 0);
    let members = rows
        .iter()
        .enumerate()
        .map(|(index, row)| FixedAnchorRidgeMemberV1 {
            record_id: id(&format!("row-{index}")),
            event_digest: row.sample_id,
            sample_id: row.sample_id,
            values_digest: Digest32::of_bytes(b"numeric-only"),
        })
        .collect();
    let state = FixedAnchorStateInnerV1 {
        snapshot: FixedAnchorRidgeSnapshotV1 {
            parent_artifact_id: id("numeric-only-parent"),
            parent_manifest_digest: Digest32::of_bytes(b"manifest"),
            parent_head_digest: Digest32::of_bytes(b"head"),
            anchor: profile.prior_head().unwrap(),
            statistics,
            member_index_digest: Digest32::of_bytes(b"index"),
            members,
            source_entry_digests: Vec::new(),
            source_dataset_digests: Vec::new(),
        },
        rows: BTreeMap::new(),
        batches: Vec::new(),
    };
    let bytes = encode(&state).unwrap();
    let file = tempfile::tempfile().unwrap();
    write_staged(file.try_clone().unwrap(), &bytes).unwrap();
    let expected = FixedAnchorRidgeCheckpointV1 {
        bytes_digest: Digest32::of_bytes(&bytes),
        byte_count: bytes.len() as u64,
    };
    let restored = read_pinned(file, &expected).unwrap();
    assert_eq!(restored, bytes);
    let gram = state.snapshot.statistics.gram_q48();
    let rhs = state.snapshot.statistics.rhs_q48();
    let tail_bytes = 16 + (gram.len() + rhs.len()) * 16;
    let mut input = Reader::new(&restored[restored.len() - tail_bytes..]);
    for expected in [gram, rhs] {
        let count = usize::get(&mut input).unwrap();
        let actual: Vec<_> = (0..count)
            .map(|_| i128::from_be_bytes(input.take(16).unwrap().try_into().unwrap()))
            .collect();
        assert_eq!(actual, expected);
    }
    assert_eq!(input.remaining(), 0);
}

#[test]
fn short_huge_count_and_nonempty_staging_fail_without_overwrite() {
    let mut claims = HEADER.to_vec();
    claims.extend_from_slice(&u32::MAX.to_be_bytes());
    claims.push(0);
    assert!(matches!(decode_batches(&claims), Err(Error::Bounds)));
    let mut file = tempfile::tempfile().unwrap();
    file.write_all(b"retain-original").unwrap();
    assert!(write_staged(file.try_clone().unwrap(), b"replacement").is_err());
    file.rewind().unwrap();
    let mut actual = Vec::new();
    file.read_to_end(&mut actual).unwrap();
    assert_eq!(actual, b"retain-original");
}
