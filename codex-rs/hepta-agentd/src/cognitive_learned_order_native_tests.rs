use pretty_assertions::assert_eq;

use super::*;

fn scored(values: &[i64]) -> Vec<(usize, i64)> {
    values.iter().copied().enumerate().collect()
}

fn reply(values: &[u64]) -> Vec<u8> {
    values
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect()
}

#[test]
fn native_order_preserves_signed_extremes_and_stable_ties() {
    let values = scored(&[i64::MIN, i64::MAX, -1, 0, i64::MAX, i64::MIN, 0]);
    let before = values.clone();
    assert_eq!(order(&values).unwrap(), vec![1, 4, 3, 6, 2, 0, 5]);
    assert_eq!(values, before);
}

#[test]
fn native_order_accepts_empty_and_maximum_original_profile() {
    assert_eq!(order(&[]).unwrap(), Vec::<usize>::new());
    for value in [i64::MIN, -1, 0, i64::MAX] {
        let input = scored(&vec![value; MAX_CANDIDATES]);
        assert_eq!(
            order(&input).unwrap(),
            (0..MAX_CANDIDATES).collect::<Vec<_>>()
        );
    }
}

#[test]
fn native_order_rejects_excess_or_nonoriginal_indices() {
    assert!(order(&scored(&vec![0; MAX_CANDIDATES + 1])).is_err());
    assert!(order(&[(1, 0)]).is_err());
    assert!(order(&[(0, 0), (0, 1)]).is_err());
    assert!(order(&[(0, 0), (usize::MAX, 1)]).is_err());
}

#[test]
fn native_reply_requires_exact_length_version_and_count() {
    for raw in [
        reply(&[0, 0]),
        reply(&[2, 0]),
        reply(&[1, 1]),
        reply(&[1, u64::MAX]),
    ] {
        assert!(decode_order(&raw, /*count*/ 0).is_err());
    }
    let valid = reply(&[1, 2, 1, 0]);
    for length in 0..valid.len() {
        assert!(decode_order(&valid[..length], /*count*/ 2).is_err());
    }
    let mut extra = valid.clone();
    extra.push(0);
    assert!(decode_order(&extra, /*count*/ 2).is_err());
    assert!(decode_order(&valid, /*count*/ 1).is_err());
    assert!(decode_order(&valid, MAX_CANDIDATES + 1).is_err());
    assert_eq!(decode_order(&valid, /*count*/ 2).unwrap(), vec![1, 0]);
}

#[test]
fn native_reply_rejects_duplicates_and_full_width_out_of_range_indices() {
    for indices in [[0, 0], [1, 1], [0, 2], [u64::MAX, 1]] {
        assert!(decode_order(&reply(&[1, 2, indices[0], indices[1]]), /*count*/ 2).is_err());
    }
    assert_eq!(
        decode_order(&reply(&[1, 0]), /*count*/ 0).unwrap(),
        Vec::<usize>::new()
    );
}

#[test]
fn native_reply_admission_rejects_reversed_signed_scores() {
    for scores in [[i64::MIN, i64::MAX], [-1, 0], [0, i64::MAX]] {
        let input = scored(&scores);
        let before = input.clone();
        let result = order_with(&input, |_, output, _| {
            output.copy_from_slice(&reply(&[1, 2, 0, 1]));
            Ok(output.len() as u32)
        });
        assert_eq!(
            result,
            Err("native learned ordering violated signed score or stable tie order".to_owned()),
        );
        assert_eq!(input, before);
    }
}

#[test]
fn native_reply_admission_rejects_reversed_original_ties() {
    for score in [i64::MIN, -1, 0, i64::MAX] {
        let input = scored(&[score, score]);
        let before = input.clone();
        let result = order_with(&input, |_, output, _| {
            output.copy_from_slice(&reply(&[1, 2, 1, 0]));
            Ok(output.len() as u32)
        });
        assert_eq!(
            result,
            Err("native learned ordering violated signed score or stable tie order".to_owned()),
        );
        assert_eq!(input, before);
    }
}
