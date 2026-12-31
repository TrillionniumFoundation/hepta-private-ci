use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use crate::WorkControlV1;
use super::E;
use super::ResearchOccupancyModelV1;
use super::ResearchOccupancyRadiusV1;
use super::ResearchOccupancyRequestV1;
use super::charge;

/// Validate by subtraction, including every zero-occupancy row and padding cell.
/// No sum of unchecked input integers is formed.
pub(super) fn model(
    model: &ResearchOccupancyModelV1,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<Digest32, E> {
    charge(control, completed)?;
    let [n, y] = model.dimensions.map(usize::from);
    let [q, s] = model.bits;
    if !(1..=4).contains(&n) || !(1..=4).contains(&y)
        || !(1..=20).contains(&q) || s > 20
    {
        return Err(E::InvalidInput("occupancy dimension or bit width"));
    }
    let unit = 1_u64 << q;
    let mut hash = Digest32Builder::default();
    hash.update(b"hepta.occupancy.model-input.v1\0");
    hash.update(&model.dimensions);
    hash.update(&model.bits);
    let mut remaining = unit;
    for (i, value) in model.initial.iter().copied().enumerate() {
        charge(control, completed)?;
        if i >= n && value != 0 {
            return Err(E::InvalidInput("occupancy nonzero padding"));
        }
        remaining = remaining.checked_sub(value)
            .ok_or(E::InvalidInput("occupancy initial normalization"))?;
        hash.update(&value.to_be_bytes());
    }
    if remaining != 0 {
        return Err(E::InvalidInput("occupancy initial normalization"));
    }
    for i in 0..4 {
        let mut remaining = if i < n { unit } else { 0 };
        for j in 0..4 {
            for observation in 0..4 {
                charge(control, completed)?;
                let value = model.joint[i][j][observation];
                if (i >= n || j >= n || observation >= y) && value != 0 {
                    return Err(E::InvalidInput("occupancy nonzero padding"));
                }
                remaining = remaining.checked_sub(value)
                    .ok_or(E::InvalidInput("occupancy joint normalization"))?;
                hash.update(&value.to_be_bytes());
            }
        }
        if remaining != 0 {
            return Err(E::InvalidInput("occupancy joint normalization"));
        }
    }
    Ok(hash.finish())
}

pub(super) fn radii(
    request: &ResearchOccupancyRequestV1,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<([u64; 21], u32, Digest32), E> {
    let [n, y] = request.model.dimensions.map(usize::from);
    let radius_unit = 1_u64 << request.model.bits[1];
    let mut values = [0_u64; 21];
    let mut unknown = 0_u32;
    let mut hash = Digest32Builder::default();
    hash.update(b"hepta.occupancy.request.v1\0");
    hash.update(request.scope.digest.as_array());
    for (slot, value) in values.iter_mut().enumerate() {
        charge(control, completed)?;
        let (radius, active) = match slot {
            0 => (request.radii.initial, true),
            1..=4 => (request.radii.first[slot - 1], slot - 1 < n),
            _ => {
                let j = (slot - 5) / 4;
                let observation = (slot - 5) % 4;
                (request.radii.second[j][observation], j < n && observation < y)
            }
        };
        if !active && radius != ResearchOccupancyRadiusV1::Known(0) {
            return Err(E::InvalidInput("occupancy radius padding"));
        }
        let (tag, numerator) = match radius {
            ResearchOccupancyRadiusV1::Known(numerator) => (0_u8, numerator),
            ResearchOccupancyRadiusV1::Unknown => {
                unknown |= 1_u32 << slot;
                (1_u8, radius_unit)
            }
        };
        if numerator > radius_unit {
            return Err(E::InvalidInput("occupancy radius bound"));
        }
        *value = numerator;
        hash.update(&[tag]);
        hash.update(&numerator.to_be_bytes());
    }
    Ok((values, unknown, hash.finish()))
}

struct Arithmetic<'a> {
    control: &'a WorkControlV1,
    completed: &'a mut u64,
    counts: [u64; 2],
}
impl Arithmetic<'_> {
    fn multiply(&mut self, a: u64, b: u64) -> Result<u64, E> {
        charge(self.control, self.completed)?;
        self.counts[0] += 1;
        a.checked_mul(b).ok_or(E::Arithmetic)
    }
    fn add(&mut self, a: u64, b: u64) -> Result<u64, E> {
        charge(self.control, self.completed)?;
        self.counts[1] += 1;
        a.checked_add(b).ok_or(E::Arithmetic)
    }
}

/// Called only after complete model/radius validation under the same immutable request.
pub(super) fn contract(
    model: &ResearchOccupancyModelV1,
    values: [u64; 21],
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<(u64, u64, [u64; 2]), E> {
    let [n, y] = model.dimensions.map(usize::from);
    let unit = 1_u64 << model.bits[0];
    let denominator = 1_u64 << (2 * model.bits[0] + model.bits[1]);
    let mut arithmetic = Arithmetic { control, completed, counts: [0; 2] };
    let square = arithmetic.multiply(unit, unit)?;
    let initial = arithmetic.multiply(values[0], square)?;
    let mut first = 0;
    for i in 0..n {
        let term = arithmetic.multiply(model.initial[i], values[1 + i])?;
        first = arithmetic.add(first, term)?;
    }
    first = arithmetic.multiply(unit, first)?;
    let mut second = 0;
    for i in 0..n {
        for j in 0..n {
            for observation in 0..y {
                let mass = arithmetic.multiply(model.initial[i], model.joint[i][j][observation])?;
                let term = arithmetic.multiply(mass, values[5 + 4 * j + observation])?;
                second = arithmetic.add(second, term)?;
            }
        }
    }
    let partial = arithmetic.add(initial, first)?;
    let raw_z = arithmetic.add(partial, second)?;
    if raw_z >= (1_u64 << 62) {
        return Err(E::Arithmetic);
    }
    Ok((raw_z, denominator, arithmetic.counts))
}
