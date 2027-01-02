//! Validate HIA's complete stable permutations and adjacent lower-bound witnesses.
//! No host sorting, set construction, or replacement selection algorithm runs here.
use super::codec;
use codex_hepta_types::StableId;

pub(super) type Admission<T> = Result<T, &'static str>;

pub(super) fn zero(bytes: &[u8]) -> bool {
    bytes.iter().all(|byte| *byte == 0)
}
pub(super) fn permutation<T>(
    values: &[T],
    region: &[u8],
    id: impl Fn(&T) -> &StableId,
) -> Admission<Vec<usize>> {
    if values.len() > 32 || region.len() != 128 || !zero(&region[values.len() * 4..]) {
        return Err("snapshot permutation extent");
    }
    let mut seen = [false; 32];
    let mut order = Vec::with_capacity(values.len());
    for rank in 0..values.len() {
        let value = codec::index(region, rank * 4)
            .checked_sub(1)
            .ok_or("snapshot zero source index")?;
        let value = usize::try_from(value).map_err(|_| "snapshot source index conversion")?;
        if value >= values.len() || seen[value] {
            return Err("snapshot incomplete or repeated permutation");
        }
        seen[value] = true;
        order.push(value);
    }
    for pair in order.windows(2) {
        let left = id(&values[pair[0]]);
        let right = id(&values[pair[1]]);
        if left > right || (left == right && pair[0] >= pair[1]) {
            return Err("snapshot stable canonical order");
        }
    }
    Ok(order)
}
pub(super) fn membership<T>(
    values: &[T],
    order: &[usize],
    key: &StableId,
    bound: u32,
    id: impl Fn(&T) -> &StableId,
) -> Admission<bool> {
    let bound = usize::try_from(bound).map_err(|_| "snapshot lower-bound conversion")?;
    if bound > order.len()
        || (bound > 0 && id(&values[order[bound - 1]]) >= key)
        || (bound < order.len() && id(&values[order[bound]]) < key)
    {
        return Err("snapshot lower-bound neighbors");
    }
    Ok(bound < order.len() && id(&values[order[bound]]) == key)
}
pub(super) fn move_values<T>(values: Vec<T>, order: &[usize]) -> Admission<Vec<T>> {
    if values.len() != order.len() {
        return Err("snapshot move extent");
    }
    let mut values: Vec<Option<T>> = values.into_iter().map(Some).collect();
    let mut moved = Vec::with_capacity(order.len());
    for index in order {
        let value = values
            .get_mut(*index)
            .and_then(Option::take)
            .ok_or("snapshot move source")?;
        moved.push(value);
    }
    if values.iter().any(Option::is_some) {
        return Err("snapshot unconsumed object");
    }
    Ok(moved)
}
