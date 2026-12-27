use codex_hepta_plasticity as hp;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::fmt::Display;
use std::str::FromStr;

pub fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str, String> {
    value
        .get(key)
        .and_then(Value::as_str)
        .ok_or_else(|| format!("missing string field {key}"))
}

pub fn parse<T: FromStr>(value: &Value, key: &str) -> Result<T, String>
where
    T::Err: Display,
{
    text(value, key)?
        .parse()
        .map_err(|error| format!("{key}: {error}"))
}

fn id(value: &Value, key: &str) -> Result<StableId, String> {
    StableId::new(text(value, key)?).map_err(|error| format!("{key}: {error}"))
}

fn q32(value: &Value, key: &str) -> Result<FixedQ32, String> {
    parse::<i64>(value, key).map(FixedQ32::from_raw)
}

pub fn array<'a>(value: &'a Value, key: &str) -> Result<&'a [Value], String> {
    value
        .get(key)
        .and_then(Value::as_array)
        .map(Vec::as_slice)
        .ok_or_else(|| format!("missing array field {key}"))
}

pub fn window(value: &Value) -> Result<hp::ProposalWindowV2, String> {
    Ok(hp::ProposalWindowV2 {
        window_id: id(value, "window_id")?,
        window_digest: parse(value, "window_digest")?,
    })
}

fn rule(value: &Value) -> Result<hp::ParameterMutationRuleV1, String> {
    let surface = match text(value, "surface")? {
        "LearnableParameter" => hp::ParameterMutationSurfaceV1::LearnableParameter,
        "Authority" => hp::ParameterMutationSurfaceV1::Authority,
        "Evaluator" => hp::ParameterMutationSurfaceV1::Evaluator,
        "Deletion" => hp::ParameterMutationSurfaceV1::Deletion,
        "RuntimeTopology" => hp::ParameterMutationSurfaceV1::RuntimeTopology,
        "Credential" => hp::ParameterMutationSurfaceV1::Credential,
        other => return Err(format!("unknown surface {other}")),
    };
    Ok(hp::ParameterMutationRuleV1 {
        parameter_id: id(value, "parameter_id")?,
        layer_id: id(value, "layer_id")?,
        surface,
        minimum_delta: q32(value, "minimum_delta")?,
        maximum_delta: q32(value, "maximum_delta")?,
    })
}

fn policy(value: &Value) -> Result<hp::ParameterMutationPolicyV1, String> {
    Ok(hp::ParameterMutationPolicyV1 {
        policy_id: id(value, "policy_id")?,
        mutation_grammar_digest: parse(value, "mutation_grammar_digest")?,
        selected_artifact_digest: parse(value, "selected_artifact_digest")?,
        window: window(&value["window"])?,
        rules: array(value, "rules")?
            .iter()
            .map(rule)
            .collect::<Result<_, _>>()?,
        policy_digest: parse(value, "policy_digest")?,
    })
}

fn signal(value: &Value) -> Result<hp::ParameterPlasticitySignalV3, String> {
    Ok(hp::ParameterPlasticitySignalV3 {
        layer_id: id(value, "layer_id")?,
        parameter_id: id(value, "parameter_id")?,
        eligibility: q32(value, "eligibility")?,
        modulator: q32(value, "modulator")?,
        learning_rate: q32(value, "learning_rate")?,
        lower_bound: q32(value, "lower_bound")?,
        upper_bound: q32(value, "upper_bound")?,
        evidence_digest: parse(value, "evidence_digest")?,
    })
}

pub fn profile(value: &Value) -> Result<hp::ParameterGeneratorProfileV3, String> {
    let norm_layers = array(value, "norm_layers")?
        .iter()
        .map(|layer| {
            Ok(hp::LayerNormDenominatorV2 {
                layer_id: id(layer, "layer_id")?,
                baseline_squared_l2_raw_q64: parse(layer, "baseline_squared_l2_raw_q64")?,
            })
        })
        .collect::<Result<_, String>>()?;
    let update_scales = array(value, "update_scales")?
        .iter()
        .map(|raw| {
            raw.as_str()
                .ok_or_else(|| "scale must be a decimal string".to_owned())?
                .parse::<i64>()
                .map(FixedQ32::from_raw)
                .map_err(|error| format!("scale: {error}"))
        })
        .collect::<Result<_, _>>()?;
    Ok(hp::ParameterGeneratorProfileV3 {
        selected_artifact_digest: parse(value, "selected_artifact_digest")?,
        window: window(&value["window"])?,
        norm_layers,
        mutation_policy: policy(&value["mutation_policy"])?,
        update_scales,
        signals: array(value, "signals")?
            .iter()
            .map(signal)
            .collect::<Result<_, _>>()?,
    })
}

pub fn expected(value: &Value) -> Result<Vec<StableId>, String> {
    array(value, "expected_parameters")?
        .iter()
        .map(|raw| {
            StableId::new(
                raw.as_str()
                    .ok_or_else(|| "expected ID must be a string".to_owned())?,
            )
            .map_err(|error| error.to_string())
        })
        .collect()
}

pub fn gaps(value: &Value) -> Result<Vec<hp::GeneratorCoverageGapV1>, String> {
    array(value, "gaps")?
        .iter()
        .map(|gap| {
            let reason = match text(gap, "reason")? {
                "MissingOwnerEvidence" => hp::GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
                "PolicyDisabled" => hp::GeneratorCoverageGapReasonV1::PolicyDisabled,
                "ProtectedSurface" => hp::GeneratorCoverageGapReasonV1::ProtectedSurface,
                "UnsupportedParameter" => hp::GeneratorCoverageGapReasonV1::UnsupportedParameter,
                other => return Err(format!("unknown gap reason {other}")),
            };
            Ok(hp::GeneratorCoverageGapV1 {
                parameter_id: id(gap, "parameter_id")?,
                reason,
                evidence_digest: parse(gap, "evidence_digest")?,
            })
        })
        .collect()
}

fn window_json(window: &hp::ProposalWindowV2) -> Value {
    json!({"window_id": window.window_id.as_str(), "window_digest": window.window_digest.to_string()})
}

pub fn generated(value: &hp::GeneratedParameterCandidateSetV3) -> Value {
    let layers: Vec<_> = value
        .norm_layers
        .iter()
        .map(|layer| {
            json!({"layer_id": layer.layer_id.as_str(),
            "baseline_squared_l2_raw_q64": layer.baseline_squared_l2_raw_q64.to_string()})
        })
        .collect();
    let candidates: Vec<_> = value.candidates.iter().map(|candidate| {
        let deltas: Vec<_> = candidate.parameter_deltas.iter().map(|delta| {
            json!({"layer_id": delta.layer_id.as_str(), "parameter_id": delta.parameter_id.as_str(),
                "delta": delta.delta.raw().to_string(), "lower_bound": delta.lower_bound.raw().to_string(),
                "upper_bound": delta.upper_bound.raw().to_string(), "evidence_digest": delta.evidence_digest.to_string()})
        }).collect();
        json!({"candidate_id": candidate.candidate_id.as_str(), "kind": format!("{:?}", candidate.kind),
            "parameter_deltas": deltas})
    }).collect();
    json!({"selected_artifact_digest": value.selected_artifact_digest.to_string(),
        "window": window_json(&value.window), "norm_layers": layers,
        "candidates": candidates, "generator_digest": value.generator_digest.to_string()})
}

pub fn coverage(value: &hp::GeneratorCoverageReceiptV1) -> Value {
    let gaps: Vec<_> = value
        .gaps
        .iter()
        .map(|gap| {
            json!({"parameter_id": gap.parameter_id.as_str(), "reason": format!("{:?}", gap.reason),
            "evidence_digest": gap.evidence_digest.to_string()})
        })
        .collect();
    json!({"expected_parameter_set_digest": value.expected_parameter_set_digest.to_string(),
        "actual_signal_set_digest": value.actual_signal_set_digest.to_string(), "gaps": gaps,
        "scale_policy_digest": value.scale_policy_digest.to_string(),
        "mutation_grammar_digest": value.mutation_grammar_digest.to_string(),
        "selected_artifact_digest": value.selected_artifact_digest.to_string(),
        "window": window_json(&value.window), "owner_frontier_digest": value.owner_frontier_digest.to_string(),
        "terminal": format!("{:?}", value.terminal), "coverage_digest": value.coverage_digest.to_string()})
}

pub fn verdict(result: Result<(), hp::ParameterGeneratorErrorV3>) -> Value {
    match result {
        Ok(()) => json!({"status": "ok"}),
        Err(error) => json!({"status": "error", "error": format!("{error:?}")}),
    }
}

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

pub fn digest(value: &Value, key: &str) -> Result<Digest32, String> {
    parse(value, key)
}
