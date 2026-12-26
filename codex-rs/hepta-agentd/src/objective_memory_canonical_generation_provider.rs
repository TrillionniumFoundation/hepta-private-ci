//! The actual signed Objective provider builds explicit qualification owners.
//! A single pre-attempt fixture read trains and evaluates exact artifacts.
//! The physical Core attempt later performs its own one original Memory read.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::Weak;
use std::sync::atomic::Ordering;

use anyhow::Result;
use codex_app_server::AppServerObjectiveTurnOwnerV1;
use codex_extension_api::HostedGenerationSelectionObservationV1;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::GenerationTokenizerArtifactV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::AgentdCanonicalGenerationMemoryTurnConfigurationV1;
use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceInvocationV2;
use crate::AgentdObjectiveMemoryTurnInputV1;
use crate::AgentdObjectiveMemoryTurnRouteV1;
use crate::AgentdPublishedObjectiveInputV1;
use crate::PreparedAgentdIntelligenceRunV1;

use super::FullFixture;
use super::Observed;
use super::calibration_fixture::CanonicalCalibrationFixture;
use super::generation_authority::ClassificationFixture;
use super::generation_fixture::GenerationFixture;

pub(super) struct GenerationState {
    pub(super) resource: Arc<GenerationFixture>,
    pub(super) generation: OnceLock<HostedGenerationSelectionObservationV1>,
    pub(super) calibration: Mutex<Option<CanonicalCalibrationFixture>>,
    pub(super) classification: Mutex<Option<ClassificationFixture>>,
    config: OnceLock<Arc<Mutex<AgentdConfig>>>,
    memory: OnceLock<Weak<ObjectiveMemoryInputOwnerV1>>,
    host: OnceLock<Weak<AppServerObjectiveTurnOwnerV1>>,
    secret: bool,
}

impl GenerationState {
    pub(super) fn new(resource: Arc<GenerationFixture>, secret: bool) -> Self {
        Self {
            resource,
            generation: OnceLock::new(),
            calibration: Mutex::new(None),
            classification: Mutex::new(None),
            config: OnceLock::new(),
            memory: OnceLock::new(),
            host: OnceLock::new(),
            secret,
        }
    }

    pub(super) async fn bind_actual_host(&self, test: &FullFixture) -> Result<()> {
        let config =
            test.agentd._fixture.config.as_ref().ok_or_else(|| {
                anyhow::anyhow!("original Starting configuration was not retained")
            })?;
        assert!(self.config.set(Arc::clone(config)).is_ok());
        assert!(self.memory.set(Arc::downgrade(&test._memory)).is_ok());
        assert!(self.host.set(Arc::downgrade(&test._host)).is_ok());
        let thread = super::policy(test._host.thread(test.thread).await)?;
        assert!(
            thread.generation_selection().await.is_err(),
            "a catalog entry must not manufacture a selected generation"
        );
        let selected = super::policy(
            thread
                .select_generation(self.resource.host_selection()?)
                .await,
        )?;
        let read = super::policy(thread.generation_selection().await)?;
        super::policy(selected.require_same_selection(&read))?;
        assert!(self.generation.set(read).is_ok());
        Ok(())
    }
}

pub(super) struct GenerationProvider {
    pub(super) inner: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    pub(super) observed: Arc<Observed>,
    pub(super) generation: Arc<GenerationState>,
}

fn invalid(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!("actual generation qualification: {error}"))
}

impl AgentdIntelligenceInvocationProviderV1 for GenerationProvider {
    fn build(
        &self,
        _: &AgentdIdentity,
        _: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the original signed publication is required");
    }

    fn memory_turn_input_from_admitted(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
        prepared: &PreparedAgentdIntelligenceRunV1,
    ) -> Result<AgentdObjectiveMemoryTurnInputV1, AgentdError> {
        super::super::Provider {
            inner: Arc::clone(&self.inner),
            observed: Arc::clone(&self.observed),
        }
        .memory_turn_input_from_admitted(identity, objective, prepared)
    }

    fn build_with_owner_sources(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV2, AgentdError> {
        assert_eq!(self.observed.build_calls.fetch_add(1, Ordering::SeqCst), 0);
        let state = self
            .observed
            .owner
            .get()
            .expect("original Agentd observation")
            .upgrade()
            .ok_or_else(|| invalid("original Agentd retired"))?;
        let source = objective.initial_memory_source()?;
        let memory =
            tokio::runtime::Handle::current().block_on(source.read_candidates("lemon", 4))?;
        assert_eq!(memory.observation().candidates.len(), 2);
        let items = super::items(memory.observation());
        let config = self
            .generation
            .config
            .get()
            .ok_or_else(|| invalid("actual configuration"))?;
        let calibrated = {
            let config = config
                .lock()
                .map_err(|_| invalid("actual configuration owner lock poisoned"))?;
            CanonicalCalibrationFixture::new(
                &config,
                objective.record(),
                "lemon",
                &items,
                &[
                    FixedQ32::from_raw(-(2_i64 << 32)),
                    FixedQ32::from_raw(3_i64 << 32),
                ],
                &[
                    FixedQ32::from_raw(1_i64 << 30),
                    FixedQ32::from_raw(3_i64 << 30),
                ],
            )
            .map_err(invalid)?
        };
        assert_eq!(calibrated.ranker.metrics().rankings_applied, 0);
        assert!(
            state
                .cognitive_ranker
                .set(Arc::clone(&calibrated.ranker))
                .is_ok()
        );
        let values = Arc::clone(&calibrated.values);
        *self
            .observed
            .candidates
            .lock()
            .expect("original fixture rows") = Some(memory.observation().clone());
        *self
            .generation
            .calibration
            .lock()
            .expect("original calibration owners") = Some(calibrated);
        let mut invocation = self.inner.build(identity, objective.record())?;
        invocation.inputs.objective_envelope = objective.source().clone();
        invocation.inputs.objective_profile = objective.profile().clone();
        invocation.inputs.objective_context = objective.context().clone();
        let resource = &self.generation.resource;
        // This is the original real engine, with a separate explicit Prompt
        // compilation lifetime. It is closed before the physical Core attempt.
        let tokenizer = GenerationTokenizerArtifactV1::prepare_for_attempt(
            resource.runtime.clone(),
            resource.selection.clone(),
            StableId::new(format!("prompt:{}", objective.record().snapshot.run_id))
                .map_err(invalid)?,
        )
        .map_err(invalid)?;
        assert_eq!(tokenizer.identity().map_err(invalid)?, resource.identity);
        let prompt = crate::prompt_runtime::canonical_memory_prompt_fixture(
            &state.prompt_pipeline_owner(),
            objective,
            &invocation.request,
            resource.profile.clone(),
            16_384,
            &tokenizer,
        );
        tokenizer.close().map_err(invalid)?;
        let scope = prompt.compilation().compiled.receipt().scope_digest();
        let domain = prompt
            .compilation()
            .compiled
            .receipt()
            .authority_domain_digest();
        let classification = ClassificationFixture::new(
            &source,
            &memory,
            objective.record(),
            scope,
            domain,
            self.generation.secret,
        )
        .map_err(invalid)?;
        assert!(
            classification
                .context_cut()
                .map_err(invalid)?
                .leases
                .is_empty(),
            "classification does not issue any Context admission"
        );
        let memory_owner = self
            .generation
            .memory
            .get()
            .and_then(Weak::upgrade)
            .ok_or_else(|| invalid("original Memory host retired"))?;
        let host = self
            .generation
            .host
            .get()
            .and_then(Weak::upgrade)
            .ok_or_else(|| invalid("actual App Server retired"))?;
        let generation = self
            .generation
            .generation
            .get()
            .ok_or_else(|| invalid("the actual ModelClient has no explicit selection"))?;
        let route = AgentdObjectiveMemoryTurnRouteV1::new_canonical_generation(
            &memory_owner,
            &host,
            &classification.registry,
            &classification.owner,
            &values,
            AgentdCanonicalGenerationMemoryTurnConfigurationV1 {
                runtime: resource.runtime.clone(),
                selection: resource.selection.clone(),
                generation: generation.clone(),
                authority_epoch: objective.record().snapshot.authority_epoch,
                scope_digest: scope,
                authority_domain_digest: domain,
                memory_token_budget: 16_384,
                truncation_policy_digest: Digest32::of_bytes(b"qualification.no-truncation"),
                attempt_capacity: 4,
            },
        )?;
        *self
            .generation
            .classification
            .lock()
            .expect("original classification owners") = Some(classification);
        assert!(
            state
                .objective_memory_turn_route
                .set(Arc::new(route))
                .is_ok()
        );
        let input = AgentdObjectiveMemoryTurnInputV1 {
            thread_id: *self.observed.thread.get().expect("actual embedded thread"),
            user_text: format!(
                "Read the reference for signed request {}.",
                objective.source().request_id
            ),
            memory_query: "lemon".to_owned(),
            memory_limit: 4,
        };
        assert!(self.observed.plan.set(input.clone()).is_ok());
        let prompt = objective
            .bind_memory_turn_to_current_prompt(
                prompt,
                input,
                resource.selection.provider_id.clone(),
                resource.selection.model.clone(),
            )
            .map_err(invalid)?;
        let (invocation, neuron) =
            crate::intelligence_product::current_memory_prompt_invocation_fixture(
                invocation, prompt,
            );
        *self
            .observed
            .neuron
            .lock()
            .expect("original MemoryCell owner") = Some(neuron);
        Ok(invocation)
    }
}

#[path = "objective_memory_canonical_learning_tests.rs"]
mod learning;
