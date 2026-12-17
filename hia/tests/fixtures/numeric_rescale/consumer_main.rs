use codex_hepta_types::*;
use serde_json::json;
use serde_json::Value;
use std::io::Read;
use std::io::Write;

fn profile(value: u64) -> NumericProfileV1 {
    match value {
        0 => NumericProfileV1::HnmfPpmTowardZero,
        1 => NumericProfileV1::SignedQ24NearestTiesEven,
        2 => NumericProfileV1::SignedQ32NearestTiesEven,
        _ => panic!("fixture profile outside the closed native enum"),
    }
}

fn unit(value: u64) -> SignalUnitV1 {
    match value {
        0 => SignalUnitV1::Dimensionless,
        1 => SignalUnitV1::Metres,
        2 => SignalUnitV1::MetresPerSecond,
        3 => SignalUnitV1::MetresPerSecondSquared,
        4 => SignalUnitV1::Utility,
        _ => panic!("fixture unit outside the closed enum"),
    }
}

fn definition(label: &str) -> RegistryDefinitionV1 {
    let (name, body) = match label {
        "known" => ("normalization:identity", "scale=identity;clamp=none"),
        "other" => ("normalization:other", "scale=other;clamp=none"),
        _ => panic!("fixture registry definition is not declared"),
    };
    RegistryDefinitionV1::new(
        RegistryKindV1::Normalization,
        validate_id(name, IdProfileV1::Normalization).unwrap(),
        /*version*/ 1,
        body,
    )
    .unwrap()
}

fn normalization(label: &str) -> Digest32 {
    match label {
        "zero" => Digest32::ZERO,
        "unknown" => Digest32::of_bytes(b"unregistered-normalization"),
        "known" | "other" => definition(label).digest(),
        _ => panic!("fixture normalization label is not declared"),
    }
}

fn schema(case: &Value, prefix: &str, values: usize) -> NumericSignalSchemaV1 {
    let key = |suffix: &str| format!("{prefix}_{suffix}");
    let shape = case
        .get(key("shape"))
        .map(|value| {
            value
                .as_array()
                .unwrap()
                .iter()
                .map(|value| usize::try_from(value.as_u64().unwrap()).unwrap())
                .collect::<Vec<_>>()
        })
        .unwrap_or_else(|| vec![values]);
    NumericSignalSchemaV1 {
        profile: profile(case[key("profile")].as_u64().unwrap()),
        unit: unit(case.get(key("unit")).and_then(Value::as_u64).unwrap_or(0)),
        shape,
        minimum_raw: case
            .get(key("min"))
            .and_then(Value::as_i64)
            .unwrap_or(i64::MIN),
        maximum_raw: case
            .get(key("max"))
            .and_then(Value::as_i64)
            .unwrap_or(i64::MAX),
        normalization_digest: normalization(
            case.get(key("normalization"))
                .and_then(Value::as_str)
                .unwrap_or("known"),
        ),
    }
}

fn evaluate(case: &Value) -> Value {
    let values = case["values"]
        .as_array()
        .unwrap()
        .iter()
        .map(|value| value.as_i64().unwrap())
        .collect::<Vec<_>>();
    let source = NumericSignalV1 {
        schema: schema(case, "source", values.len()),
        values,
    };
    let target = schema(case, "target", source.values.len());
    let original = source.clone();
    let target_before = target.clone();
    let result = if case
        .get("registered")
        .and_then(Value::as_bool)
        .unwrap_or(false)
    {
        let defaults = json!(["known", "other"]);
        let norms = case
            .get("registry_normalizations")
            .unwrap_or(&defaults)
            .as_array()
            .unwrap()
            .iter()
            .map(|value| definition(value.as_str().unwrap()))
            .collect();
        let default_profiles = json!([0, 1, 2]);
        let profiles = case
            .get("registry_profiles")
            .unwrap_or(&default_profiles)
            .as_array()
            .unwrap()
            .iter()
            .map(|value| {
                NumericProfileDefinitionV1::canonical(profile(value.as_u64().unwrap())).unwrap()
            })
            .collect();
        let registry = ContractRegistryV1::new_with_numeric_profiles(norms, profiles).unwrap();
        rescale_signal_registered(&source, &target, &registry)
    } else {
        rescale_signal(&source, &target)
    };
    assert_eq!(source, original);
    assert_eq!(target, target_before);
    match result {
        Err(error) => json!({"error":format!("{error:?}")}),
        Ok((output, receipt)) => json!({
            "values":output.values,
            "schema":{
                "profile":output.schema.profile.id(),
                "unit":output.schema.unit.id(),
                "shape":output.schema.shape,
                "minimum_raw":output.schema.minimum_raw,
                "maximum_raw":output.schema.maximum_raw,
                "normalization_digest":output.schema.normalization_digest.to_string(),
            },
            "receipt":{
                "source_profile":receipt.source_profile.id(),
                "target_profile":receipt.target_profile.id(),
                "source_digest":receipt.source_digest.to_string(),
                "output_digest":receipt.output_digest.to_string(),
                "absolute_error_bound":{
                    "numerator":receipt.absolute_error_bound.numerator.to_string(),
                    "denominator":receipt.absolute_error_bound.denominator.to_string(),
                },
                "evidence_digest":receipt.evidence_digest.to_string(),
                "authority":format!("{:?}",receipt.authority),
            },
        }),
    }
}

fn main() {
    let mut raw = Vec::new();
    std::io::stdin().read_to_end(&mut raw).unwrap();
    let cases: Vec<Value> = serde_json::from_slice(&raw).unwrap();
    let output = cases.iter().map(evaluate).collect::<Vec<_>>();
    std::io::stdout()
        .write_all(&serde_json::to_vec(&output).unwrap())
        .unwrap();
}
