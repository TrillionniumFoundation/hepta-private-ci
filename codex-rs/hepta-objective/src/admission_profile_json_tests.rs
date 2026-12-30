use pretty_assertions::assert_eq;
use serde_json::json;

use super::*;

fn digest(byte: char) -> String {
    byte.to_string().repeat(64)
}

fn resource(name: &str, class: &str, suffix: usize) -> serde_json::Value {
    json!({
        "constraintId": format!("resource.{name}.{suffix}"),
        "axis": format!("resource.{name}"),
        "class": class,
        "q32PerSourceUnit": 1,
        "evidenceSource": "profile.resource"
    })
}

fn profile_json() -> Vec<u8> {
    serde_json::to_vec(&json!({
        "profileId": "objective.profile.production.v1",
        "profileRevision": 1,
        "expectedInputSchemaDigest": digest('1'),
        "expectedNormalizationProfileDigest": digest('2'),
        "principalScopeDigest": digest('3'),
        "principalScope": "principal.production",
        "allowedLocales": ["en-US"],
        "maximumSourceAgeMicros": 60000000,
        "maximumFutureSkewMicros": 1000000,
        "deadlineRequired": true,
        "allowedTrustedSourceIdentities": ["issuer.production"],
        "constraints": [{
            "sourceConstraintId": "latency.ceiling",
            "expectedUnit": "micros",
            "class": "task",
            "axis": "latency.micros"
        }],
        "predicates": [{
            "sourcePredicateId": "task.success",
            "expectedUnit": "ratio",
            "axis": "task.success.ratio"
        }],
        "actions": [{
            "sourceActionClass": "read",
            "actionId": "action.read"
        }],
        "softDimensions": [{
            "sourceDimensionId": "quality",
            "expectedUnit": "ratio",
            "expectedDirection": "maximize",
            "dimension": "quality.ratio",
            "baselineWeightQ32": 2147483648_i64
        }],
        "evidenceRequirements": [{
            "sourceRequirementId": "evidence.quality",
            "axis": "evidence.confidence"
        }],
        "resources": {
            "timeMicros": resource("time", "task", /*suffix*/ 1),
            "tokenCount": resource("tokens", "task", /*suffix*/ 2),
            "computeMicros": resource("compute", "environment", /*suffix*/ 3),
            "memoryBytes": resource("memory", "environment", /*suffix*/ 4),
            "networkBytes": resource("network", "principal", /*suffix*/ 5),
            "externalEffectCount": resource("effects", "principal", /*suffix*/ 6)
        },
        "risk": {
            "evidenceSource": "profile.risk",
            "class": "principal",
            "riskConstraintId": "risk.class",
            "riskAxis": "risk.value",
            "lowValueQ32": 0,
            "mediumValueQ32": 1,
            "highValueQ32": 2,
            "criticalValueQ32": 3,
            "rollbackConstraintId": "risk.rollback",
            "rollbackAxis": "risk.rollback.value",
            "rollbackNoneValueQ32": 0,
            "rollbackReversibleValueQ32": 1,
            "rollbackCompensatableValueQ32": 2,
            "rollbackIrreversibleValueQ32": 3,
            "compensationConstraintId": "risk.compensation",
            "compensationAxis": "risk.compensation.value",
            "compensationFalseValueQ32": 0,
            "compensationTrueValueQ32": 1,
            "abstentionConstraintId": "risk.abstention",
            "abstentionAxis": "risk.abstention.value",
            "abstentionRules": [{ "sourceRule": "ask", "valueQ32": 1 }]
        }
    }))
    .expect("profile json")
}

#[test]
fn strict_profile_json_decodes_and_validates_digest_semantics() {
    let profile = decode_admission_profile_json_v1(&profile_json()).expect("profile");
    assert_eq!(
        profile.profile_id.as_str(),
        "objective.profile.production.v1"
    );
    assert_eq!(
        profile.allowed_trusted_source_identities[0].as_str(),
        "issuer.production"
    );
    assert!(!profile.digest().expect("digest").is_zero());
}

#[test]
fn profile_json_rejects_unknown_fields_and_oversize_input() {
    let mut value: serde_json::Value = serde_json::from_slice(&profile_json()).expect("json");
    value
        .as_object_mut()
        .expect("object")
        .insert("unknown".into(), json!(true));
    let bytes = serde_json::to_vec(&value).expect("bytes");
    assert!(matches!(
        decode_admission_profile_json_v1(&bytes),
        Err(ObjectiveAdmissionProfileJsonError::InvalidJson { .. })
    ));
    let oversized = vec![b' '; MAX_OBJECTIVE_ADMISSION_PROFILE_JSON_BYTES + 1];
    assert!(matches!(
        decode_admission_profile_json_v1(&oversized),
        Err(ObjectiveAdmissionProfileJsonError::InputTooLarge { .. })
    ));
}

#[test]
fn profile_json_rejects_unregistered_risk_ordering() {
    let mut value: serde_json::Value = serde_json::from_slice(&profile_json()).expect("json");
    value["risk"]["mediumValueQ32"] = json!(-1);
    let bytes = serde_json::to_vec(&value).expect("bytes");
    assert!(matches!(
        decode_admission_profile_json_v1(&bytes),
        Err(ObjectiveAdmissionProfileJsonError::Admission(
            ObjectiveAdmissionError::InvalidProfile("risk ordering")
        ))
    ));
}

#[test]
fn profile_json_rejects_reserved_alias_and_semantic_collision() {
    let original: serde_json::Value = serde_json::from_slice(&profile_json()).expect("json");
    let mut reserved = original.clone();
    reserved["actions"][0]["actionId"] = json!("abstain");
    let mut alias = original.clone();
    let mut action = alias["actions"][0].clone();
    action["sourceActionClass"] = json!("read.other");
    alias["actions"]
        .as_array_mut()
        .expect("actions")
        .push(action);
    let mut collision = original;
    collision["evidenceRequirements"][0]["sourceRequirementId"] = json!("latency.ceiling");
    for (value, reason) in [
        (reserved, "reserved abstain action target"),
        (alias, "duplicate action target"),
        (collision, "global semantic identity collision"),
    ] {
        assert_eq!(
            decode_admission_profile_json_v1(&serde_json::to_vec(&value).expect("encoded")),
            Err(ObjectiveAdmissionProfileJsonError::Admission(
                ObjectiveAdmissionError::InvalidProfile(reason),
            )),
        );
    }
}
