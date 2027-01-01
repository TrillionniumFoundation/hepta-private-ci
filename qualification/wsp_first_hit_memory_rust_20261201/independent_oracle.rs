//! Independent ordinary-CTMC/no-jump oracle. No joint-filter import or output.
use crate::checked_ratio::matrix_json;
use crate::checked_ratio::require;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
use std::cmp::Ordering;
pub type Atoms = [[R; 2]; 4]; // lexicographic (Xs,Xt), then [unhit,hit].
#[derive(Clone)]
pub struct Policy {
    pub read: bool,
    pub mapping: Vec<i8>,
    pub cost: R,
    pub value: R,
}
impl Policy {
    pub fn json(&self) -> String {
        let mapping = self
            .mapping
            .iter()
            .map(|x| x.to_string())
            .collect::<Vec<_>>()
            .join(",");
        format!(
            "{{\"early_action\":\"{}\",\"mapping\":[{}],\"cost\":{},\"value\":{}}}",
            if self.read { "READ" } else { "SKIP" },
            mapping,
            self.cost.json(),
            self.value.json()
        )
    }
}
pub fn ordinary_atoms() -> Check<([[R; 2]; 2], Atoms)> {
    let u = R::new(1, 2)?;
    let u2 = u.mul(u)?;
    let half = R::new(1, 2)?;
    let same = R::ONE.add(u2)?.mul(half)?;
    let other = R::ONE.sub(u2)?.mul(half)?;
    let p = [[same, other], [other, same]];
    let mut atoms = [[R::ZERO; 2]; 4];
    for xs in 0..2 {
        for xt in 0..2 {
            let i = 2 * xs + xt;
            let total = p[0][xs].mul(p[xs][xt])?;
            let unhit = if i == 0 { u2 } else { R::ZERO };
            atoms[i] = [unhit, total.sub(unhit)?];
            require(atoms[i][1].nonnegative(), "independent negative event atom")?;
        }
    }
    let mut total = R::ZERO;
    for row in atoms {
        total = total.add(row[0])?.add(row[1])?;
    }
    require(total == R::ONE, "independent atom law not normalized")?;
    Ok((p, atoms))
}
pub fn expectation(atoms: &Atoms, read: bool, mapping: &[i8], cost: R) -> Check<R> {
    require(
        mapping.len() == if read { 4 } else { 2 },
        "mapping information schema",
    )?;
    require(
        mapping.iter().all(|x| *x == -1 || *x == 1),
        "binary terminal decision",
    )?;
    require(cost.nonnegative(), "negative READ cost")?;
    let mut value = R::ZERO;
    for (i, mass) in atoms.iter().enumerate() {
        let decision = mapping[if read { i } else { i % 2 }];
        let local = if decision == 1 {
            mass[1].sub(mass[0])?
        } else {
            mass[0].sub(mass[1])?
        };
        value = value.add(local)?;
    }
    if read {
        value = value.sub(cost)?;
    }
    Ok(value)
}
pub fn enumerate(
    atoms: &Atoms,
    cost: R,
    budget: &dyn Fn() -> Check<()>,
    observed: &mut dyn FnMut(&Policy) -> Check<()>,
) -> Check<Vec<Policy>> {
    let mut policies = Vec::new();
    for read in [false, true] {
        let width = if read { 4 } else { 2 };
        for code in 0..(1usize << width) {
            budget()?;
            let mapping = (0..width)
                .map(|j| {
                    if (code >> (width - 1 - j)) & 1 == 1 {
                        1
                    } else {
                        -1
                    }
                })
                .collect::<Vec<i8>>();
            let policy = Policy {
                read,
                value: expectation(atoms, read, &mapping, cost)?,
                mapping,
                cost,
            };
            observed(&policy)?;
            policies.push(policy);
        }
    }
    require(policies.len() == 20, "complete twenty-policy cover")?;
    Ok(policies)
}
pub fn first_best(policies: &[Policy], skip_only: bool) -> Check<Policy> {
    let mut best: Option<Policy> = None;
    for p in policies.iter().filter(|p| !skip_only || !p.read) {
        if let Some(old) = &best {
            if p.value.cmp(old.value)? == Ordering::Greater {
                best = Some(p.clone());
            }
        } else {
            best = Some(p.clone());
        }
    }
    best.ok_or_else(|| "empty oracle policy family".to_owned())
}
pub fn atoms_json(atoms: &Atoms) -> String {
    matrix_json(atoms)
}
