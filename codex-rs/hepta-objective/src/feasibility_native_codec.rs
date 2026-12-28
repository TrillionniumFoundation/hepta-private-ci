use std::collections::HashMap;

use codex_hepta_types::StableId;

use crate::AtomPrecedenceV1;
use crate::AtomPredicateV1;
use crate::ConstraintAtomV1;
use crate::ConstraintClass;
use crate::IdentityValueV1;
use crate::PredicateTerminality;
use crate::RegisteredDomainV1;
use crate::RegisteredGrammarV1;

pub(super) const SOURCE_LIMIT: usize = 446_848;
pub(super) const OUTPUT_BYTES: usize = 10_304;
pub(super) const WORKSPACE_BYTES: usize = 32_768;

#[derive(Default)]
struct Identifiers<'a> {
    handles: HashMap<&'a str, u64>,
    lengths: Vec<u8>,
}

impl<'a> Identifiers<'a> {
    fn intern(&mut self, id: &'a StableId) -> u64 {
        let text = id.as_str();
        if let Some(handle) = self.handles.get(text) {
            return *handle;
        }
        // StableId already guarantees a nonempty string of at most 128 bytes.
        let handle = self.lengths.len() as u64;
        self.handles.insert(text, handle);
        self.lengths.push(text.len() as u8);
        handle
    }

    fn values(
        &mut self,
        values: &'a std::collections::BTreeSet<StableId>,
        table: &mut Vec<u32>,
    ) -> (u64, u64) {
        let start = table.len() as u64;
        // An original oversized enum is rejected at its original validation
        // position. Keep its exact count and the bounded prefix, never a new
        // host-side semantic rejection or a truncated successful domain.
        table.extend(
            values
                .iter()
                .take(128)
                .map(|value| self.intern(value) as u32),
        );
        (values.len() as u64, start)
    }
}

fn words(bytes: &mut Vec<u8>, values: &[u64]) {
    bytes.extend(values.iter().flat_map(|value| value.to_le_bytes()));
}

fn padded(bytes: &mut Vec<u8>) {
    bytes.resize(bytes.len().next_multiple_of(8), 0);
}

/// Encode original observations, without choosing feasibility, a core, atom
/// order, semantic ranks, or precomputed Horn closure.
pub(super) fn encode(
    registry: &RegisteredGrammarV1,
    atoms: &[ConstraintAtomV1],
) -> Result<Vec<u8>, ()> {
    let counts = [
        registry.axes.len() as u64,
        atoms.len() as u64,
        registry.evidence_sources.len() as u64,
    ];
    let mut header = Vec::with_capacity(128);
    words(
        &mut header,
        &[1, counts[0], counts[1], counts[2], 0, 0, 0, 0],
    );
    header.extend(registry.schema_digest.as_array());
    header.resize(128, 0);
    if counts.into_iter().any(|count| count > 256) {
        // The original count rejection precedes every registry/atom check.
        return Ok(header);
    }
    let mut ids = Identifiers::default();
    let mut values = Vec::new();
    let mut axis_bytes = Vec::with_capacity(registry.axes.len() * 64);
    for (id, axis) in &registry.axes {
        let mut row = [0_u64; 8];
        row[0] = ids.intern(id);
        row[1] = ids.intern(&axis.unit);
        match &axis.domain {
            RegisteredDomainV1::Scalar { lower, upper } => {
                row[3] = lower.raw() as u64;
                row[4] = upper.raw() as u64;
            }
            RegisteredDomainV1::Enumeration(domain) => {
                row[2] = 1;
                (row[5], row[6]) = ids.values(domain, &mut values);
            }
            RegisteredDomainV1::Action => row[2] = 2,
            RegisteredDomainV1::ImmutableIdentity(IdentityValueV1::Scope(scope)) => {
                row[2] = 3;
                row[3] = ids.intern(scope);
            }
            RegisteredDomainV1::ImmutableIdentity(IdentityValueV1::Generation(generation)) => {
                row[2] = 4;
                row[3] = *generation;
            }
        }
        words(&mut axis_bytes, &row);
    }
    let mut atom_bytes = Vec::with_capacity(atoms.len() * 128);
    for atom in atoms {
        let mut row = [0_u64; 12];
        row[0] = ids.intern(&atom.id);
        row[1] = match atom.precedence {
            AtomPrecedenceV1::Hard(ConstraintClass::Constitutional) => 0,
            AtomPrecedenceV1::Hard(ConstraintClass::Principal) => 1,
            AtomPrecedenceV1::Hard(ConstraintClass::Environment) => 2,
            AtomPrecedenceV1::Hard(ConstraintClass::Task) => 3,
            AtomPrecedenceV1::Soft => 4,
        };
        row[2] = ids.intern(&atom.axis);
        row[3] = ids.intern(&atom.unit);
        row[4] = ids.intern(&atom.evidence_source);
        row[10] = match atom.terminality {
            PredicateTerminality::Intermediate => 0,
            PredicateTerminality::Terminal => 1,
        };
        match &atom.predicate {
            AtomPredicateV1::ScalarInterval { lower, upper } => {
                row[6] = lower.raw() as u64;
                row[7] = upper.raw() as u64;
            }
            AtomPredicateV1::Include(domain) | AtomPredicateV1::Exclude(domain) => {
                row[5] = if matches!(atom.predicate, AtomPredicateV1::Include(_)) {
                    1
                } else {
                    2
                };
                (row[8], row[9]) = ids.values(domain, &mut values);
            }
            AtomPredicateV1::RequireAction => row[5] = 3,
            AtomPredicateV1::ForbidAction => row[5] = 4,
            AtomPredicateV1::Implies(target) => {
                row[5] = 5;
                row[6] = ids.intern(target);
            }
            AtomPredicateV1::IdentityEqual(IdentityValueV1::Scope(scope)) => {
                row[5] = 6;
                row[6] = ids.intern(scope);
            }
            AtomPredicateV1::IdentityEqual(IdentityValueV1::Generation(generation)) => {
                row[5] = 7;
                row[6] = *generation;
            }
            AtomPredicateV1::Unsupported(label) => {
                row[5] = 8;
                row[6] = ids.intern(label);
            }
        }
        words(&mut atom_bytes, &row);
        atom_bytes.extend(atom.origin_digest.as_array());
    }
    let mut evidence = Vec::with_capacity(registry.evidence_sources.len() * 8);
    for id in &registry.evidence_sources {
        words(&mut evidence, &[ids.intern(id)]);
    }
    header[32..40].copy_from_slice(&(ids.lengths.len() as u64).to_le_bytes());
    header[40..48].copy_from_slice(&(values.len() as u64).to_le_bytes());
    header.extend(axis_bytes);
    header.extend(atom_bytes);
    header.extend(evidence);
    header.extend(ids.lengths);
    padded(&mut header);
    header.extend(values.iter().flat_map(|value| value.to_le_bytes()));
    padded(&mut header);
    for atom in atoms {
        for key in [&atom.id, &atom.axis] {
            let start = header.len();
            header.extend(key.as_str().as_bytes());
            header.resize(start + 128, 0);
        }
    }
    if header.len() > SOURCE_LIMIT {
        return Err(());
    }
    Ok(header)
}
