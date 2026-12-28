//! Authenticated ObjectiveStart input for the real first product path.
//! Only this host fixture owns the admission profile and issuer key.
use crate::TestResult;
use crate::owners;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AuthBusObjectiveBody;
use codex_hepta_agentd::AuthBusObjectiveIngress;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_objective::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::json;
use std::path::Path;

pub(super) struct ObjectiveSource {
    pub profile: ObjectiveAdmissionProfileV1,
    pub envelope: ObjectiveSourceEnvelopeV1,
    pub objective_digest: Digest32,
    profile_bytes: Vec<u8>,
    envelope_bytes: Vec<u8>,
    issuer: SigningKey,
}

impl ObjectiveSource {
    pub fn new(now_ms: u64) -> TestResult<Self> {
        let profile_bytes = profile_json();
        let profile = decode_admission_profile_json_v1(&profile_bytes)?;
        let mut source = json!({
            "requestId":"objective.native.first-path","principalScopeDigest":digit_digest('3'),
            "intentDigest":digit_digest('4'),"inputSchemaDigest":digit_digest('1'),
            "sourceTrustClass":"authorized_adapter","locale":"en-US",
            "observedAt":"1970-01-01T00:00:01Z","deadline":"9999-12-31T23:59:59Z",
            "structuredIntent":{
                "successPredicates":[{"predicateId":"task.success","unit":"ratio","comparator":"gte",
                    "boundQ32":2147483648_i64,"evidenceSourceId":"observer.task","terminal":false}],
                "terminalConditions":[{"predicateId":"task.terminal","unit":"boolean","comparator":"eq",
                    "boundQ32":4294967296_i64,"evidenceSourceId":"observer.task","terminal":true}],
                "legalActionClasses":["read"],"forbiddenActionClasses":[],"confirmationActionClasses":[],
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
        let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source)?)?;
        source["intentDigest"] = json!(canonical_objective_intent_digest_v1(&parsed)?.to_string());
        let envelope_bytes = serde_json::to_vec(&source)?;
        let envelope = decode_source_envelope_json_v1(&envelope_bytes)?;
        let context = ObjectiveAdmissionContextV1 {
            revision: Revision::new(1)?,
            now_unix_micros: now_ms
                .checked_mul(1_000)
                .ok_or("objective clock overflow")?,
            selected_profile_digest: profile.digest()?,
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: StableId::new("issuer:test")?,
                source_digest: envelope.structured_intent.provenance.source_digest,
            },
        };
        let objective = admit_and_compile_objective_v1(&envelope, &profile, &context)?
            .compile_result
            .map_err(|receipt| format!("objective compilation conflict: {receipt:?}"))?;
        Ok(Self {
            profile,
            envelope,
            objective_digest: objective.objective.semantic_digest,
            profile_bytes,
            envelope_bytes,
            issuer: SigningKey::from_bytes(&[55; 32]),
        })
    }

    pub fn admission_context(&self, now_ms: u64) -> TestResult<ObjectiveAdmissionContextV1> {
        Ok(ObjectiveAdmissionContextV1 {
            revision: Revision::new(1)?,
            now_unix_micros: now_ms
                .checked_mul(1_000)
                .ok_or("objective clock overflow")?,
            selected_profile_digest: self.profile.digest()?,
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: StableId::new("issuer:test")?,
                source_digest: self.envelope.structured_intent.provenance.source_digest,
            },
        })
    }

    pub async fn configure(&self, config: AgentdConfig, root: &Path) -> TestResult<AgentdConfig> {
        let identity = config.identity();
        // Admission reads both owner-managed files from the canonical Agent
        // home. The independent replay checkpoint stays outside that home.
        let trust_file = identity.home_root.join("objective-authbus-trust.json");
        let profile_file = identity.home_root.join("objective-profile.json");
        let checkpoint_file = root.join("objective-authbus-checkpoint.json");
        let public_key_hex = self
            .issuer
            .verifying_key()
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let trust = json!({"schema_version":1,"agent_id":identity.agent_id.as_str(),
            "issuer_id":"issuer:test","key_epoch":1,"public_key_hex":public_key_hex,
            "revoked":false,"thread_ids":["thread:test"]});
        // The same evidence owner creates its empty replay frontier before the
        // daemon acquires it. Close this handle before starting the runtime.
        let evidence = HeptaEvidenceStore::open(&codex_state::SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::from_absolute_path(&identity.home_root)?,
        ))
        .await?;
        let frontier = evidence.authbus_replay_frontier_digest().await?;
        drop(evidence);
        let checkpoint = json!({"schema_version":1,"agent_id":identity.agent_id.to_string(),
            "generation":1,"digest":frontier.to_string()});
        for (path, bytes) in [
            (&trust_file, serde_json::to_vec(&trust)?),
            (&profile_file, self.profile_bytes.clone()),
            (&checkpoint_file, serde_json::to_vec(&checkpoint)?),
        ] {
            use std::io::Write;
            use std::os::unix::fs::OpenOptionsExt;
            let mut file = std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(path)?;
            file.write_all(&bytes)?;
            file.sync_all()?;
        }
        Ok(config
            .with_authbus_trust_file(trust_file)
            .with_authbus_checkpoint_file(checkpoint_file)
            .with_objective_profile_file(profile_file))
    }

    pub fn request(&self, identity: &AgentdIdentity) -> TestResult<AuthBusObjectiveIngress> {
        let mut request = AuthBusObjectiveIngress {
            issuer_id: "issuer:test".into(),
            key_epoch: 1,
            message_id: "objective:native-first-path".into(),
            sequence: 1,
            expires_at_ms: owners::now_ms()? + 60_000,
            signature_hex: String::new(),
            body: AuthBusObjectiveBody {
                frozen_credit_v1: None,
                spawn_generation: identity.spawn_generation,
                run_id: "run:objective-native-first-path".into(),
                objective_revision: 1,
                source_envelope_json: String::from_utf8(self.envelope_bytes.clone())?,
                runtime_body_digest: owners::digest("objective-native-body").to_string(),
                preference_state_digest: owners::digest("objective-native-preference").to_string(),
                model_tuple_digest: owners::digest("objective-native-model").to_string(),
                prompt_registry_digest: owners::digest("objective-native-prompt").to_string(),
                artifact_set_digest: owners::digest("objective-native-artifacts").to_string(),
                authority_epoch: 11,
            },
        };
        let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
        scope.extend_from_slice(identity.agent_id.as_str().as_bytes());
        let claims = SignedMessageClaims {
            issuer_id: StableId::new(&request.issuer_id)?,
            key_epoch: Generation::new(request.key_epoch)?,
            message_id: StableId::new(&request.message_id)?,
            subject_id: StableId::new(identity.agent_id.as_str())?,
            scope_digest: Digest32::of_bytes(&scope),
            payload_digest: Digest32::of_bytes(&serde_json::to_vec(&request.body)?),
            sequence: request.sequence,
            expires_at_ms: request.expires_at_ms,
        };
        request.signature_hex = self
            .issuer
            .sign(&claims.signing_bytes())
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        Ok(request)
    }
}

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

fn profile_json() -> Vec<u8> {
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
    .unwrap_or_else(|error| panic!("profile json: {error:?}"))
}
