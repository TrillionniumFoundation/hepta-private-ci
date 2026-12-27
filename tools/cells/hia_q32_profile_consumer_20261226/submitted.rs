//! Parse submitted numeric observations and call the actual production verifiers.
use crate::dto;
use codex_hepta_plasticity as hp;
use codex_hepta_types::{Digest32, FixedQ32, StableId};
use serde_json::{Value, json};

fn id(value: &Value, key: &str) -> Result<StableId, String> {
    StableId::new(dto::text(value, key)?).map_err(|error| error.to_string())
}

fn q32(value: &Value, key: &str) -> Result<FixedQ32, String> {
    dto::parse::<i64>(value, key).map(FixedQ32::from_raw)
}

fn generated(value: &Value) -> Result<hp::GeneratedParameterCandidateSetV3, String> {
    let norm_layers = dto::array(value, "norm_layers")?
        .iter()
        .map(|layer| {
            Ok(hp::LayerNormDenominatorV2 {
                layer_id: id(layer, "layer_id")?,
                baseline_squared_l2_raw_q64: dto::parse(layer, "baseline_squared_l2_raw_q64")?,
            })
        })
        .collect::<Result<Vec<_>, String>>()?;
    let candidates = dto::array(value, "candidates")?
        .iter()
        .map(|candidate| {
            let kind = match dto::text(candidate, "kind")? {
                "NoChange" => hp::ParameterCandidateKindV2::NoChange,
                "Update" => hp::ParameterCandidateKindV2::Update,
                other => return Err(format!("unexpected candidate kind {other}")),
            };
            let parameter_deltas = dto::array(candidate, "parameter_deltas")?
                .iter()
                .map(|delta| {
                    Ok(hp::ParameterDeltaV2 {
                        layer_id: id(delta, "layer_id")?,
                        parameter_id: id(delta, "parameter_id")?,
                        delta: q32(delta, "delta")?,
                        lower_bound: q32(delta, "lower_bound")?,
                        upper_bound: q32(delta, "upper_bound")?,
                        evidence_digest: dto::digest(delta, "evidence_digest")?,
                    })
                })
                .collect::<Result<Vec<_>, String>>()?;
            Ok(hp::ParameterCandidateRequestV2 {
                candidate_id: id(candidate, "candidate_id")?,
                kind,
                parameter_deltas,
            })
        })
        .collect::<Result<Vec<_>, String>>()?;
    Ok(hp::GeneratedParameterCandidateSetV3 {
        selected_artifact_digest: dto::digest(value, "selected_artifact_digest")?,
        window: dto::window(&value["window"])?,
        norm_layers,
        candidates,
        generator_digest: dto::digest(value, "generator_digest")?,
    })
}

fn coverage(value: &Value) -> Result<hp::GeneratorCoverageReceiptV1, String> {
    let terminal = match dto::text(value, "terminal")? {
        "UpdateCandidates" => hp::GeneratorCoverageTerminalV1::UpdateCandidates,
        "ZeroEligibleSignals" => hp::GeneratorCoverageTerminalV1::ZeroEligibleSignals,
        "PolicyDisabledUpdates" => hp::GeneratorCoverageTerminalV1::PolicyDisabledUpdates,
        "NoAdmissibleUpdate" => hp::GeneratorCoverageTerminalV1::NoAdmissibleUpdate,
        other => return Err(format!("unexpected terminal {other}")),
    };
    Ok(hp::GeneratorCoverageReceiptV1 {
        expected_parameter_set_digest: dto::digest(value, "expected_parameter_set_digest")?,
        actual_signal_set_digest: dto::digest(value, "actual_signal_set_digest")?,
        gaps: dto::gaps(value)?,
        scale_policy_digest: dto::digest(value, "scale_policy_digest")?,
        mutation_grammar_digest: dto::digest(value, "mutation_grammar_digest")?,
        selected_artifact_digest: dto::digest(value, "selected_artifact_digest")?,
        window: dto::window(&value["window"])?,
        owner_frontier_digest: dto::digest(value, "owner_frontier_digest")?,
        terminal,
        coverage_digest: dto::digest(value, "coverage_digest")?,
    })
}

pub fn verify(case: &Value, observed: &Value) -> Result<Value, String> {
    let name = dto::text(case, "name")?;
    if dto::text(observed, "name")? != name {
        return Err("submitted case identity differs".to_string());
    }
    let profile = dto::profile(&case["profile"])?;
    if dto::text(&observed["generation"], "status")? == "error" {
        let actual = hp::generate_parameter_candidates_v3(profile);
        let matches = match actual {
            Err(ref error) => dto::text(&observed["generation"], "error")? == format!("{error:?}"),
            Ok(_) => false,
        };
        return Ok(
            json!({"name":name,"passed":matches,"route":"actual_rust_generation_rejection_rechecked",
            "actual_error":actual.err().map(|error| format!("{error:?}"))}),
        );
    }
    let generated = generated(&observed["generation"]["value"])?;
    let verification = hp::verify_generated_parameter_candidates_v3(profile.clone(), &generated);
    let verified = verification.is_ok();
    let mut substituted = profile.clone();
    substituted.selected_artifact_digest =
        Digest32::of_bytes(b"profile-consumer-context-substitution");
    let context_check = hp::verify_generated_parameter_candidates_v3(substituted, &generated);
    let context_rejected = matches!(
        &context_check,
        Err(hp::ParameterGeneratorErrorV3::MutationPolicy(
            hp::ParameterMutationPolicyErrorV1::ArtifactMismatch
        ))
    );
    let mut altered = generated.clone();
    let first = altered
        .candidates
        .first_mut()
        .ok_or_else(|| "missing candidate".to_string())?;
    first.candidate_id =
        StableId::new("candidate:profile-consumer-tampered").map_err(|error| error.to_string())?;
    let candidate_check = hp::verify_generated_parameter_candidates_v3(profile.clone(), &altered);
    let candidate_rejected = matches!(
        &candidate_check,
        Err(hp::ParameterGeneratorErrorV3::GeneratorDigestMismatch)
    );
    let mut output = json!({"name":name,"passed":false,"route":"actual_rust_submitted_candidate_verification",
        "generation":dto::verdict(verification), "context_substitution":dto::verdict(context_check),
        "candidate_tamper":dto::verdict(candidate_check)});
    let coverage_ok = if dto::text(&observed["coverage"], "status")? == "error" {
        let request = &case["coverage"];
        let actual = hp::build_generator_coverage_receipt_v1(
            &profile,
            &generated,
            dto::expected(request)?,
            dto::gaps(request)?,
            dto::digest(request, "owner_frontier_digest")?,
        );
        let matched = match actual {
            Err(ref error) => dto::text(&observed["coverage"], "error")? == format!("{error:?}"),
            Ok(_) => false,
        };
        output["coverage_rejection_matched"] = json!(matched);
        matched
    } else {
        let receipt = coverage(&observed["coverage"]["value"])?;
        let check = hp::verify_generator_coverage_receipt_v1(&profile, &generated, &receipt);
        let ok = check.is_ok();
        output["coverage"] = dto::verdict(check);
        let mut altered = receipt;
        altered.coverage_digest = Digest32::ZERO;
        let check = hp::verify_generator_coverage_receipt_v1(&profile, &generated, &altered);
        let rejected = matches!(
            &check,
            Err(hp::ParameterGeneratorErrorV3::CoverageDigestMismatch)
        );
        output["coverage_tamper"] = dto::verdict(check);
        ok && rejected
    };
    output["passed"] = json!(verified && context_rejected && candidate_rejected && coverage_ok);
    Ok(output)
}
