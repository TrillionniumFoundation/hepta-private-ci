/// Preserve the existing entry point. No new task or authority is installed
/// by the ordinary CLI without an explicitly composed host.
pub async fn run(config: AgentdConfig, arg0_paths: Arg0DispatchPaths) -> Result<(), AgentdError> {
    run_configured(config, arg0_paths, None).await
}

type OrdinaryConsumer = Box<dyn FnOnce(CancellationToken) -> std::pin::Pin<
    Box<dyn Future<Output = Result<(), AgentdError>> + Send + 'static>
> + Send + 'static>;

/// Host-only composition. The native receiver was made by this exact provider.
/// Supplying a task grants no evidence, model, policy or activation rights.
pub async fn run_ordinary_agentd_v1<F, T>(
    config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    expected: Arc<crate::AgentdOrdinaryProviderV1>,
    consume: F,
) -> Result<(), AgentdError>
where
    F: FnOnce(CancellationToken) -> T + Send + 'static,
    T: Future<Output = Result<(), AgentdError>> + Send + 'static,
{
    let expected: Arc<dyn crate::AgentdIntelligenceInvocationProviderV1> = expected;
    if config.authbus_trust_file().is_none()
        || config.authbus_checkpoint_file().is_none()
        || config.objective_profile_file().is_none()
        || config.intelligence_product_runner().is_none()
        || config.intuition_policy_host().is_none()
        || !config.intelligence_invocation_provider()
            .is_some_and(|current| Arc::ptr_eq(&expected, &current))
    {
        return Err(AgentdError::Invalid("ordinary host composition incomplete".to_string()));
    }
    drop(expected);
    let task: OrdinaryConsumer = Box::new(move |cancel| Box::pin(consume(cancel)));
    run_configured(config, arg0_paths, Some(task)).await
}

async fn run_configured(
    mut config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    ordinary: Option<OrdinaryConsumer>,
) -> Result<(), AgentdError> {
