//! Historical signed Objective preparation qualifies the explicit test artifacts.
//! The current signed provider reads its own Memory and revalidates those owners.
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

#[path = "objective_memory_canonical_prompt_preparation.rs"]
mod prompt_preparation;

pub(super) struct GenerationState {
    pub(super) resource: Arc<GenerationFixture>,
    pub(super) generation: OnceLock<HostedGenerationSelectionObservationV1>,
    pub(super) calibration: Mutex<Option<CanonicalCalibrationFixture>>,
    prompt_assets: OnceLock<crate::prompt_runtime::PreparedCanonicalPromptFixture>,
    training_record: OnceLock<RunStartRecordV1>,
    training_actions: OnceLock<Vec<StableId>>,
    pub(super) classification: Mutex<Option<ClassificationFixture>>,
    config: OnceLock<Arc<Mutex<AgentdConfig>>>,
    memory: OnceLock<Weak<ObjectiveMemoryInputOwnerV1>>,
    host: OnceLock<Weak<AppServerObjectiveTurnOwnerV1>>,
    secret: bool,
    pub(super) memory_token_budget: u64,
    pub(super) user_text_suffix: String,
}

impl GenerationState {
    pub(super) fn new(resource: Arc<GenerationFixture>, secret: bool) -> Self {
        Self {
            resource,
            generation: OnceLock::new(),
            calibration: Mutex::new(None),
            prompt_assets: OnceLock::new(),
            training_record: OnceLock::new(),
            training_actions: OnceLock::new(),
            classification: Mutex::new(None),
            config: OnceLock::new(),
            memory: OnceLock::new(),
            host: OnceLock::new(),
            secret,
            memory_token_budget: 16_384,
            user_text_suffix: String::new(),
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
        self.prepare_historical_calibration(test).await?;
        self.prepare_historical_prompt(test).await?;
        Ok(())
    }

    async fn prepare_historical_calibration(&self, test: &FullFixture) -> Result<()> {
        let state = &test.agentd._fixture.state;
        let current = &test.agentd.request;
        assert_eq!(current.sequence, 2);
        assert!(state.cognitive_ranker.get().is_none());
        assert_eq!(test.observed.build_calls.load(Ordering::SeqCst), 0);
        assert_eq!(test.observed.plan_calls.load(Ordering::SeqCst), 0);
        let current_id = StableId::new(current.body.run_id.clone())?;
        assert!(test.agentd.owner.get(&current_id)?.is_none());
        let before_cut = super::super::cut_digest(&test.agentd).await;

        // Use the original signed publication/read route for another run. The
        // tested current body stays unchanged and is never pre-published.
        let mut historical = current.clone();
        historical.sequence = 1;
        historical.message_id = "objective:calibration-history:1".to_owned();
        historical.body.run_id = format!("calibration-history:{}", current.body.run_id);
        crate::authbus_dispatch::tests::objective_input_tests::sign_request(
            &test.agentd._fixture,
            &mut historical,
        );
        let crate::ObjectiveMemorySubmitOutcomeV1::Published { observation } = test
            .agentd
            .client
            .submit_objective_with_candidates_v1(
                historical.clone(),
                crate::ObjectiveMemoryQueryV1 {
                    query: "lemon".to_owned(),
                    limit: 4,
                },
            )
            .await?
        else {
            anyhow::bail!("independent historical training publication conflicted");
        };
        assert!(!observation.publication.idempotent);
        let crate::ObjectiveMemoryReadResultV1::Candidates {
            observation: memory,
        } = observation.read
        else {
            anyhow::bail!("original historical Memory candidate read refused");
        };
        assert!(!memory.selected_rank_policy_applied);
        assert_eq!(memory.candidates.len(), 2);
        let captured = test
            .agentd
            .owner
            .get(&StableId::new(historical.body.run_id.clone())?)?
            .ok_or_else(|| anyhow::anyhow!("actual historical publication absent"))?;
        let record = captured.record().clone();
        assert_eq!(record.snapshot.run_id.as_str(), historical.body.run_id);
        assert_ne!(record.snapshot.run_id.as_str(), current.body.run_id);
        assert_eq!(record.authentication.sequence, historical.sequence);
        assert_eq!(
            record.authentication.signed_body_digest,
            Digest32::of_bytes(&serde_json::to_vec(&historical.body)?),
        );
        assert_eq!(
            captured.record_digest().to_string(),
            observation.publication.publication_digest
        );
        assert_eq!(
            captured.chain_digest().to_string(),
            observation.publication.publication_chain_digest
        );
        assert_eq!(
            captured.publication_sequence(),
            observation.publication.publication_sequence
        );
        assert_eq!(record.snapshot.generation, state.current_generation()?);
        let items = super::items(&memory);
        let actions = items
            .iter()
            .map(crate::cognitive_action_id)
            .collect::<Result<Vec<_>, _>>()
            .map_err(anyhow::Error::msg)?;
        let config = Arc::clone(
            self.config
                .get()
                .ok_or_else(|| anyhow::anyhow!("actual configuration absent"))?,
        );
        let training_state = Arc::clone(state);
        let training_record = record.clone();
        let calibrated = tokio::task::spawn_blocking(move || {
            let config = config
                .lock()
                .map_err(|_| "actual configuration owner lock poisoned".to_owned())?;
            CanonicalCalibrationFixture::new(
                &config,
                training_state.as_ref(),
                &training_record,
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
            .map_err(|error| error.to_string())
        })
        .await?
        .map_err(anyhow::Error::msg)?;
        assert_eq!(calibrated.ranker.metrics().rankings_applied, 0);
        assert!(state.cognitive_ranker.get().is_none());
        assert!(test.agentd.owner.get(&current_id)?.is_none());
        assert!(
            test.agentd
                .client
                .run_status(historical.body.run_id)
                .await?
                .is_none()
        );
        assert_eq!(state.current_generation()?, record.snapshot.generation);
        assert_eq!(super::super::cut_digest(&test.agentd).await, before_cut);
        assert_eq!(test.observed.build_calls.load(Ordering::SeqCst), 0);
        assert_eq!(test.observed.plan_calls.load(Ordering::SeqCst), 0);
        assert!(self.training_actions.set(actions).is_ok());
        assert!(self.training_record.set(record).is_ok());
        let mut slot = self
            .calibration
            .lock()
            .map_err(|_| anyhow::anyhow!("calibration owner poisoned"))?;
        assert!(slot.is_none());
        *slot = Some(calibrated);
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
        let historical = self
            .generation
            .training_record
            .get()
            .ok_or_else(|| invalid("independent historical training record absent"))?;
        let current = objective.record();
        if identity != state.identity()
            || historical.snapshot.run_id == current.snapshot.run_id
            || historical.authentication.issuer_id != current.authentication.issuer_id
            || historical.authentication.key_epoch != current.authentication.key_epoch
            || historical.authentication.sequence.checked_add(1)
                != Some(current.authentication.sequence)
            || historical.admission.intent_digest != current.admission.intent_digest
            || historical.objective_function_v1_digest != current.objective_function_v1_digest
            || historical.snapshot.objective_digest != current.snapshot.objective_digest
            || historical.snapshot.authority_epoch != current.snapshot.authority_epoch
            || historical.snapshot.generation != current.snapshot.generation
            || current.snapshot.generation != state.current_generation()?
        {
            return Err(invalid(
                "current publication differs from the independently qualified task and owner",
            ));
        }
        let actions = items
            .iter()
            .map(crate::cognitive_action_id)
            .collect::<Result<Vec<_>, _>>()
            .map_err(invalid)?;
        if self.generation.training_actions.get() != Some(&actions) {
            return Err(invalid(
                "current Memory rows differ from the historical model's exact action inputs",
            ));
        }
        let (ranker, values) = {
            let owners = self
                .generation
                .calibration
                .lock()
                .map_err(|_| invalid("original calibration owner lock poisoned"))?;
            let calibrated = owners
                .as_ref()
                .ok_or_else(|| invalid("qualified historical owners absent"))?;
            let pin = calibrated.values.pin();
            if pin.task_digest != current.admission.intent_digest
                || pin.objective_protocol_digest != current.objective_function_v1_digest
                || pin.model_pin != calibrated.model_pin
                || pin.model_pin.objective_digest != current.snapshot.objective_digest
            {
                return Err(invalid(
                    "the complete selected model and Parameters pins differ",
                ));
            }
            calibrated
                .ranker
                .current_policy_digest(&identity.agent_id, identity.spawn_generation)
                .map_err(invalid)?;
            calibrated
                .values
                .require_identity(&identity.agent_id, identity.spawn_generation)
                .map_err(invalid)?;
            calibrated.values.revalidate().map_err(invalid)?;
            (
                Arc::clone(&calibrated.ranker),
                Arc::clone(&calibrated.values),
            )
        };
        assert_eq!(ranker.metrics().rankings_applied, 0);
        assert!(state.cognitive_ranker.set(ranker).is_ok());
        *self
            .observed
            .candidates
            .lock()
            .expect("original fixture rows") = Some(memory.observation().clone());
        let mut invocation = self.inner.build(identity, objective.record())?;
        invocation.inputs.objective_envelope = objective.source().clone();
        invocation.inputs.objective_profile = objective.profile().clone();
        invocation.inputs.objective_context = objective.context().clone();
        let resource = &self.generation.resource;
        let prompt_assets = self
            .generation
            .prompt_assets
            .get()
            .ok_or_else(|| invalid("original fixed Prompt preparation absent"))?;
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
        let prompt = prompt_assets.compile_current(
            &state.prompt_pipeline_owner(),
            objective,
            &invocation.request,
            resource.profile.clone(),
            self.observed
                .prompt_token_budget
                .lock()
                .expect("original complete request budget")
                .unwrap_or(resource.profile.maximum_context_tokens),
            &tokenizer,
        );
        let closed = tokenizer.close();
        let prompt = prompt.map_err(invalid)?;
        closed.map_err(invalid)?;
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
                memory_token_budget: self.generation.memory_token_budget,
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
                "Read the reference for signed request {}.{}",
                objective.source().request_id,
                self.generation.user_text_suffix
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
