use std::path::PathBuf;
use std::sync::Arc;

use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;

use super::AgentdInitialMemorySourceV1;
use super::AgentdMemoryPhysicalAdaptersV1;
use super::AgentdMemoryPhysicalScopeV1;
use super::invalid;
use super::model_error;
use super::source_now;
use crate::AgentdError;

struct PhysicalSourceFactory<A: AgentdMemoryPhysicalAdaptersV1> {
    source: AgentdInitialMemorySourceV1,
    cwd: PathBuf,
    query: String,
    limit: u16,
    adapters: Arc<A>,
    canonical_prompt: Option<crate::prompt_runtime::PromptContextObservation>,
}

impl AgentdInitialMemorySourceV1 {
    /// Retain only the original weak signed-Objective source and explicit
    /// production adapters. Core supplies its actual allocated IDs later; the
    /// explicit expected workspace remains bound and is checked at use.
    pub fn physical_source_factory<A: AgentdMemoryPhysicalAdaptersV1 + 'static>(
        &self,
        cwd: PathBuf,
        query: String,
        limit: u16,
        adapters: Arc<A>,
    ) -> Result<Arc<dyn ObjectiveMemoryInputSourceFactoryV1>, AgentdError> {
        if !cwd.is_absolute() || query.is_empty() || query.len() > 2048 || !(1..=4).contains(&limit)
        {
            return Err(invalid("physical Memory source factory bounds"));
        }
        source_now(self)?;
        Ok(Arc::new(PhysicalSourceFactory {
            source: self.clone(),
            cwd,
            query,
            limit,
            adapters,
            canonical_prompt: None,
        }))
    }

    pub(crate) fn physical_source_factory_for_canonical<
        A: AgentdMemoryPhysicalAdaptersV1 + 'static,
    >(
        &self,
        cwd: PathBuf,
        query: String,
        limit: u16,
        adapters: Arc<A>,
        original: crate::prompt_runtime::PromptContextObservation,
    ) -> Result<Arc<dyn ObjectiveMemoryInputSourceFactoryV1>, AgentdError> {
        if !cwd.is_absolute() || query.is_empty() || query.len() > 2048 || !(1..=4).contains(&limit)
        {
            return Err(invalid("canonical physical Memory source factory bounds"));
        }
        original.revalidate().map_err(invalid)?;
        source_now(self)?;
        Ok(Arc::new(PhysicalSourceFactory {
            source: self.clone(),
            cwd,
            query,
            limit,
            adapters,
            canonical_prompt: Some(original),
        }))
    }
}

impl<A: AgentdMemoryPhysicalAdaptersV1 + 'static> ObjectiveMemoryInputSourceFactoryV1
    for PhysicalSourceFactory<A>
{
    fn source_for_turn(
        &self,
        thread_id: &str,
        turn_id: &str,
    ) -> Result<Arc<dyn EphemeralModelInputContributor>, ModelProviderPolicyError> {
        let scope = AgentdMemoryPhysicalScopeV1 {
            thread_id: thread_id.to_owned(),
            turn_id: turn_id.to_owned(),
            cwd: self.cwd.clone(),
        };
        let mut input = self
            .source
            .physical_input(scope, self.query.clone(), self.limit, self.adapters.clone())
            .map_err(model_error)?;
        input.canonical_prompt = self.canonical_prompt.clone();
        Ok(Arc::new(input))
    }
}
