//! Exercise the real signed authority across the added request-owner await.

use pretty_assertions::assert_eq;

use super::*;

struct BoundaryProvider {
    host: Arc<crate::AgentdProductionWriterHost>,
    request: Arc<crate::CurrentMemoryRequestSourceV1>,
}

impl crate::CurrentMemoryRetrievalContext for BoundaryProvider {
    fn current(
        &self,
        _owner: &AgentId,
        _body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        panic!("the post-preparation guard must not replace the original provider result")
    }

    fn request_source(&self) -> Option<Arc<crate::CurrentMemoryRequestSourceV1>> {
        Some(Arc::clone(&self.request))
    }

    fn production_authority(&self) -> Option<Arc<crate::AgentdProductionWriterHost>> {
        Some(Arc::clone(&self.host))
    }
}

#[tokio::test]
async fn approved_memory_request_await_rechecks_signed_authority_and_keeps_error_priority() {
    let fixture = SnapshotFixture::new().await;
    let (store, _) = context(&fixture).await;
    let before = fixture
        .host
        .writer()
        .recovery_anchor()
        .await
        .expect("owner before");
    let path = fixture.verifier.source.path.clone();
    let mut request = crate::CurrentMemoryRequestSourceV1::new(
        &fixture.state,
        "no-approved-run".to_string(),
        /*expected_revision*/ 1,
    );
    // This test-only scheduling point is inside the real blocking owner read,
    // after authority acquisition. Revoke by the original signed publication.
    request.before_read = Some(Box::new(move || {
        replace_signed(&path, /*revoked*/ true)
    }));
    let current: Arc<dyn crate::CurrentMemoryRetrievalContext> = Arc::new(BoundaryProvider {
        host: Arc::clone(&fixture.host),
        request: Arc::new(request),
    });
    let result = crate::cognitive_request_context::revalidate_after(
        Ok(()),
        Some(&current),
        &store,
        &fixture.config.identity().agent_id,
        fixture.config.identity().spawn_generation,
    )
    .await;
    // The missing request also fails, but the original typed authority error
    // must win after a revocation during this newly introduced await.
    assert!(matches!(
        result,
        Err(
            cognitive_context::CognitiveContextError::ProductionAuthority(
                ProductionWriterError::AuthorityRejected(_)
            )
        )
    ));
    let original = crate::cognitive_request_context::revalidate_after::<()>(
        Err(CognitiveStoreError::Unavailable("original preparation failure".to_string()).into()),
        Some(&current),
        &store,
        &fixture.config.identity().agent_id,
        fixture.config.identity().spawn_generation,
    )
    .await;
    assert!(
        matches!(original, Err(cognitive_context::CognitiveContextError::Store(
        CognitiveStoreError::Unavailable(message)
    )) if message == "original preparation failure")
    );
    assert_eq!(
        fixture
            .host
            .writer()
            .recovery_anchor()
            .await
            .expect("owner after"),
        before
    );
}
