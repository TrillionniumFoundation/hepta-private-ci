//! Exact signed Objective fixture format from objective_input_tests.rs at 07111fcb.
use super::*;
use codex_hepta_authbus::SignedMessageClaims;
fn digit_digest(byte: char) -> String {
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

pub(super) fn profile_json() -> Vec<u8> {
    let risk = json!({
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
    });
    serde_json::to_vec(&json!({
        "profileId": "objective.profile.production.v1",
        "profileRevision": 1,
        "expectedInputSchemaDigest": digit_digest('1'),
        "expectedNormalizationProfileDigest": digit_digest('2'),
        "principalScopeDigest": digit_digest('3'),
        "principalScope": "principal.production",
        "allowedLocales": ["en-US"],
        "maximumSourceAgeMicros": u64::MAX,
        "maximumFutureSkewMicros": 1000000,
        "deadlineRequired": true,
        "allowedTrustedSourceIdentities": ["issuer:test"],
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
        }, { "sourcePredicateId": "task.terminal", "expectedUnit": "boolean", "axis": "task.terminal" }],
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
            "timeMicros": resource("time", "task", 1),
            "tokenCount": resource("tokens", "task", 2),
            "computeMicros": resource("compute", "environment", 3),
            "memoryBytes": resource("memory", "environment", 4),
            "networkBytes": resource("network", "principal", 5),
            "externalEffectCount": resource("effects", "principal", 6)
        },
        "risk": risk
    }))
    .expect("profile json")
}

pub(super) fn request(
    identity: &AgentdIdentity,
    key: &SigningKey,
    sequence: u64,
    actions: &[&str],
) -> AuthBusObjectiveIngress {
    let mut source = json!({
        "requestId":format!("capture.{sequence}"),"principalScopeDigest":digit_digest('3'),
        "intentDigest":digit_digest('4'),"inputSchemaDigest":digit_digest('1'),
        "sourceTrustClass":"authorized_adapter","locale":"en-US",
        "observedAt":"1970-01-01T00:00:01Z","deadline":"9999-12-31T23:59:59Z",
        "structuredIntent":{
            "successPredicates":[{"predicateId":"task.success","unit":"ratio","comparator":"gte",
                "boundQ32":2147483648_i64,"evidenceSourceId":"observer.task","terminal":false}],
            "terminalConditions":[{"predicateId":"task.terminal","unit":"boolean","comparator":"eq",
                "boundQ32":4294967296_i64,"evidenceSourceId":"observer.task","terminal":true}],
            "legalActionClasses":actions,"forbiddenActionClasses":[],"confirmationActionClasses":[],
            "constraints":[{"constraintId":"latency.ceiling","unit":"micros","comparator":"lte",
                "boundQ32":5000,"evidenceSourceId":"observer.clock","terminal":false}],
            "softDimensions":[],"evidenceRequirements":[{"requirementId":"evidence.quality",
                "evidenceSourceId":"observer.evidence","minimumConfidencePpm":900000,"terminal":true}],
            "resources":{"timeMicros":10000,"tokenCount":1000,"computeMicros":50000,
                "memoryBytes":4096,"networkBytes":0,"externalEffectCount":0},
            "risk":{"riskClass":"low","abstentionRule":"ask","rollbackClass":"reversible","compensationRequired":false},
            "provenance":{"sourceDigest":digit_digest('5'),"normalizationProfileDigest":digit_digest('2')}
        }
    });
    let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source).unwrap()).unwrap();
    source["intentDigest"] = json!(
        canonical_objective_intent_digest_v1(&parsed)
            .unwrap()
            .to_string()
    );
    let mut request = AuthBusObjectiveIngress {
        issuer_id: "issuer:test".into(),
        key_epoch: 1,
        message_id: format!("objective:{sequence}"),
        sequence,
        expires_at_ms: now_ms().unwrap() + 60_000,
        signature_hex: String::new(),
        body: AuthBusObjectiveBody {
            frozen_credit_v1: None,
            spawn_generation: 1,
            run_id: format!("run.capture.{sequence}"),
            objective_revision: 1,
            source_envelope_json: serde_json::to_string(&source).unwrap(),
            runtime_body_digest: digest("runtime").to_string(),
            preference_state_digest: digest("preference").to_string(),
            model_tuple_digest: digest("model").to_string(),
            prompt_registry_digest: digest("prompt").to_string(),
            artifact_set_digest: digest("artifacts").to_string(),
            authority_epoch: 1,
        },
    };

    sign_request(identity, key, &mut request);
    request
}

pub(super) fn sign_request(
    identity: &AgentdIdentity,
    key: &SigningKey,
    request: &mut AuthBusObjectiveIngress,
) {
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(identity.agent_id.as_str().as_bytes());
    let claims = SignedMessageClaims {
        issuer_id: id(&request.issuer_id),
        key_epoch: Generation::new(request.key_epoch).unwrap(),
        message_id: id(&request.message_id),
        subject_id: id(identity.agent_id.as_str()),
        scope_digest: Digest32::of_bytes(&scope),
        payload_digest: Digest32::of_bytes(&serde_json::to_vec(&request.body).unwrap()),
        sequence: request.sequence,
        expires_at_ms: request.expires_at_ms,
    };
    request.signature_hex = key
        .sign(&claims.signing_bytes())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
}
