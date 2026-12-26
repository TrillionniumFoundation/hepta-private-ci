//! Per-canonical-run generation adapters built from the original sealed Prompt.
//! The host retains the explicit issuer, classification and calibrated-value
//! owners. This route holds weak references and creates no provider permission.

use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Weak;

use codex_app_server::AppServerObjectiveTurnOwnerV1;
use codex_extension_api::HostedGenerationSelectionObservationV1;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;
use codex_hepta_context_compiler::GenerationTokenizerArtifactRuntimeV1;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_types::Digest32;

use crate::AgentdAuthorityGenerationMaterialsV1;
use crate::AgentdCanonicalMemoryPolicyConfigurationV1;
use crate::AgentdCanonicalMemoryPolicyV1;
use crate::AgentdError;
use crate::AgentdGenerationMemoryAdaptersV1;
use crate::AgentdInitialMemorySourceV1;
use crate::AgentdMemoryClassificationOwnerV1;
use crate::PinnedMemoryContextValueOwnerV1;
use crate::prompt_runtime::PromptContextObservation;

use super::AgentdObjectiveMemoryTurnInputV1;
use super::AgentdObjectiveMemoryTurnRouteV1;
use super::SourceBuilder;
use super::invalid;
use super::policy_error;

/// Every selection is explicit host configuration. The generation observation
/// must come from the actual ModelClient; a matching catalog or a separately
/// created owner cannot bind that client's later physical request.
pub struct AgentdCanonicalGenerationMemoryTurnConfigurationV1 {
    pub runtime: GenerationTokenizerArtifactRuntimeV1,
    pub selection: GenerationTokenizerSelectionV1,
    pub generation: HostedGenerationSelectionObservationV1,
    pub authority_epoch: u64,
    pub scope_digest: Digest32,
    pub authority_domain_digest: Digest32,
    pub memory_token_budget: u64,
    pub truncation_policy_digest: Digest32,
    pub attempt_capacity: u16,
}

struct CanonicalGenerationBuilder {
    authority: Weak<AuthorityLeaseRegistry>,
    classification: Weak<AgentdMemoryClassificationOwnerV1>,
    values: Weak<PinnedMemoryContextValueOwnerV1>,
    config: AgentdCanonicalGenerationMemoryTurnConfigurationV1,
}

impl AgentdObjectiveMemoryTurnRouteV1 {
    /// Select the real per-run builder. Its policy is constructed only after
    /// the original canonical runner supplies that run's retained Prompt.
    /// Owners must remain held by their original host for the route lifetime.
    pub fn new_canonical_generation(
        memory: &Arc<ObjectiveMemoryInputOwnerV1>,
        host: &Arc<AppServerObjectiveTurnOwnerV1>,
        authority: &Arc<AuthorityLeaseRegistry>,
        classification: &Arc<AgentdMemoryClassificationOwnerV1>,
        values: &Arc<PinnedMemoryContextValueOwnerV1>,
        config: AgentdCanonicalGenerationMemoryTurnConfigurationV1,
    ) -> Result<Self, AgentdError> {
        if memory.host() != host.memory_input_host() {
            return Err(invalid(
                "canonical generation route has a different original Memory owner",
            ));
        }
        if config.authority_epoch == 0
            || config.scope_digest.is_zero()
            || config.authority_domain_digest.is_zero()
            || config.memory_token_budget == 0
            || config.truncation_policy_digest.is_zero()
            || config.attempt_capacity == 0
        {
            return Err(invalid(
                "canonical generation route requires explicit nonempty policy bounds",
            ));
        }
        memory.host().require_available().map_err(policy_error)?;
        config.generation.revalidate().map_err(policy_error)?;
        Ok(Self {
            memory: Arc::downgrade(memory),
            host: Arc::downgrade(host),
            source: Arc::new(CanonicalGenerationBuilder {
                authority: Arc::downgrade(authority),
                classification: Arc::downgrade(classification),
                values: Arc::downgrade(values),
                config,
            }),
        })
    }
}

impl SourceBuilder for CanonicalGenerationBuilder {
    fn build(
        &self,
        source: &AgentdInitialMemorySourceV1,
        cwd: PathBuf,
        input: &AgentdObjectiveMemoryTurnInputV1,
        prompt: PromptContextObservation,
    ) -> Result<Arc<dyn ObjectiveMemoryInputSourceFactoryV1>, AgentdError> {
        self.config.generation.revalidate().map_err(policy_error)?;
        prompt.revalidate().map_err(invalid)?;
        prompt
            .require_provider(
                &self.config.selection.provider_id,
                &self.config.selection.model,
            )
            .map_err(invalid)?;
        let authority = self
            .authority
            .upgrade()
            .ok_or_else(|| invalid("original canonical authority writer retired"))?;
        let classification = self
            .classification
            .upgrade()
            .ok_or_else(|| invalid("original canonical classification owner retired"))?;
        let values = self
            .values
            .upgrade()
            .ok_or_else(|| invalid("original canonical calibrated-value owner retired"))?;
        let policy = AgentdCanonicalMemoryPolicyV1::new(
            source,
            &prompt,
            self.config.selection.clone(),
            &self.config.generation,
            &classification,
            &values,
            AgentdCanonicalMemoryPolicyConfigurationV1 {
                memory_token_budget: self.config.memory_token_budget,
                truncation_policy_digest: self.config.truncation_policy_digest,
                scope_digest: self.config.scope_digest,
                authority_domain_digest: self.config.authority_domain_digest,
            },
        )?;
        let materials = AgentdAuthorityGenerationMaterialsV1::new(
            source,
            &authority,
            policy,
            self.config.authority_epoch,
            self.config.scope_digest,
            self.config.authority_domain_digest,
            self.config.attempt_capacity,
        )?;
        let adapters = AgentdGenerationMemoryAdaptersV1::new(
            self.config.runtime.clone(),
            self.config.selection.clone(),
            prompt.model_profile().clone(),
            materials,
        )?;
        // Actual Memory/rank reads and explicit CAS issuance happen once in the
        // physical-attempt path. Building this route does not perform them.
        self.config.generation.revalidate().map_err(policy_error)?;
        prompt.revalidate().map_err(invalid)?;
        source.physical_source_factory_for_canonical(
            cwd,
            input.memory_query.clone(),
            input.memory_limit,
            adapters,
            prompt,
        )
    }
}
