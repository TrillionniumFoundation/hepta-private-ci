//! Explicit composition of the existing intelligence, policy and terminal owners.
//!
//! Deployment supplies every authority and owner. This module performs no
//! signing, default activation, provider invocation or runtime startup.

use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_learning_ledger::ActivatedLearningTrustV1;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::IntelligenceAuthorityVerifierV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;

/// Deployment-owned dependencies for one complete installation.
///
/// The authority file remains subject to the runner's per-use currentness
/// checks. The activated trust is shared by evaluation and the product policy;
/// the existing ledger must already carry that same trust snapshot. Terminal
/// learning must own the exact same Arc sink, not a second equal-valued writer.
/// The caller retains its terminal handle and connects its real invocation
/// provider separately; no HIA lease is treated as a canonical provider.
pub struct AgentdIntelligenceBootstrapV1 {
    pub authority_file: PathBuf,
    pub authority_verifier: IntelligenceAuthorityVerifierV1,
    pub evaluation_trust: ActivatedLearningTrustV1,
    pub invocation_provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    pub policy_pins: AgentdIntuitionPolicyPinsV2,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub shared_terminal: SharedTerminalRuntimeBootstrapV1,
}

/// Install the explicitly supplied owners together into an unconfigured host.
///
/// This consumes the configuration and dependencies. Failure returns no
/// partially installed configuration: its writer lock and owned terminal
/// receiver are dropped. External Arc owners remain owned by their callers.
/// Success does not run the terminal actor, invoke the provider or grant Replay,
/// artifact publication, effect, or evaluation authority.
pub fn bootstrap_agentd_intelligence_v1(
    config: AgentdConfig,
    bootstrap: AgentdIntelligenceBootstrapV1,
) -> Result<AgentdConfig, AgentdError> {
    if config.intelligence_product_runner().is_some()
        || config.intelligence_invocation_provider().is_some()
        || config.intuition_policy_host().is_some()
    {
        return Err(AgentdError::Invalid(
            "intelligence bootstrap requires empty owner slots".to_string(),
        ));
    }
    let AgentdIntelligenceBootstrapV1 {
        authority_file,
        authority_verifier,
        evaluation_trust,
        invocation_provider,
        policy_pins,
        learning,
        shared_terminal,
    } = bootstrap;
    let identity = config.identity();
    let host = Arc::new(
        AgentdIntuitionPolicyHostV1::new_product(
            identity.agent_id.clone(),
            identity.spawn_generation,
            Arc::new(evaluation_trust.verifier().clone()),
            policy_pins,
            learning,
        )
        .map_err(|error| AgentdError::Invalid(format!("intelligence bootstrap policy: {error}")))?,
    );
    shared_terminal.require_identity(identity)?;
    shared_terminal.require_policy_host(&host)?;
    let runner = Arc::new(
        AgentdIntelligenceProductRunnerV1::new(authority_file, authority_verifier)
            .and_then(|runner| runner.with_evaluation_trust(evaluation_trust))
            .map_err(|error| {
                AgentdError::Invalid(format!("intelligence bootstrap runner: {error}"))
            })?,
    );
    config
        .with_intuition_policy_host(host)?
        .with_shared_terminal_runtime(shared_terminal)?
        .with_intelligence_product_runner(runner)?
        .with_intelligence_invocation_provider(invocation_provider)
}
