//! Complete echo and permutation constraints, without a host sorting fallback.
use super::codec;
use std::cmp::Ordering;

pub(super) struct Reply<'a> {
    pub(super) header: [u64; 8],
    pub(super) body: &'a [u8],
}
pub(super) fn open<'a>(source: &[u8], output: &'a [u8]) -> Result<Reply<'a>, &'static str> {
    if source.len() < 16 {
        return Err("source header");
    }
    let operation = usize::try_from(codec::word(source, 8)).map_err(|_| "operation conversion")?;
    if operation >= codec::INPUT.len()
        || source.len() != codec::INPUT[operation]
        || output.len() != codec::OUTPUT[operation]
    {
        return Err("reply extent");
    }
    let header = std::array::from_fn(|index| codec::word(output, index * 8));
    if header[0] != 1
        || header[1] != operation as u64
        || header[7] != 0
        || output[64..64 + source.len()] != *source
    {
        return Err("reply source binding");
    }
    Ok(Reply {
        header,
        body: &output[64 + source.len()..],
    })
}
pub(super) fn zero(bytes: &[u8]) -> bool {
    bytes.iter().all(|value| *value == 0)
}
pub(super) fn permutation(
    bytes: &[u8],
    count: usize,
    capacity: usize,
    compare: impl Fn(usize, usize) -> Ordering,
) -> Result<Vec<usize>, &'static str> {
    if count > capacity || bytes.len() != capacity * 8 || !zero(&bytes[count * 8..]) {
        return Err("permutation extent");
    }
    let mut seen = vec![false; count];
    let mut result: Vec<usize> = Vec::with_capacity(count);
    for ordinal in 0..count {
        let encoded = codec::word(bytes, ordinal * 8);
        let index = encoded
            .checked_sub(1)
            .and_then(|value| usize::try_from(value).ok())
            .filter(|value| *value < count)
            .ok_or("permutation index")?;
        if seen[index] {
            return Err("permutation duplicate");
        }
        if let Some(&previous) = result.last() {
            let ordering = compare(previous, index);
            if ordering == Ordering::Greater || (ordering == Ordering::Equal && previous >= index) {
                return Err("permutation canonical order");
            }
        }
        seen[index] = true;
        result.push(index);
    }
    Ok(result)
}
pub(super) fn move_values<T>(values: Vec<T>, order: &[usize]) -> Result<Vec<T>, &'static str> {
    if values.len() != order.len() {
        return Err("object movement extent");
    }
    let mut source: Vec<Option<T>> = values.into_iter().map(Some).collect();
    order
        .iter()
        .map(|&index| {
            source
                .get_mut(index)
                .and_then(Option::take)
                .ok_or("object movement index")
        })
        .collect()
}
