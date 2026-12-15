//! Bounded role assignment. A frame only removes identities it inserted.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

pub(crate) const DEFAULT_ASSIGNMENT_BUDGET: usize = 100_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct AssignmentBudgetExceeded;

pub(crate) fn distinct_identity_assignment<R: Copy + Ord>(
    roles: &[R],
    identities: &BTreeMap<R, BTreeSet<(String, String)>>,
    mut budget: usize,
) -> Result<bool, AssignmentBudgetExceeded> {
    if roles.is_empty() || roles.iter().collect::<BTreeSet<_>>().len() != roles.len() {
        return Ok(false);
    }
    let mut ordered = roles.to_vec();
    ordered.sort_by_key(|role| identities.get(role).map_or(0, BTreeSet::len));
    if ordered
        .iter()
        .any(|role| identities.get(role).is_none_or(BTreeSet::is_empty))
    {
        return Ok(false);
    }
    let mut principals = BTreeSet::new();
    let mut keys = BTreeSet::new();
    for (principal, key) in ordered
        .iter()
        .filter_map(|role| identities.get(role))
        .flatten()
    {
        principals.insert(principal.as_str());
        keys.insert(key.as_str());
    }
    if principals.len() < roles.len() || keys.len() < roles.len() {
        return Ok(false);
    }
    search(
        /*index*/ 0,
        &ordered,
        identities,
        &mut BTreeSet::new(),
        &mut BTreeSet::new(),
        &mut budget,
    )
}

fn search<'a, R: Copy + Ord>(
    index: usize,
    roles: &[R],
    identities: &'a BTreeMap<R, BTreeSet<(String, String)>>,
    principals: &mut BTreeSet<&'a str>,
    keys: &mut BTreeSet<&'a str>,
    budget: &mut usize,
) -> Result<bool, AssignmentBudgetExceeded> {
    if index == roles.len() {
        return Ok(true);
    }
    let Some(options) = identities.get(&roles[index]) else {
        return Ok(false);
    };
    for (principal, key) in options {
        *budget = budget.checked_sub(1).ok_or(AssignmentBudgetExceeded)?;
        if principals.contains(principal.as_str()) || keys.contains(key.as_str()) {
            continue;
        }
        principals.insert(principal.as_str());
        keys.insert(key.as_str());
        let result = search(index + 1, roles, identities, principals, keys, budget);
        principals.remove(principal.as_str());
        keys.remove(key.as_str());
        if result? {
            return Ok(true);
        }
    }
    Ok(false)
}

#[cfg(test)]
#[path = "identity_assignment_tests.rs"]
mod tests;
