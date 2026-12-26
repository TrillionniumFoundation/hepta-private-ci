use super::*;
use crate::checkpointed_objective_host as objective_host;
use crate::intelligence_authority_test_support::AuthorityDirectory;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

pub(super) struct HostFixture {
    pub(super) state: Arc<AgentdState>,
    pub(super) host: Arc<ObjectiveRuntimeHost>,
    pub(super) registry: FleetRegistry,
    pub(super) authority: AuthorityDirectory,
    pub(super) owner: tempfile::TempDir,
    key: SigningKey,
    trust_file: PathBuf,
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

impl HostFixture {
    pub(super) async fn open(profile: ObjectiveAdmissionProfileV1) -> Self {
        let (owner, registry, previous) =
            crate::state::checkpointed_objective_test_fixture().expect("registered Running owner");
        let identity = previous.identity().clone();
        drop(previous);
        // This distinct checkpointed owner is an explicit compatibility fixture.
        // Production still requires its authenticated policy host, while this
        // isolated composition rejects installed default product owners.
        let state = Arc::new(
            AgentdState::new_with_intuition_profile(
                identity,
                registry.clone(),
                /*event_capacity*/ 16,
                crate::intuition_policy_serving::ServingProfile::Test,
            )
            .expect("fresh owner"),
        );
        state.refresh_generation().expect("Running generation");
        std::fs::set_permissions(
            &state.identity().home_root,
            std::fs::Permissions::from_mode(/*mode*/ 0o700),
        )
        .expect("private home");
        let cognitive =
            codex_hepta_cognitive_store::DurableCognitiveStore::open(&state.identity().layout)
                .await
                .expect("actual cognitive owner");
        state
            .attach_cognitive_store(Arc::new(cognitive))
            .expect("attach cognitive owner");
        state
            .mark_runtime_prerequisites_ready()
            .expect("owner prerequisites");
        state.mark_app_server_ready().expect("ready owner");
        let key = SigningKey::from_bytes(&[91; 32]);
        let trust_file = state
            .identity()
            .home_root
            .join("checkpointed-canonical-trust.json");
        write_trust(&state, &key, &trust_file, /*revoked*/ false);
        let home = codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(
            &state.identity().home_root,
        )
        .expect("absolute home");
        let evidence = codex_hepta_evidence::HeptaEvidenceStore::open(
            &codex_state::SqliteConfig::from_sqlite_home(home),
        )
        .await
        .expect("actual evidence owner");
        let frontier = evidence
            .authbus_replay_frontier_digest()
            .await
            .expect("actual frontier");
        drop(evidence);
        let authbus_checkpoint = owner
            .path()
            .canonicalize()
            .expect("canonical root")
            .join("checkpointed-canonical-authbus-checkpoint.json");
        std::fs::write(
            &authbus_checkpoint,
            serde_json::to_vec(&serde_json::json!({
                "schema_version": 1, "agent_id": state.identity().agent_id.as_str(),
                "generation": 1, "digest": frontier.to_string()
            }))
            .expect("checkpoint JSON"),
        )
        .expect("checkpoint");
        std::fs::set_permissions(
            &authbus_checkpoint,
            std::fs::Permissions::from_mode(/*mode*/ 0o600),
        )
        .expect("private checkpoint");
        let ingress = crate::authbus_ingress::TextIngress::open(
            state.identity(),
            trust_file.clone(),
            authbus_checkpoint,
        )
        .await
        .expect("actual AuthBus owner");
        state
            .authbus
            .set(Arc::new(ingress))
            .map_err(|_| ())
            .expect("attach AuthBus");
        let profile = codex_hepta_objective::ValidatedAdmissionProfileV1::new(profile)
            .expect("frozen profile");
        let profile_digest = profile.profile_digest();
        let (journal, owned_root) = objective_host::open_run_start_store(
            state.identity(),
            profile_digest,
            owner
                .path()
                .canonicalize()
                .expect("canonical root")
                .join("canonical-run-checkpoint.json"),
        )
        .expect("actual distinct journal, retained root and external checkpoint");
        let replay_frontier =
            objective_host::replay_frontier(&journal).expect("actual replay state");
        let host = Arc::new(ObjectiveRuntimeHost {
            profile,
            profile_digest,
            owned_root,
            state: std::sync::Mutex::new(objective_host::ObjectiveHostState {
                journal,
                replay_frontier,
                canonical: None,
                canonical_sealed: false,
            }),
        });
        state
            .checkpointed_objective_runtime
            .set(Arc::clone(&host))
            .map_err(|_| ())
            .expect("install explicit objective host");
        let authority = crate::intelligence_authority_test_support::authority_test_directory()
            .expect("private authority directory");
        Self {
            state,
            host,
            registry,
            authority,
            owner,
            key,
            trust_file,
        }
    }

    pub(super) fn request(
        &self,
        invocation: &AgentdProductQualifiedInvocationV1,
    ) -> crate::AuthBusObjectiveIngress {
        signed_request(&self.state, &self.key, invocation)
    }
    pub(super) fn revoke(&self) {
        write_trust(
            &self.state,
            &self.key,
            &self.trust_file,
            /*revoked*/ true,
        );
    }
    pub(super) fn record(&self) -> RunStartRecordV1 {
        self.host
            .state
            .lock()
            .expect("host")
            .journal
            .get(&codex_hepta_types::StableId::new("run:agentd-intelligence").expect("run"))
            .expect("journal")
            .expect("durable publication")
            .clone()
    }
}
pub(super) fn signed_request(
    state: &AgentdState,
    key: &SigningKey,
    invocation: &AgentdProductQualifiedInvocationV1,
) -> crate::AuthBusObjectiveIngress {
    let invocation = &invocation.invocation;
    let mut request = crate::AuthBusObjectiveIngress {
        issuer_id: "adapter.console".to_string(),
        key_epoch: 1,
        message_id: "message.checkpointed.canonical".to_string(),
        sequence: 1,
        expires_at_ms: crate::authbus_ingress::now_ms().expect("clock") + 120_000,
        signature_hex: String::new(),
        body: crate::AuthBusObjectiveBody {
            spawn_generation: state.identity().spawn_generation,
            run_id: invocation.request.run_id.to_string(),
            objective_revision: invocation.inputs.objective_context.revision.get(),
            source_envelope_json: source_json(&invocation.inputs.objective_envelope),
            runtime_body_digest: digest("runtime-body").to_string(),
            preference_state_digest: digest("preference").to_string(),
            model_tuple_digest: digest("model").to_string(),
            prompt_registry_digest: digest("prompt").to_string(),
            artifact_set_digest: digest("artifact").to_string(),
            authority_epoch: invocation.request.snapshot.authority_epoch(),
            frozen_credit_v1: None,
        },
    };
    let payload = objective_host::objective_payload(
        state.identity(),
        &request.body,
        state.current_generation().expect("generation"),
    )
    .expect("original objective payload");
    let claims = objective_host::objective_claims(state.identity(), &request, &payload)
        .expect("original claims");
    request.signature_hex = key
        .sign(&claims.signing_bytes())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    request
}

pub(super) fn write_trust(
    state: &AgentdState,
    key: &SigningKey,
    path: &std::path::Path,
    revoked: bool,
) {
    let public_key_hex = key
        .verifying_key()
        .as_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    std::fs::write(path, serde_json::to_vec(&serde_json::json!({
        "schema_version": 1, "agent_id": state.identity().agent_id.as_str(),
        "issuer_id": "adapter.console", "key_epoch": 1,
        "public_key_hex": public_key_hex, "revoked": revoked, "thread_ids": ["checkpointed-canonical-test-route"]
    })).expect("trust JSON")).expect("current owner trust");
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("private trust");
}
fn source_json(source: &ObjectiveSourceEnvelopeV1) -> String {
    let intent = &source.structured_intent;
    let success = &intent.success_predicates[0];
    let terminal = &intent.terminal_conditions[0];
    let constraint = &intent.constraints[0];
    let soft = &intent.soft_dimensions[0];
    let evidence = &intent.evidence_requirements[0];
    let bytes = serde_json::to_vec(&serde_json::json!({
        "requestId": source.request_id,
        "principalScopeDigest": source.principal_scope_digest.to_string(),
        "intentDigest": source.intent_digest.to_string(),
        "structuredIntent": {
            "successPredicates": [{
                "predicateId": success.predicate_id, "unit": success.unit, "comparator": "gte",
                "boundQ32": success.bound_q32, "evidenceSourceId": success.evidence_source_id,
                "terminal": success.terminal
            }],
            "terminalConditions": [{
                "predicateId": terminal.predicate_id, "unit": terminal.unit, "comparator": "eq",
                "boundQ32": terminal.bound_q32, "evidenceSourceId": terminal.evidence_source_id,
                "terminal": terminal.terminal
            }],
            "legalActionClasses": intent.legal_action_classes,
            "forbiddenActionClasses": intent.forbidden_action_classes,
            "confirmationActionClasses": intent.confirmation_action_classes,
            "constraints": [{
                "constraintId": constraint.constraint_id, "unit": constraint.unit, "comparator": "lte",
                "boundQ32": constraint.bound_q32, "evidenceSourceId": constraint.evidence_source_id,
                "terminal": constraint.terminal
            }],
            "softDimensions": [{
                "dimensionId": soft.dimension_id, "unit": soft.unit, "direction": "maximize",
                "minimumWeightQ32": soft.minimum_weight_q32, "maximumWeightQ32": soft.maximum_weight_q32
            }],
            "evidenceRequirements": [{
                "requirementId": evidence.requirement_id, "evidenceSourceId": evidence.evidence_source_id,
                "minimumConfidencePpm": evidence.minimum_confidence_ppm, "terminal": evidence.terminal
            }],
            "resources": {
                "timeMicros": intent.resources.time_micros, "tokenCount": intent.resources.token_count,
                "computeMicros": intent.resources.compute_micros, "memoryBytes": intent.resources.memory_bytes,
                "networkBytes": intent.resources.network_bytes, "externalEffectCount": intent.resources.external_effect_count
            },
            "risk": {
                "riskClass": "low", "abstentionRule": intent.risk.abstention_rule,
                "rollbackClass": "reversible", "compensationRequired": intent.risk.compensation_required
            },
            "provenance": {
                "sourceDigest": intent.provenance.source_digest.to_string(),
                "normalizationProfileDigest": intent.provenance.normalization_profile_digest.to_string()
            }
        },
        "sourceTrustClass": "authorized_adapter", "locale": source.locale,
        "observedAt": source.observed_at, "deadline": source.deadline,
        "inputSchemaDigest": source.input_schema_digest.to_string()
    })).expect("exact source JSON");
    assert_eq!(
        codex_hepta_objective::decode_source_envelope_json_v1(&bytes),
        Ok(source.clone())
    );
    String::from_utf8(bytes).expect("UTF-8 source")
}
