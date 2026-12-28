//! The real daemon consumer with SQLite AuthBus, current Fleet and a published
//! RunStart. Synthetic evaluation rows exercise ProductRunner's receipt seal;
//! the explicit Test intuition profile does not qualify production deployment.

#[path = "intelligence_published_provider_tests.rs"]
mod published_provider;

use std::fs::OpenOptions;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_intelligence::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::compile_and_publish_objective_run_v1;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;

use super::Fixture;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdProductQualifiedInvocationV1;
use crate::intelligence_product::objective_start_fixture;
use crate::intuition_policy_serving::ServingProfile;

struct ProductProvider(Mutex<Option<AgentdProductQualifiedInvocationV1>>);

impl AgentdIntelligenceInvocationProviderV1 for ProductProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("configured ObjectiveStart must not call the legacy provider method");
    }

    fn build_product_qualified(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError> {
        Ok(self
            .0
            .lock()
            .unwrap()
            .take()
            .expect("single fixture invocation"))
    }
}

struct LegacyOnlyProvider;

impl AgentdIntelligenceInvocationProviderV1 for LegacyOnlyProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("missing product authorization must not fall back to legacy build");
    }
}

async fn configured_fixture() -> (
    Fixture,
    AgentdProductQualifiedInvocationV1,
    RunStartRecordV1,
) {
    let host = Fixture::with_profile(ServingProfile::Test).await;
    let identity = host.state.identity();
    let running = identity.spawn_generation + 1;
    let (runner, product) =
        objective_start_fixture(&identity.home_root, Generation::new(running).unwrap());
    assert_eq!(
        product.evaluation.qualification.authority,
        AuthorityPosture::DENY_ALL
    );
    let invocation = &product.invocation;
    let now = crate::authbus_ingress::now_ms().unwrap();
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(identity.agent_id.as_str().as_bytes());
    let claims = SignedMessageClaims {
        issuer_id: StableId::new("issuer:test").unwrap(),
        key_epoch: Generation::new(/*value*/ 1).unwrap(),
        message_id: StableId::new("message:product-objective").unwrap(),
        subject_id: StableId::new(identity.agent_id.as_str()).unwrap(),
        scope_digest: Digest32::of_bytes(&scope),
        payload_digest: invocation.request.snapshot.digest(),
        sequence: 1,
        expires_at_ms: now + 300_000,
    };
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(identity.home_root.join("product-run-start.journal"))
        .unwrap();
    let mut journal = DurableRunStartJournal::create(
        file,
        Digest32::of_bytes(b"product ObjectiveStart fixture"),
        /*max_records*/ 4,
    )
    .unwrap();
    let inputs = &invocation.inputs;
    let published = compile_and_publish_objective_run_v1(
        &inputs.objective_envelope,
        &inputs.objective_profile,
        &inputs.objective_context,
        ObjectiveRunBindingsV1 {
            authentication: RunStartAuthenticationV1 {
                issuer_id: claims.issuer_id.clone(),
                key_epoch: claims.key_epoch.get(),
                message_id: claims.message_id.clone(),
                sequence: claims.sequence,
                expires_at_ms: claims.expires_at_ms,
                scope_digest: claims.scope_digest,
                signed_body_digest: claims.payload_digest,
                signature: host.key.sign(&claims.signing_bytes()).to_bytes(),
            },
            run_id: invocation.request.run_id.clone(),
            runtime_body_digest: inputs.neural_tick.body_digest,
            preference_state_digest: Digest32::of_bytes(b"product fixture preferences"),
            model_tuple_digest: inputs.neural_config.model_digest,
            prompt_registry_digest: inputs.prompt_request.registry_snapshot_digest,
            artifact_set_digest: Digest32::of_bytes(b"product fixture artifact set"),
            authority_epoch: invocation.request.snapshot.authority_epoch(),
            generation: running,
            fence_digest: crate::state::objective_run_fence(identity, running)
                .parse()
                .unwrap(),
            expected_run_start_head: Digest32::ZERO,
        },
        &mut journal,
    )
    .unwrap();
    let record = journal
        .get(&published.run_start.run_id)
        .unwrap()
        .unwrap()
        .clone();
    invocation.validate(identity, &record).unwrap();
    assert!(record.admission.deadline_unix_micros / 1_000 > now);
    assert!(
        host.state
            .intelligence_product
            .set(Arc::new(runner))
            .is_ok()
    );
    (host, product, record)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_start_consumes_product_receipt_and_attaches_current_run_context() {
    let (host, product, record) = configured_fixture().await;
    let provider = ProductProvider(Mutex::new(Some(product)));
    assert!(
        host.state
            .intelligence_invocation
            .set(Arc::new(provider))
            .is_ok()
    );
    let admission = host
        .state
        .start_canonical_intelligence_for_fixture(&record)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(admission.disposition(), "canonical_ready");
    let status = host
        .state
        .response(
            /*request_id*/ 1,
            host.state.identity().spawn_generation,
            crate::AgentdMethod::RunStatus {
                run_id: record.snapshot.run_id.to_string(),
            },
        )
        .await
        .unwrap();
    let crate::AgentdPayload::RunStatus { run: Some(run) } = status.payload else {
        panic!("the real daemon coordinator must retain the admitted run");
    };
    assert_eq!(
        (
            run.phase,
            run.generation,
            run.fence_digest,
            run.authority_epoch,
            run.terminal_observed
        ),
        (
            crate::AgentRunPhase::ContextAttached,
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            record.snapshot.authority_epoch,
            false,
        ),
    );
    assert!(run.context_digest.is_some());
    assert!(run.compilation_receipt_digest.is_some());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_start_requires_migrated_product_provider_without_legacy_fallback() {
    let (host, _product, record) = configured_fixture().await;
    assert!(
        host.state
            .intelligence_invocation
            .set(Arc::new(LegacyOnlyProvider))
            .is_ok()
    );
    let result = host
        .state
        .start_canonical_intelligence_for_fixture(&record)
        .await;
    assert!(matches!(
        result,
        Err(AgentdError::Invalid(code))
            if code == "agentd.intelligence.product_qualification_required"
    ));
    assert_eq!(host.state.active_run_count().unwrap(), 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn compatibility_objective_admission_cannot_enter_the_physical_path() {
    let (host, product, record) = configured_fixture().await;
    assert!(
        host.state
            .intelligence_invocation
            .set(Arc::new(ProductProvider(Mutex::new(Some(product)))))
            .is_ok()
    );
    let admission = host
        .state
        .start_canonical_intelligence_for_fixture(&record)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(admission.disposition(), "canonical_ready");
    assert!(admission.policy_receipt().is_none());
    let error = admission.require_physical_admission().unwrap_err();
    assert!(
        error
            .to_string()
            .contains("physical.authenticated_policy_required")
    );
    // The original compatibility route and admitted context are untouched.
    assert!(
        host.state
            .complete_physical_intelligence(&record, &admission)
            .await
            .unwrap()
            .is_none()
    );
    assert_eq!(admission.disposition(), "canonical_ready");
}

struct MissingCommittedCellProvider(ProductProvider);

impl AgentdIntelligenceInvocationProviderV1 for MissingCommittedCellProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("committed Cell selection must not fall back to legacy build");
    }

    fn build_product_qualified(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError> {
        self.0.build_product_qualified(identity, record)
    }

    fn canonical_neural_profile(&self) -> crate::AgentdCanonicalNeuralProfileV1 {
        crate::AgentdCanonicalNeuralProfileV1::CommittedCell
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn declared_committed_cell_requires_its_owner_without_sparse_fallback() {
    let (host, product, record) = configured_fixture().await;
    assert!(
        host.state
            .intelligence_invocation
            .set(Arc::new(MissingCommittedCellProvider(ProductProvider(
                Mutex::new(Some(product))
            ))))
            .is_ok()
    );
    let result = host
        .state
        .start_canonical_intelligence_for_fixture(&record)
        .await;
    assert!(matches!(result, Err(AgentdError::Invalid(code))
        if code == "agentd.intelligence.committed_cell_owner_required"));
    assert_eq!(host.state.active_run_count().unwrap(), 0);
}

struct SelectedCellOwner(codex_hepta_neuron::CellScopeV1);

impl crate::AgentdCellStageV1 for SelectedCellOwner {
    fn scope(&self) -> &codex_hepta_neuron::CellScopeV1 {
        &self.0
    }

    fn complete(
        &mut self,
        _input: &codex_hepta_intelligence::CanonicalPortInputV1,
        _template: codex_hepta_intuition::CalibratedDecisionRequestV1,
    ) -> Result<crate::AgentdCellStageCompletionV1, codex_hepta_intelligence::CanonicalPortFailureV1>
    {
        panic!("provider selection must not execute the Cell before canonical preparation");
    }
}

struct CommittedCellProvider {
    product: ProductProvider,
    scope: codex_hepta_neuron::CellScopeV1,
    opened: Arc<std::sync::atomic::AtomicUsize>,
}

impl AgentdIntelligenceInvocationProviderV1 for CommittedCellProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("committed Cell selection must not call the legacy builder");
    }

    fn build_product_qualified(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError> {
        self.product.build_product_qualified(identity, record)
    }

    fn canonical_neural_profile(&self) -> crate::AgentdCanonicalNeuralProfileV1 {
        crate::AgentdCanonicalNeuralProfileV1::CommittedCell
    }

    fn cell_stage(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Box<dyn crate::AgentdCellStageV1>, AgentdError> {
        assert_eq!(self.scope.agent_id.as_str(), identity.agent_id.as_str());
        assert_eq!(self.scope.run_id, record.snapshot.run_id);
        self.opened
            .fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        Ok(Box::new(SelectedCellOwner(self.scope.clone())))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn declared_cell_selects_its_owner_in_the_original_provider_window() {
    let (host, product, record) = configured_fixture().await;
    let identity = host.state.identity().clone();
    let scope = codex_hepta_neuron::CellScopeV1 {
        agent_id: StableId::new(identity.agent_id.as_str()).unwrap(),
        cell_id: StableId::new("cell.provider-selection").unwrap(),
        run_id: record.snapshot.run_id.clone(),
        principal_digest: product
            .invocation
            .inputs
            .objective_profile
            .principal_scope_digest,
    };
    let opened = Arc::new(std::sync::atomic::AtomicUsize::new(/*v*/ 0));
    let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> =
        Arc::new(CommittedCellProvider {
            product: ProductProvider(Mutex::new(Some(product))),
            scope: scope.clone(),
            opened: Arc::clone(&opened),
        });
    let runner = host.state.intelligence_product.get().unwrap();
    let (_, context) = runner
        .build_host_contextual_invocation(
            Arc::clone(&provider),
            identity.clone(),
            record.clone(),
            /*writer*/ None,
        )
        .await
        .expect("qualified provider in original window");
    let deadline = context.deadline();
    let selected = runner
        .build_host_cell_preparation(provider, identity.clone(), record.clone(), context.clone())
        .await
        .expect("declared Cell owner")
        .expect("Cell profile selected");
    assert_eq!(
        selected.expected_scopes,
        crate::AgentdCanonicalCellScopesV1::Single(scope)
    );
    assert_eq!(opened.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert_eq!(context.deadline(), deadline);

    // The legacy default has an explicit Sparse contract and never opens Cell.
    let ordinary = runner
        .build_host_cell_preparation(Arc::new(LegacyOnlyProvider), identity, record, context)
        .await
        .expect("ordinary provider compatibility");
    assert!(ordinary.is_none());
    assert_eq!(host.state.active_run_count().unwrap(), 0);
}
