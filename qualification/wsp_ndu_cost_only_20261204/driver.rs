//! Pure qualification adapter. Original NDU library and guards are unchanged.
use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use codex_hepta_ndu::{RecursiveUtilityPath, UtilityEvent, evaluate_recursive_utility};
use codex_hepta_types::{AuthorityPosture, Digest32, FixedQ32};
use serde::Deserialize;
use serde_json::json;

const SCALE: i64 = 1_i64 << 32;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    plan_sha256: String,
    paths: Vec<PathInput>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PathInput {
    id: String,
    fees_f64_le_hex: Vec<String>,
    terminal_raw: i64,
}

fn digest(plan: &str, label: &str) -> Digest32 {
    Digest32::of_bytes(format!("hepta.wsp.ndu-cost-only.v1/{plan}/{label}").as_bytes())
}

fn quantize_fee(text: &str) -> Result<i64, Box<dyn Error>> {
    if text.len() != 16 || !text.is_ascii() {
        return Err("invalid F64 fee word".into());
    }
    let mut bytes = [0_u8; 8];
    for i in 0..8 {
        bytes[i] = u8::from_str_radix(&text[2 * i..2 * i + 2], 16)?;
    }
    let bits = u64::from_le_bytes(bytes);
    // Nonnegative finite F64 words are ordered by their unsigned bits.
    if bits > 0x3ff0_0000_0000_0000 {
        return Err("fee outside nonnegative unit interval".into());
    }
    let exponent = ((bits >> 52) & 0x7ff) as u32;
    let fraction = u128::from(bits & ((1_u64 << 52) - 1));
    let (mantissa, down) = if exponent == 0 {
        (fraction, 1042_u32)
    } else {
        ((1_u128 << 52) | fraction, 1043_u32 - exponent)
    };
    if down >= 128 {
        return Ok(0);
    }
    let mut q = mantissa >> down;
    let remainder = mantissa & ((1_u128 << down) - 1);
    let half = 1_u128 << (down - 1);
    if remainder > half || (remainder == half && q % 2 == 1) {
        q += 1;
    }
    let q = i64::try_from(q)?;
    if !(0..=SCALE).contains(&q) {
        return Err("Q32 fee outside contract".into());
    }
    Ok(q)
}

fn main() -> Result<(), Box<dyn Error>> {
    let path = std::env::args().nth(1).ok_or("missing fixture file")?;
    let bytes = fs::read(path)?;
    if bytes.len() > 16 * 1024 * 1024 {
        return Err("fixture byte budget".into());
    }
    let input: Input = serde_json::from_slice(&bytes)?;
    if input.schema != "hepta.ndu-cost-only-native-fixtures.v1"
        || input.plan_sha256.len() != 64
        || input.paths.is_empty()
        || input.paths.len() > 20_000
    {
        return Err("invalid sealed fixture header".into());
    }
    let mut identifiers = BTreeSet::new();
    let mut results = Vec::new();
    for fixture in input.paths {
        if fixture.id.len() != 64 || !identifiers.insert(fixture.id.clone())
            || fixture.fees_f64_le_hex.len() > 6
            || ![-SCALE, 0, SCALE].contains(&fixture.terminal_raw)
        {
            return Err("invalid signature".into());
        }
        let fee_raw: Vec<i64> = fixture.fees_f64_le_hex.iter()
            .map(|word| quantize_fee(word)).collect::<Result<_, _>>()?;
        let zero_edge_identity_padding = fee_raw.is_empty();
        let effective_costs = if zero_edge_identity_padding { vec![0] } else { fee_raw.clone() };
        let events = effective_costs.iter().enumerate().map(|(i, cost)| UtilityEvent {
            sequence: i as u64 + 1,
            event_digest: digest(&input.plan_sha256, &format!("event/{}/{i}", fixture.id)),
            preference_digest: digest(&input.plan_sha256, "cost-only-unit-discount"),
            instant: FixedQ32::from_raw(-cost),
            discount: FixedQ32::ONE,
        }).collect();
        let path = RecursiveUtilityPath {
            objective_digest: digest(&input.plan_sha256, "research-objective"),
            episode_digest: digest(&input.plan_sha256, &format!("episode/{}", fixture.id)),
            coefficient_digest: digest(&input.plan_sha256, "represented-cost-q32"),
            units_digest: digest(&input.plan_sha256, "research-unitless"),
            terminal_outcome_digest: digest(&input.plan_sha256, &format!("terminal/{}/{}", fixture.id, fixture.terminal_raw)),
            terminal: FixedQ32::from_raw(fixture.terminal_raw),
            lower: FixedQ32::from_raw(-SCALE),
            upper: FixedQ32::from_raw(SCALE),
            events,
        };
        let receipt = evaluate_recursive_utility(&path)?;
        results.push(json!({
            "id": fixture.id,
            "fees_q32_raw": fee_raw,
            "zero_edge_identity_padding": zero_edge_identity_padding,
            "values_raw": receipt.values.iter().map(|v| v.raw()).collect::<Vec<_>>(),
            "projection_count": receipt.projection_count,
            "evidence_digest": receipt.evidence_digest.to_string(),
            "authority_deny_all": receipt.authority == AuthorityPosture::DENY_ALL,
            "authority_grants_any": receipt.authority.grants_any(),
        }));
    }
    println!("{}", serde_json::to_string(&json!({
        "schema": "hepta.ndu-cost-only-original-native-result.v1",
        "plan_sha256": input.plan_sha256,
        "fixture_bytes_sha256": Digest32::of_bytes(&bytes).to_string(),
        "native_entry_point": "codex_hepta_ndu::evaluate_recursive_utility",
        "path_count": results.len(),
        "distribution_supported_by_native_interface": false,
        "synthetic_outcome_references_authenticated": false,
        "results": results,
    }))?);
    Ok(())
}
