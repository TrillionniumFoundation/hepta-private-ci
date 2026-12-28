//! Qualification driver; the domain implementation is the complete frozen library.
use original::*;
use serde_json::json;
use serde_json::Value;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::io::BufRead;
use std::io::Write;
use std::io::{self};
use std::time::Duration;
use types::Digest32;
use types::FixedQ32;
use types::StableId;

fn id(value: &Value) -> StableId {
    StableId::new(value.as_str().expect("ID string")).expect("original StableId")
}
fn set(value: &Value) -> BTreeSet<StableId> {
    value.as_array().expect("ID set").iter().map(id).collect()
}
fn number(value: &Value) -> u64 {
    value.as_u64().expect("unsigned integer")
}
fn scalar(value: &Value) -> FixedQ32 {
    FixedQ32::from_raw(value.as_i64().expect("signed Q32 raw"))
}
fn domain(value: &Value) -> RegisteredDomainV1 {
    match value["kind"].as_str().expect("domain") {
        "scalar" => RegisteredDomainV1::Scalar {
            lower: scalar(&value["lower"]),
            upper: scalar(&value["upper"]),
        },
        "enum" => RegisteredDomainV1::Enumeration(set(&value["values"])),
        "action" => RegisteredDomainV1::Action,
        "scope" => {
            RegisteredDomainV1::ImmutableIdentity(IdentityValueV1::Scope(id(&value["value"])))
        }
        "generation" => RegisteredDomainV1::ImmutableIdentity(IdentityValueV1::Generation(number(
            &value["value"],
        ))),
        _ => panic!("unknown fixture domain"),
    }
}
fn predicate(value: &Value) -> AtomPredicateV1 {
    match value["kind"].as_str().expect("predicate") {
        "scalar" => AtomPredicateV1::ScalarInterval {
            lower: scalar(&value["lower"]),
            upper: scalar(&value["upper"]),
        },
        "include" => AtomPredicateV1::Include(set(&value["values"])),
        "exclude" => AtomPredicateV1::Exclude(set(&value["values"])),
        "require" => AtomPredicateV1::RequireAction,
        "forbid" => AtomPredicateV1::ForbidAction,
        "implies" => AtomPredicateV1::Implies(id(&value["value"])),
        "scope" => AtomPredicateV1::IdentityEqual(IdentityValueV1::Scope(id(&value["value"]))),
        "generation" => {
            AtomPredicateV1::IdentityEqual(IdentityValueV1::Generation(number(&value["value"])))
        }
        "unsupported" => AtomPredicateV1::Unsupported(id(&value["value"])),
        _ => panic!("unknown fixture predicate"),
    }
}

fn digest(zero: bool) -> Digest32 {
    Digest32::from_array(if zero { [0; 32] } else { [1; 32] })
}
fn encode_domain(value: &RegisteredDomainV1) -> Value {
    match value {
        RegisteredDomainV1::Scalar { lower, upper } => json!(["scalar", lower.raw(), upper.raw()]),
        RegisteredDomainV1::Enumeration(values) => json!([
            "enum",
            values.iter().map(StableId::as_str).collect::<Vec<_>>()
        ]),
        RegisteredDomainV1::Action => json!(["action"]),
        RegisteredDomainV1::ImmutableIdentity(IdentityValueV1::Scope(scope)) => {
            json!(["scope", scope.as_str()])
        }
        RegisteredDomainV1::ImmutableIdentity(IdentityValueV1::Generation(generation)) => {
            json!(["generation", generation])
        }
    }
}
fn run(value: &Value) -> Value {
    let registry = RegisteredGrammarV1 {
        schema_digest: digest(value["schema_zero"].as_bool().unwrap_or(false)),
        axes: value["axes"]
            .as_array()
            .expect("axes")
            .iter()
            .map(|axis| {
                (
                    id(&axis["id"]),
                    RegisteredAxisV1 {
                        unit: id(&axis["unit"]),
                        domain: domain(axis),
                    },
                )
            })
            .collect::<BTreeMap<_, _>>(),
        evidence_sources: set(&value["evidence"]),
    };
    let atoms: Vec<_> = value["atoms"]
        .as_array()
        .expect("atoms")
        .iter()
        .map(|atom| ConstraintAtomV1 {
            id: id(&atom["id"]),
            precedence: match number(&atom["precedence"]) {
                0 => AtomPrecedenceV1::Hard(ConstraintClass::Constitutional),
                1 => AtomPrecedenceV1::Hard(ConstraintClass::Principal),
                2 => AtomPrecedenceV1::Hard(ConstraintClass::Environment),
                3 => AtomPrecedenceV1::Hard(ConstraintClass::Task),
                4 => AtomPrecedenceV1::Soft,
                _ => panic!("precedence"),
            },
            axis: id(&atom["axis"]),
            predicate: predicate(atom),
            unit: id(&atom["unit"]),
            evidence_source: id(&atom["evidence"]),
            terminality: if atom["terminal"].as_bool().unwrap_or(false) {
                PredicateTerminality::Terminal
            } else {
                PredicateTerminality::Intermediate
            },
            origin_digest: digest(atom["origin_zero"].as_bool().unwrap_or(false)),
        })
        .collect();
    let original = atoms.clone();
    let budget = OracleBudgetV1 {
        max_calls: value["max_calls"]
            .as_u64()
            .unwrap_or(257)
            .try_into()
            .expect("u16 calls"),
        wall_time: if value["wall_zero"].as_bool().unwrap_or(false) {
            Duration::ZERO
        } else {
            Duration::MAX
        },
    };
    let receipt = check_feasibility_v1(&registry, atoms, budget);
    assert_eq!(receipt.original_constraints, original);
    assert_eq!(receipt.schema_digest, registry.schema_digest);
    let outcome = match receipt.outcome {
        FeasibilityOutcomeV1::Feasible(assignment) => json!({
            "status": "feasible",
            "domains": assignment.domains.iter().map(|(id, axis)| json!([id.as_str(), axis.unit.as_str(), encode_domain(&axis.domain)])).collect::<Vec<_>>(),
            "required": assignment.required_actions.iter().map(StableId::as_str).collect::<Vec<_>>(),
            "unforced": assignment.unforced_actions.iter().map(StableId::as_str).collect::<Vec<_>>(),
        }),
        FeasibilityOutcomeV1::Infeasible {
            inclusion_minimal_conflicting_ids,
        } => {
            json!({"status": "infeasible", "ids": inclusion_minimal_conflicting_ids.iter().map(StableId::as_str).collect::<Vec<_>>()})
        }
        FeasibilityOutcomeV1::Unsupported { reason, atom_ids } => {
            json!({"status": "unsupported", "reason": reason, "ids": atom_ids.iter().map(StableId::as_str).collect::<Vec<_>>()})
        }
        FeasibilityOutcomeV1::Exhausted => json!({"status": "exhausted"}),
    };
    json!({"outcome": outcome, "oracle_calls": receipt.oracle_calls})
}
fn main() {
    let stdin = io::stdin();
    let mut stdout = io::BufWriter::new(io::stdout().lock());
    for line in stdin.lock().lines() {
        let line = line.expect("fixture input");
        let case: Value = serde_json::from_str(&line).expect("fixture JSON");
        writeln!(stdout, "{}", run(&case)).expect("oracle output");
    }
    stdout.flush().expect("oracle flush");
}
