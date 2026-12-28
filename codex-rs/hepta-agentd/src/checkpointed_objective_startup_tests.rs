//! Exercise the same configuration-to-owner startup used by Agentd runtime.

use std::fs::File;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_fleet::AgentLifecycle;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::*;
use crate::config::CheckpointedCanonicalIntelligenceConfig;
use crate::config::CheckpointedObjectiveOwnerConfig;
use crate::intelligence_authority_test_support::AuthorityDirectory;
use crate::intuition_policy_serving::ServingProfile;

struct StartupFixture {
    state: Arc<AgentdState>,
    owner: CheckpointedObjectiveOwnerConfig,
    canonical: Option<CheckpointedCanonicalIntelligenceConfig>,
    runner: Arc<AgentdIntelligenceProductRunnerV1>,
    provider: Arc<QueuedProvider>,
    request: crate::AuthBusObjectiveIngress,
    cutoff_unix_micros: u64,
    _authority: AuthorityDirectory,
    _writer_lock: Arc<File>,
    _directory: tempfile::TempDir,
}

impl StartupFixture {
    async fn open(serving_profile: ServingProfile) -> Self {
        let (directory, config, profile_file, checkpoint_file) =
            crate::config::checkpointed_objective_test_config();
        std::fs::set_permissions(
            &config.identity().home_root,
            std::fs::Permissions::from_mode(/*mode*/ 0o700),
        )
        .expect("private registered home");
        std::fs::write(&profile_file, profile_bytes()).expect("actual private profile");
        std::fs::set_permissions(
            &profile_file,
            std::fs::Permissions::from_mode(/*mode*/ 0o600),
        )
        .expect("private profile");
        let authority = crate::intelligence_authority_test_support::authority_test_directory()
            .expect("private authority directory");
        let observed = crate::authbus_ingress::now_ms().expect("clock") * 1_000;
        let cutoff_unix_micros = observed + 120_000_999;
        let (runner, invocation) = checkpointed_host_fixture(
            authority.path(),
            observed,
            cutoff_unix_micros,
            /*body_generation*/ 2,
        );
        let runner = Arc::new(runner);
        let provider = Arc::new(QueuedProvider {
            invocations: Mutex::new(VecDeque::from([invocation])),
            contexts: Mutex::new(Vec::new()),
        });
        let mut config = config
            .with_checkpointed_objective_owner(profile_file, checkpoint_file)
            .expect("select independent owner")
            .with_checkpointed_canonical_intelligence(runner.clone(), provider.clone())
            .expect("select complete independent pair");
        config
            .require_checkpointed_objective_compatibility()
            .expect("same runtime configuration check");
        assert!(config.objective_profile_file().is_none());
        assert!(config.intelligence_product_runner().is_none());
        assert!(config.intelligence_invocation_provider().is_none());
        let owner = config
            .checkpointed_objective_owner()
            .expect("selected owner");
        let canonical = config.take_checkpointed_canonical_intelligence();
        assert!(config.take_checkpointed_canonical_intelligence().is_none());
        let (identity, registry, writer_lock) = config.into_parts();
        let state = Arc::new(
            AgentdState::new_with_intuition_profile(
                identity,
                registry.clone(),
                /*event_capacity*/ 16,
                serving_profile,
            )
            .expect("explicit immutable serving profile"),
        );
        registry
            .compare_and_transition(
                &state.identity().agent_id,
                /*expected_generation*/ 1,
                AgentLifecycle::Running,
            )
            .expect("actual Running owner");
        state.refresh_generation().expect("current generation");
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
        state
            .mark_app_server_ready()
            .expect("ready owner before first reconciliation");

        let key = SigningKey::from_bytes(&[91; 32]);
        let trust_file = state
            .identity()
            .home_root
            .join("checkpointed-startup-trust.json");
        support::write_trust(&state, &key, &trust_file, /*revoked*/ false);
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
        let authbus_checkpoint = directory
            .path()
            .canonicalize()
            .expect("canonical root")
            .join("checkpointed-startup-authbus-checkpoint.json");
        std::fs::write(
            &authbus_checkpoint,
            serde_json::to_vec(&serde_json::json!({
                "schema_version": 1, "agent_id": state.identity().agent_id.as_str(),
                "generation": 1, "digest": frontier.to_string()
            }))
            .expect("checkpoint JSON"),
        )
        .expect("external AuthBus checkpoint");
        std::fs::set_permissions(
            &authbus_checkpoint,
            std::fs::Permissions::from_mode(/*mode*/ 0o600),
        )
        .expect("private checkpoint");
        let ingress = crate::authbus_ingress::TextIngress::open(
            state.identity(),
            trust_file,
            authbus_checkpoint,
        )
        .await
        .expect("actual AuthBus owner");
        state
            .authbus
            .set(Arc::new(ingress))
            .map_err(|_| ())
            .expect("attach AuthBus");
        let request = {
            let invocations = provider.invocations.lock().expect("qualified invocation");
            support::signed_request(
                &state,
                &key,
                invocations.front().expect("original qualified input"),
            )
        };
        Self {
            state,
            owner,
            canonical,
            runner,
            provider,
            request,
            cutoff_unix_micros,
            _authority: authority,
            _writer_lock: writer_lock,
            _directory: directory,
        }
    }

    fn start(&mut self) -> Result<(), AgentdError> {
        crate::runtime::checkpointed_objective::start(
            &self.state,
            self.owner.clone(),
            self.canonical.take(),
        )
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn configured_pair_is_attached_and_installed_before_first_ready_reconciliation() {
    let mut f = StartupFixture::open(ServingProfile::Development).await;
    assert!(f.state.automation_admission_ready().expect("ready"));
    assert!(f.state.checkpointed_objective_runtime.get().is_none());
    f.start().expect("actual runtime checkpointed startup");
    let host = f
        .state
        .checkpointed_objective_runtime
        .get()
        .expect("attached owner");
    let provider = {
        let host_state = host.state.lock().expect("owner state");
        assert!(
            host_state.canonical_sealed,
            "first ready reconciliation must seal"
        );
        let composition = host_state
            .canonical
            .as_ref()
            .expect("configured pair survived first seal");
        assert!(Arc::ptr_eq(&composition.runner, &f.runner));
        let provider: Arc<dyn AgentdCheckpointedIntelligenceInvocationProviderV1> =
            f.provider.clone();
        assert!(Arc::ptr_eq(&composition.provider, &provider));
        assert!(
            host_state
                .journal
                .records()
                .expect("actual empty journal")
                .is_empty()
        );
        provider
    };
    assert!(!f.state.canonical_intelligence_enabled());
    assert!(f.state.intelligence_product.get().is_none());
    assert!(f.state.intelligence_invocation.get().is_none());
    assert!(
        f.provider
            .contexts
            .lock()
            .expect("provider contexts")
            .is_empty()
    );
    assert!(matches!(
        f.state.install_checkpointed_canonical_intelligence(f.runner.clone(), provider),
        Err(AgentdError::Invalid(message)) if message.contains("already sealed")
    ));

    let objective_host::ObjectiveStartResult::Admitted(admitted) = host
        .submit(
            &f.state,
            f.request.clone(),
            f.state.current_generation().expect("current generation"),
        )
        .await
        .expect("configured startup reaches real canonical submission")
    else {
        panic!("configured canonical input must be admitted");
    };
    let records = host
        .state
        .lock()
        .expect("durable owner")
        .journal
        .records()
        .expect("read back actual durable publication")
        .into_iter()
        .cloned()
        .collect::<Vec<_>>();
    assert_eq!(records.len(), 1);
    let record = &records[0];
    assert_eq!(record.admission.deadline_unix_micros, f.cutoff_unix_micros);
    assert_eq!(admitted.admission.disposition, "compiled");
    assert!(!admitted.admission.idempotent);
    assert_eq!(
        admitted.execution,
        objective_host::objective_execution_binding(record, "compiled")
    );
    assert_eq!(
        admitted.execution.as_ref().expect("execution").deadline_ms,
        f.cutoff_unix_micros / 1_000
    );
    assert_eq!(f.state.active_run_count().expect("actual admitted run"), 1);
    assert_eq!(f.runner.telemetry().snapshot().tracked_run_dwell, 1);
    let contexts = f.provider.contexts.lock().expect("actual provider call");
    assert_eq!(contexts.len(), 1);
    assert!(!contexts[0].authenticated_replay());
    assert!(Arc::ptr_eq(&contexts[0].root, &host.owned_root));
    assert_eq!(
        contexts[0].original,
        RunStartProvenance::from_checkpointed_record(record).expect("same typed provenance")
    );
    contexts[0]
        .require_record(record)
        .expect("same original cutoff and record");
    contexts[0]
        .require_host(f.state.identity())
        .expect("same live retained owner root");
}

#[tokio::test]
async fn configured_pair_cannot_bypass_the_production_policy_host_requirement() {
    let mut f = StartupFixture::open(ServingProfile::Production).await;
    assert!(matches!(
        f.start(),
        Err(AgentdError::Invalid(message))
            if message == "agentd.intuition.service.production_product_host_required"
    ));
    let host = f
        .state
        .checkpointed_objective_runtime
        .get()
        .expect("attached before installation");
    let host_state = host.state.lock().expect("owner state");
    assert!(host_state.canonical.is_none());
    assert!(!host_state.canonical_sealed);
    drop(host_state);
    assert_eq!(f.state.active_run_count().expect("runs"), 0);
    assert!(
        f.provider
            .contexts
            .lock()
            .expect("provider contexts")
            .is_empty()
    );
}

#[tokio::test]
async fn configured_pair_rechecks_default_owner_isolation_at_startup() {
    let mut f = StartupFixture::open(ServingProfile::Development).await;
    f.state
        .intelligence_product
        .set(f.runner.clone())
        .map_err(|_| ())
        .expect("independently installed default owner");
    assert!(matches!(
        f.start(),
        Err(AgentdError::Invalid(message)) if message.contains("cannot replace configured default product owners")
    ));
    let host = f
        .state
        .checkpointed_objective_runtime
        .get()
        .expect("attached before installation");
    let host_state = host.state.lock().expect("owner state");
    assert!(host_state.canonical.is_none());
    assert!(!host_state.canonical_sealed);
    assert!(
        f.provider
            .contexts
            .lock()
            .expect("provider contexts")
            .is_empty()
    );
}

#[tokio::test]
async fn complete_configuration_pair_requires_its_owner_and_cannot_be_replaced() {
    let f = StartupFixture::open(ServingProfile::Development).await;
    let (_missing_owner, config, _profile, _checkpoint) =
        crate::config::checkpointed_objective_test_config();
    assert!(matches!(
        config.with_checkpointed_canonical_intelligence(f.runner.clone(), f.provider.clone()),
        Err(AgentdError::Invalid(message)) if message.contains("requires an explicit checkpointed owner")
    ));
    let (_owner, config, profile, checkpoint) = crate::config::checkpointed_objective_test_config();
    let config = config
        .with_checkpointed_objective_owner(profile, checkpoint)
        .expect("owner")
        .with_checkpointed_canonical_intelligence(f.runner.clone(), f.provider.clone())
        .expect("complete pair");
    assert!(matches!(
        config.with_checkpointed_canonical_intelligence(f.runner.clone(), f.provider.clone()),
        Err(AgentdError::Invalid(message)) if message.contains("already configured")
    ));
    let (_conflict_owner, config, profile, checkpoint) =
        crate::config::checkpointed_objective_test_config();
    let config = config
        .with_checkpointed_objective_owner(profile.clone(), checkpoint)
        .expect("owner")
        .with_checkpointed_canonical_intelligence(f.runner.clone(), f.provider)
        .expect("complete pair")
        .with_objective_profile_file(profile);
    assert!(
        config
            .require_checkpointed_objective_compatibility()
            .is_err()
    );
}

fn profile_bytes() -> Vec<u8> {
    let resource = |name: &str, class: &str| {
        serde_json::json!({
            "constraintId": format!("resource.{name}.ceiling"), "axis": format!("resource.{name}"),
            "class": class, "q32PerSourceUnit": 1, "evidenceSource": "objective.resource.profile"
        })
    };
    let constraints = serde_json::json!([{"sourceConstraintId": "latency.ceiling", "expectedUnit": "micros", "class": "task", "axis": "latency.micros"}]);
    let predicates = serde_json::json!([
        {"sourcePredicateId": "task.success", "expectedUnit": "ratio", "axis": "task.success.ratio"},
        {"sourcePredicateId": "task.terminal", "expectedUnit": "boolean", "axis": "task.terminal"}
    ]);
    let actions = serde_json::json!([
        {"sourceActionClass": "read", "actionId": "action.read"},
        {"sourceActionClass": "network", "actionId": "action.network"}
    ]);
    let soft_dimensions = serde_json::json!([{"sourceDimensionId": "quality", "expectedUnit": "ratio", "expectedDirection": "maximize", "dimension": "quality.ratio", "baselineWeightQ32": 2_147_483_648_i64}]);
    let evidence_requirements = serde_json::json!([{"sourceRequirementId": "evidence.quality", "axis": "evidence.confidence"}]);
    let resources = serde_json::json!({
        "timeMicros": resource("time", "task"), "tokenCount": resource("tokens", "task"),
        "computeMicros": resource("compute", "environment"), "memoryBytes": resource("memory", "environment"),
        "networkBytes": resource("network", "principal"), "externalEffectCount": resource("effects", "principal")
    });
    let risk = serde_json::json!({
        "evidenceSource": "objective.risk.profile", "class": "principal",
        "riskConstraintId": "risk.class", "riskAxis": "risk.class.value",
        "lowValueQ32": 0, "mediumValueQ32": 1, "highValueQ32": 2, "criticalValueQ32": 3,
        "rollbackConstraintId": "risk.rollback", "rollbackAxis": "risk.rollback.value",
        "rollbackNoneValueQ32": 0, "rollbackReversibleValueQ32": 1, "rollbackCompensatableValueQ32": 2, "rollbackIrreversibleValueQ32": 3,
        "compensationConstraintId": "risk.compensation", "compensationAxis": "risk.compensation.value",
        "compensationFalseValueQ32": 0, "compensationTrueValueQ32": 1,
        "abstentionConstraintId": "risk.abstention", "abstentionAxis": "risk.abstention.value",
        "abstentionRules": [{"sourceRule": "ask", "valueQ32": 1}]
    });
    let bytes = serde_json::to_vec(&serde_json::json!({
        "profileId": "objective.profile.agentd.v1", "profileRevision": 1,
        "expectedInputSchemaDigest": support::digest("schema-v1").to_string(),
        "expectedNormalizationProfileDigest": support::digest("normalization-v1").to_string(),
        "principalScopeDigest": support::digest("principal-scope").to_string(),
        "principalScope": "principal.alpha", "allowedLocales": ["en-US"],
        "maximumSourceAgeMicros": 60_000_000, "maximumFutureSkewMicros": 1_000_000,
        "deadlineRequired": true, "allowedTrustedSourceIdentities": ["adapter.console"],
        "constraints": constraints,
        "predicates": predicates,
        "actions": actions,
        "softDimensions": soft_dimensions,
        "evidenceRequirements": evidence_requirements,
        "resources": resources,
        "risk": risk
    }))
    .expect("strict profile bytes");
    assert_eq!(
        codex_hepta_objective::decode_admission_profile_json_v1(&bytes),
        Ok(crate::intelligence_product::test_objective_profile())
    );
    bytes
}
