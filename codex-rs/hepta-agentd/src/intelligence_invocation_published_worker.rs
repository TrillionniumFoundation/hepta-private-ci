//! Original publication facts inside the existing supervised invocation route.
//! The private adapter supplies data; Current workers retain timing and capacity.

use super::*;
use crate::objective_runtime::RetainedPublishedRunStartV1;

struct PublishedInvocationProviderV1 {
    provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    published: RetainedPublishedRunStartV1,
}

impl AgentdIntelligenceInvocationProviderV1 for PublishedInvocationProviderV1 {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let published = self.published.view();
        if identity != published.identity() || record != published.record() {
            return Err(AgentdError::Invalid(
                "supervised invocation differs from its authenticated publication".to_string(),
            ));
        }
        self.provider.build_published(&published)
    }

    fn cell_stage(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Box<dyn crate::AgentdCellStageV1>, AgentdError> {
        self.provider.cell_stage(identity, record)
    }

    fn canonical_cell_stage(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdCanonicalCellStageV2, AgentdError> {
        self.provider.canonical_cell_stage(identity, record)
    }

    fn canonical_cell_stage_v3(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdCanonicalCellStageV3, AgentdError> {
        self.provider.canonical_cell_stage_v3(identity, record)
    }

    fn selected_evaluation(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Option<Box<dyn crate::AgentdSelectedEvaluationPortV1>>, AgentdError> {
        self.provider.selected_evaluation(identity, record)
    }
}

fn retain_provider(
    provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    published: RetainedPublishedRunStartV1,
) -> (
    Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    AgentdIdentity,
    RunStartRecordV1,
) {
    let view = published.view();
    let identity = view.identity().clone();
    let record = view.record().clone();
    let provider = Arc::new(PublishedInvocationProviderV1 {
        provider,
        published,
    });
    (provider, identity, record)
}

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) async fn build_published_host_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        published: RetainedPublishedRunStartV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let (provider, identity, record) = retain_provider(provider, published);
        self.build_host_invocation(provider, identity, record).await
    }

    pub(crate) async fn build_published_cell_host_invocation(
        &self,
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        published: RetainedPublishedRunStartV1,
    ) -> Result<
        (
            AgentdIntelligenceInvocationV1,
            crate::intelligence_ingress::CellInvocationMaterialV1,
        ),
        AgentdError,
    > {
        let (provider, identity, record) = retain_provider(provider, published);
        self.build_cell_host_invocation(provider, identity, record)
            .await
    }
}
