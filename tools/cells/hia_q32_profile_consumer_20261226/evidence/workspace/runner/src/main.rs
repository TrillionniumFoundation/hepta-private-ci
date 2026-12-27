//! Research transport around the unmodified production crate's public functions.
#![forbid(unsafe_code)]

mod dto;
mod submitted;

use codex_hepta_plasticity as hp;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::io::Write;

fn run_case(case: &Value) -> Result<Value, String> {
    let name = dto::text(case, "name")?;
    let profile = dto::profile(&case["profile"])?;
    let mut output = json!({"name": name, "coverage": {"status": "not_run"},
        "generator_verify": null, "coverage_verify": null, "tamper_checks": {}});
    let generated = match hp::generate_parameter_candidates_v3(profile.clone()) {
        Ok(value) => value,
        Err(error) => {
            output["generation"] = json!({"status": "error", "error": format!("{error:?}")});
            return Ok(output);
        }
    };
    output["generation"] = json!({"status": "ok", "value": dto::generated(&generated),
        "signing_payload_hex": dto::hex(&hp::parameter_generator_signing_payload_v3(&generated))});
    output["generator_verify"] = dto::verdict(hp::verify_generated_parameter_candidates_v3(
        profile.clone(),
        &generated,
    ));
    let mut altered = generated.clone();
    altered.generator_digest = Digest32::ZERO;
    output["tamper_checks"]["generator_digest"] = dto::verdict(
        hp::verify_generated_parameter_candidates_v3(profile.clone(), &altered),
    );
    altered = generated.clone();
    altered.candidates[0].candidate_id =
        StableId::new("candidate:tampered").map_err(|e| e.to_string())?;
    output["tamper_checks"]["candidate_identity"] = dto::verdict(
        hp::verify_generated_parameter_candidates_v3(profile.clone(), &altered),
    );
    altered = generated.clone();
    altered.candidates.pop();
    output["tamper_checks"]["candidate_omission"] = dto::verdict(
        hp::verify_generated_parameter_candidates_v3(profile.clone(), &altered),
    );
    if generated.candidates.len() > 1 {
        altered = generated.clone();
        altered.candidates.reverse();
        output["tamper_checks"]["candidate_order"] = dto::verdict(
            hp::verify_generated_parameter_candidates_v3(profile.clone(), &altered),
        );
    }
    let coverage_input = &case["coverage"];
    let receipt = match hp::build_generator_coverage_receipt_v1(
        &profile,
        &generated,
        dto::expected(coverage_input)?,
        dto::gaps(coverage_input)?,
        dto::digest(coverage_input, "owner_frontier_digest")?,
    ) {
        Ok(value) => value,
        Err(error) => {
            output["coverage"] = json!({"status": "error", "error": format!("{error:?}")});
            return Ok(output);
        }
    };
    output["coverage"] = json!({"status": "ok", "value": dto::coverage(&receipt),
        "signing_payload_hex": dto::hex(&hp::generator_coverage_signing_payload_v1(&receipt))});
    output["coverage_verify"] = dto::verdict(hp::verify_generator_coverage_receipt_v1(
        &profile, &generated, &receipt,
    ));
    let mut altered_receipt = receipt.clone();
    altered_receipt.coverage_digest = Digest32::ZERO;
    output["tamper_checks"]["coverage_digest"] = dto::verdict(
        hp::verify_generator_coverage_receipt_v1(&profile, &generated, &altered_receipt),
    );
    altered_receipt = receipt.clone();
    altered_receipt.terminal = match receipt.terminal {
        hp::GeneratorCoverageTerminalV1::UpdateCandidates => {
            hp::GeneratorCoverageTerminalV1::NoAdmissibleUpdate
        }
        hp::GeneratorCoverageTerminalV1::ZeroEligibleSignals
        | hp::GeneratorCoverageTerminalV1::PolicyDisabledUpdates
        | hp::GeneratorCoverageTerminalV1::NoAdmissibleUpdate => {
            hp::GeneratorCoverageTerminalV1::UpdateCandidates
        }
    };
    output["tamper_checks"]["coverage_terminal"] = dto::verdict(
        hp::verify_generator_coverage_receipt_v1(&profile, &generated, &altered_receipt),
    );
    Ok(output)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let arguments: Vec<_> = std::env::args_os().skip(1).collect();
    if !(2..=3).contains(&arguments.len()) {
        return Err(
            "usage: hepta-generator-v3-reference INPUT_JSON NEW_OUTPUT_JSON [SUBMITTED_JSON]"
                .into(),
        );
    }
    let bytes = std::fs::read(&arguments[0])?;
    if bytes.len() > 16 * 1024 * 1024 {
        return Err("input exceeds 16 MiB".into());
    }
    let input: Value = serde_json::from_slice(&bytes)?;
    if dto::text(&input, "schema")? != "hepta.generator-v3.profiles.v1" {
        return Err("unexpected workload schema".into());
    }
    let cases = dto::array(&input, "cases")?;
    if cases.is_empty() || cases.len() > 256 {
        return Err("case count outside 1..=256".into());
    }
    let results = cases.iter().map(run_case).collect::<Result<Vec<_>, _>>()?;
    let submitted_verification = if arguments.len() == 3 {
        let raw = std::fs::read(&arguments[2])?;
        if raw.len() > 1024 * 1024 {
            return Err("submitted input exceeds limit".into());
        }
        let observed: Value = serde_json::from_slice(&raw)?;
        let supplied = dto::array(&observed, "cases")?;
        if supplied.len() != cases.len() {
            return Err("submitted count differs".into());
        }
        let checked = cases
            .iter()
            .zip(supplied)
            .map(|(case, value)| submitted::verify(case, value))
            .collect::<Result<Vec<_>, _>>()?;
        json!({"input_sha256":Digest32::of_bytes(&raw).to_string(), "cases":checked})
    } else {
        Value::Null
    };
    let executable = std::fs::read(std::env::current_exe()?)?;
    let result = json!({"schema": "hepta.generator-v3.rust-reference.v1",
        "actual_rust_generator_invoked": true, "submitted_verification": submitted_verification, "production_authority_granted": false,
        "input_sha256": Digest32::of_bytes(&bytes).to_string(),
        "executable_sha256": Digest32::of_bytes(&executable).to_string(), "cases": results});
    let mut output = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&arguments[1])?;
    serde_json::to_writer_pretty(&mut output, &result)?;
    output.write_all(b"\n")?;
    println!(
        "{}",
        json!({"completed_cases": results.len(),
        "input_sha256": Digest32::of_bytes(&bytes).to_string(),
        "output_sha256": Digest32::of_bytes(&std::fs::read(&arguments[1])?).to_string()})
    );
    Ok(())
}
