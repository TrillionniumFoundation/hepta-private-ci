use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::*;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn registry() -> RegisteredGrammarV1 {
    RegisteredGrammarV1 {
        schema_digest: Digest32::from_array([1; 32]),
        axes: BTreeMap::from([(
            id("x"),
            RegisteredAxisV1 {
                unit: id("u"),
                domain: RegisteredDomainV1::Enumeration(BTreeSet::from([id("value")])),
            },
        )]),
        evidence_sources: BTreeSet::from([id("e")]),
    }
}

fn atom(name: &str) -> ConstraintAtomV1 {
    ConstraintAtomV1 {
        id: id(name),
        precedence: AtomPrecedenceV1::Hard(ConstraintClass::Task),
        axis: id("x"),
        predicate: AtomPredicateV1::Include(BTreeSet::from([id("value")])),
        unit: id("u"),
        evidence_source: id("e"),
        terminality: PredicateTerminality::Intermediate,
        origin_digest: Digest32::from_array([1; 32]),
    }
}

fn zero_budget() -> OracleBudgetV1 {
    OracleBudgetV1 {
        max_calls: 0,
        wall_time: Duration::ZERO,
    }
}

#[test]
fn duplicate_atom_precedes_its_oversized_enum_even_with_zero_budget() {
    let first = atom("same");
    let mut second = atom("same");
    second.predicate =
        AtomPredicateV1::Include((0..129).map(|index| id(&format!("v{index:03}"))).collect());
    let original = vec![first, second];
    let receipt = check_feasibility_v1(&registry(), original.clone(), zero_budget());
    assert_eq!(
        receipt.outcome,
        FeasibilityOutcomeV1::Unsupported {
            reason: "duplicate atom identity",
            atom_ids: vec![id("same")],
        }
    );
    assert_eq!(receipt.original_constraints, original);
    assert_eq!(receipt.oracle_calls, 0);
}

#[test]
fn invalid_registry_precedes_duplicate_and_soft_validation() {
    let mut input = registry();
    input.axes.get_mut(&id("x")).unwrap().domain = RegisteredDomainV1::Scalar {
        lower: FixedQ32::ONE,
        upper: FixedQ32::ZERO,
    };
    let mut soft = atom("same");
    soft.precedence = AtomPrecedenceV1::Soft;
    soft.unit = id("wrong");
    let receipt = check_feasibility_v1(&input, vec![soft.clone(), soft], zero_budget());
    assert_eq!(
        receipt.outcome,
        FeasibilityOutcomeV1::Unsupported {
            reason: "invalid registered interval",
            atom_ids: Vec::new(),
        }
    );
    assert_eq!(receipt.oracle_calls, 0);
}

#[test]
fn public_count_overflow_keeps_the_original_unsupported_outcome() {
    let original: Vec<_> = (0..257)
        .map(|index| atom(&format!("a{index:03}")))
        .collect();
    let receipt = check_feasibility_v1(&registry(), original.clone(), zero_budget());
    assert_eq!(
        receipt.outcome,
        FeasibilityOutcomeV1::Unsupported {
            reason: "pilot count bound",
            atom_ids: Vec::new(),
        }
    );
    assert_eq!(receipt.original_constraints, original);
    assert_eq!(receipt.oracle_calls, 0);
}

#[test]
fn unsupported_identity_order_uses_original_bytes_and_lengths() {
    let names = ["z", "aa", "a", "A", "a:", "a_", "a-", "a."];
    let atoms = names
        .into_iter()
        .map(|name| {
            let mut value = atom(name);
            value.predicate = AtomPredicateV1::Unsupported(id("unknown"));
            value.precedence = AtomPrecedenceV1::Soft;
            value
        })
        .collect();
    let receipt = check_feasibility_v1(&registry(), atoms, zero_budget());
    assert_eq!(
        receipt.outcome,
        FeasibilityOutcomeV1::Unsupported {
            reason: "unregistered or unsupported atom",
            atom_ids: ["A", "a", "a-", "a.", "a:", "a_", "aa", "z"].map(id).into(),
        }
    );
    assert_eq!(receipt.oracle_calls, 0);
    // Public StableId rejects these strings before feasibility can be called.
    assert!(StableId::new("é").is_err());
    assert!(StableId::new("aλ").is_err());
}
