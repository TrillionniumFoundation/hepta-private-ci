//! Calls the original, unmodified codex-hepta-ndu library on fixed path fixtures.
//! This driver supplies synthetic identities and cannot authenticate real outcomes.

use std::error::Error;
use std::fs;

use codex_hepta_ndu::RecursiveUtilityPath;
use codex_hepta_ndu::UtilityEvent;
use codex_hepta_ndu::evaluate_recursive_utility;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Fixture {
    id: String,
    terminal_raw: i64,
    lower_raw: i64,
    upper_raw: i64,
    events: Vec<[i64; 2]>,
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(format!("hepta.wsp.ndu-path-qualification.v1/{label}").as_bytes())
}

fn main() -> Result<(), Box<dyn Error>> {
    let path = std::env::args().nth(1).ok_or("missing fixed fixtures path")?;
    let bytes = fs::read(path)?;
    let fixtures: Vec<Fixture> = serde_json::from_slice(&bytes)?;
    if fixtures.len() != 10 {
        return Err("expected exactly ten frozen path fixtures".into());
    }
    let mut results = Vec::new();
    let mut identifiers = std::collections::BTreeSet::new();
    for fixture in fixtures {
        if !identifiers.insert(fixture.id.clone()) {
            return Err("duplicate fixture identifier".into());
        }
        let events = fixture.events.iter().enumerate().map(|(index, values)| UtilityEvent {
            sequence: index as u64 + 1,
            event_digest: digest(&format!("event/{}/{index}", fixture.id)),
            preference_digest: digest("synthetic-preference"),
            instant: FixedQ32::from_raw(values[0]),
            discount: FixedQ32::from_raw(values[1]),
        }).collect();
        let input = RecursiveUtilityPath {
            objective_digest: digest("synthetic-objective"),
            episode_digest: digest(&format!("episode/{}", fixture.id)),
            coefficient_digest: digest("represented-q32-coefficients"),
            units_digest: digest("synthetic-unitless"),
            terminal_outcome_digest: digest(&format!("terminal/{}/{}", fixture.id, fixture.terminal_raw)),
            terminal: FixedQ32::from_raw(fixture.terminal_raw),
            lower: FixedQ32::from_raw(fixture.lower_raw),
            upper: FixedQ32::from_raw(fixture.upper_raw),
            events,
        };
        let receipt = evaluate_recursive_utility(&input)?;
        let values: Vec<i64> = receipt.values.iter().map(|value| value.raw()).collect();
        results.push(json!({
            "id": fixture.id,
            "event_count": input.events.len(),
            "values_raw": values,
            "projection_count": receipt.projection_count,
            "evidence_digest": receipt.evidence_digest.to_string(),
            "authority_deny_all": receipt.authority == AuthorityPosture::DENY_ALL,
            "authority_grants_any": receipt.authority.grants_any(),
        }));
    }
    println!("{}", serde_json::to_string_pretty(&json!({
        "schema": "hepta.ndu-original-native-path-qualification.v1",
        "fixture_bytes_sha256": Digest32::of_bytes(&bytes).to_string(),
        "native_entry_point": "codex_hepta_ndu::evaluate_recursive_utility",
        "fixture_count": results.len(),
        "distribution_supported_by_native_interface": false,
        "synthetic_outcome_references_authenticated": false,
        "results": results,
    }))?);
    Ok(())
}
