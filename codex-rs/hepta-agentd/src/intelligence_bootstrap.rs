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
/// checks. Evaluation, product policy and ledger must use the same activated
/// trust distribution. Terminal learning must own the exact same Arc sink,
/// not a second equal-valued writer. The caller retains its terminal handle
/// and supplies its real invocation provider; no HIA lease is treated as one.
pub struct AgentdIntelligenceBootstrapV1 {
    pub authority_file: PathBuf,
    pub authority_verifier: IntelligenceAuthorityVerifierV1,
    pub evaluation_trust: ActivatedLearningTrustV1,
    pub invocation_provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    pub policy_pins: AgentdIntuitionPolicyPinsV2,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub shared_terminal: SharedTerminalRuntimeBootstrapV1,
}

/// Install explicitly supplied dependencies after all checks have passed.
///
/// Failure leaves the borrowed configuration and its existing owners unchanged.
/// Rejected owned dependencies are dropped; separately held Arc owners remain
/// owned by their callers. Final trust checks and slot installation hold the
/// same ledger lock. Success does not start an actor, invoke the provider, or
/// grant Replay, artifact publication, effect or evaluation authority.
pub fn bootstrap_agentd_intelligence_v1(
    config: &mut AgentdConfig,
    bootstrap: AgentdIntelligenceBootstrapV1,
) -> Result<(), AgentdError> {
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
    let trust_digest = evaluation_trust.verifier().trust_digest();
    let distribution_digest = evaluation_trust.distribution_digest();
    let retained_learning = Arc::clone(&learning);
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
    retained_learning
        .with_writer(|writer| {
            if writer.verifier().trust_digest() != trust_digest {
                return Err(AgentdError::Invalid(
                    "intelligence bootstrap ledger trust snapshot changed".into(),
                ));
            }
            if writer.trust_distribution_digest() != distribution_digest {
                return Err(AgentdError::Invalid(
                    "intelligence bootstrap activated trust distribution mismatch".into(),
                ));
            }
            config.install_intelligence_bootstrap(
                runner,
                invocation_provider,
                host,
                shared_terminal,
            )
        })
        .map_err(|error| AgentdError::Invalid(format!("intelligence bootstrap ledger: {error}")))?
}
