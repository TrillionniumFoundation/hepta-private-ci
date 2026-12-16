use std::collections::BTreeSet;

use codex_hepta_types::FixedQ32;

use crate::AtomPrecedenceV1;
use crate::ConstraintAtomV1;
use crate::FeasibilityOutcomeV1;
use crate::FeasibleAssignmentV1;
use crate::IdentityValueV1;
use crate::RegisteredDomainV1;
use crate::RegisteredGrammarV1;

pub(super) enum Reply {
    NeedOracle,
    OracleComplete,
    Outcome(FeasibilityOutcomeV1),
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, ()> {
    Ok(u64::from_le_bytes(
        bytes
            .get(offset..offset + 8)
            .ok_or(())?
            .try_into()
            .map_err(|_| ())?,
    ))
}

pub(super) fn decode(
    registry: &RegisteredGrammarV1,
    atoms: &[ConstraintAtomV1],
    source: &[u8],
    output: &[u8],
    width: u32,
    calls: u16,
) -> Result<Reply, ()> {
    let data = output
        .get(..usize::try_from(width).map_err(|_| ())?)
        .ok_or(())?;
    if data.len() < 64
        || word(data, 0)? != 1
        || word(data, 24)? != u64::from(calls)
        || word(data, 32)? != registry.axes.len() as u64
        || word(data, 40)? != atoms.len() as u64
        || word(data, 56)? != source.len() as u64
    {
        return Err(());
    }
    let status = word(data, 8)?;
    let reason = word(data, 16)?;
    let count = usize::try_from(word(data, 48)?).map_err(|_| ())?;
    match status {
        0 | 1 if reason == 0 && count == 0 && data.len() == 64 => Ok(if status == 0 {
            Reply::NeedOracle
        } else {
            Reply::OracleComplete
        }),
        2 if reason == 0
            && count == registry.axes.len()
            && count <= 256
            && data.len() == 64 + count * 32 =>
        {
            assignment(registry, source, data)
                .map(|assignment| Reply::Outcome(FeasibilityOutcomeV1::Feasible(assignment)))
        }
        3 | 4 if count <= atoms.len() && count <= 256 && data.len() == 64 + count * 8 => {
            disposition(atoms, data, status, reason, count).map(Reply::Outcome)
        }
        _ => Err(()),
    }
}

fn assignment(
    registry: &RegisteredGrammarV1,
    source: &[u8],
    data: &[u8],
) -> Result<FeasibleAssignmentV1, ()> {
    let mut domains = registry.axes.clone();
    let mut required_actions = BTreeSet::new();
    let mut unforced_actions = BTreeSet::new();
    for (index, (id, axis)) in domains.iter_mut().enumerate() {
        let offset = 64 + index * 32;
        let first = word(data, offset)?;
        let second = word(data, offset + 8)?;
        if word(data, offset + 16)? != 0 || word(data, offset + 24)? != 0 {
            return Err(());
        }
        match &mut axis.domain {
            RegisteredDomainV1::Scalar { lower, upper } => {
                let next_lower = FixedQ32::from_raw(first as i64);
                let next_upper = FixedQ32::from_raw(second as i64);
                if next_lower < *lower || next_upper > *upper || next_lower > next_upper {
                    return Err(());
                }
                *lower = next_lower;
                *upper = next_upper;
            }
            RegisteredDomainV1::Enumeration(values) => {
                let length = values.len();
                if length == 0 || length > 128 {
                    return Err(());
                }
                let mask = u128::from(first) | (u128::from(second) << 64);
                if mask == 0 || mask & !(u128::MAX >> (128 - length)) != 0 {
                    return Err(());
                }
                *values = values
                    .iter()
                    .enumerate()
                    .filter(|(index, _)| mask & (1_u128 << index) != 0)
                    .map(|(_, value)| value.clone())
                    .collect();
            }
            RegisteredDomainV1::Action => {
                if first > 1 || second > 1 || first + second > 1 {
                    return Err(());
                }
                if first == 1 {
                    required_actions.insert(id.clone());
                }
                if second == 1 {
                    unforced_actions.insert(id.clone());
                }
            }
            RegisteredDomainV1::ImmutableIdentity(value) => {
                let expected = match value {
                    IdentityValueV1::Scope(_) => word(source, 128 + index * 64 + 24)?,
                    IdentityValueV1::Generation(generation) => *generation,
                };
                if first != expected || second != 0 {
                    return Err(());
                }
            }
        }
    }
    Ok(FeasibleAssignmentV1 {
        domains,
        required_actions,
        unforced_actions,
    })
}

fn disposition(
    atoms: &[ConstraintAtomV1],
    data: &[u8],
    status: u64,
    reason: u64,
    count: usize,
) -> Result<FeasibilityOutcomeV1, ()> {
    let mut selected = Vec::with_capacity(count);
    let mut seen = BTreeSet::new();
    for index in 0..count {
        let position = usize::try_from(word(data, 64 + index * 8)?).map_err(|_| ())?;
        let atom = atoms.get(position).ok_or(())?;
        if !seen.insert(position) {
            return Err(());
        }
        selected.push(atom);
    }
    if status == 3 {
        if reason != 0
            || selected.is_empty()
            || selected
                .iter()
                .any(|atom| atom.precedence == AtomPrecedenceV1::Soft)
            || !selected.windows(2).all(|pair| {
                (pair[0].precedence, &pair[0].axis, &pair[0].id)
                    < (pair[1].precedence, &pair[1].axis, &pair[1].id)
            })
        {
            return Err(());
        }
        return Ok(FeasibilityOutcomeV1::Infeasible {
            inclusion_minimal_conflicting_ids: selected
                .iter()
                .map(|atom| atom.id.clone())
                .collect(),
        });
    }
    let reason = match (reason, count) {
        (1, 0) => "pilot count bound",
        (2, 0) => "invalid registered interval",
        (3, 0) => "invalid registered enum",
        (4, 0) => "invalid registered profile",
        (5, 1) => "duplicate atom identity",
        (6, 1) => "enum atom count bound",
        (7, 0) => "pilot payload bound",
        (8, 1..) if selected.windows(2).all(|pair| pair[0].id < pair[1].id) => {
            "unregistered or unsupported atom"
        }
        _ => return Err(()),
    };
    Ok(FeasibilityOutcomeV1::Unsupported {
        reason,
        atom_ids: selected.iter().map(|atom| atom.id.clone()).collect(),
    })
}
