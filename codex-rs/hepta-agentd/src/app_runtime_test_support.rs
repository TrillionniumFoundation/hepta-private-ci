use std::sync::Arc;

use codex_app_server::AppServerRuntimeOptions;
use codex_hepta_memory::CognitiveRuntime;

use super::AppServerModelToolProfile;
use super::app_server_runtime_options_for_agent_with_profile;
use crate::AgentdIdentity;
use crate::AgentdState;

pub(crate) fn app_server_runtime_options_for_agent_test_profile(
    identity: &AgentdIdentity,
    state: Arc<AgentdState>,
    cognitive_runtime: CognitiveRuntime,
    production_cognitive_mutation: Option<Arc<dyn codex_hepta_memory::ProductionCognitiveMutation>>,
    model_tools: AppServerModelToolProfile,
) -> std::io::Result<AppServerRuntimeOptions> {
    app_server_runtime_options_for_agent_with_profile(
        identity,
        state,
        cognitive_runtime,
        production_cognitive_mutation,
        model_tools,
    )
}
