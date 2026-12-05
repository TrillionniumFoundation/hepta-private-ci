use super::*;
use codex_hepta_memory_federation::FederationAuthorityFuture;
use codex_hepta_memory_federation::FederationAuthorityObservationV2;
use codex_hepta_memory_federation::FederationAuthorityStateV2;
use codex_hepta_memory_federation::FederationAuthorityV2;
use codex_hepta_memory_federation::FederationTransportFuture;
use codex_hepta_memory_federation::FederationTransportV2;
use codex_hepta_memory_federation::FederationV2Error;
use codex_hepta_memory_federation::execute_once;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Poll;

fn query_and_lease() -> (FederatedQueryV2, FederatedLeaseV2) {
    let id = |value: &str| StableId::new(value.to_string()).expect("id");
    let digest = Digest32::of_bytes(b"query fixture");
    let query = FederatedQueryV2 {
        query_id: id("query:control"),
        peer_id: id("peer:control"),
        principal_id: id("principal:control"),
        scope_digest: digest,
        purpose_digest: digest,
        generation_vector_digest: digest,
        query_digest: digest,
        maximum_results: 1,
        deadline_unix_ms: 61_000,
        lease_epoch: 1,
        nonce_digest: Digest32::of_bytes(b"fixture nonce"),
    };
    let lease = FederatedLeaseV2 {
        lease_id: id("lease:control"),
        query_id: query.query_id.clone(),
        peer_id: query.peer_id.clone(),
        principal_id: query.principal_id.clone(),
        scope_digest: digest,
        purpose_digest: digest,
        generation_vector_digest: digest,
        query_binding_digest: query.binding_digest(),
        lease_epoch: 1,
        expires_unix_ms: 61_000,
        revoked: false,
    };
    (query, lease)
}

struct CurrentAuthority;
impl FederationAuthorityV2 for CurrentAuthority {
    fn revalidate<'a>(
        &'a self,
        query: &'a FederatedQueryV2,
        lease: &'a FederatedLeaseV2,
    ) -> FederationAuthorityFuture<'a> {
        Box::pin(async move {
            Ok(FederationAuthorityObservationV2 {
                query_binding_digest: query.binding_digest(),
                lease_epoch: query.lease_epoch,
                observed_unix_ms: 1_000,
                authority_expires_unix_ms: lease.expires_unix_ms,
                state: FederationAuthorityStateV2::Current,
            })
        })
    }
}

#[derive(Default)]
struct PendingTransport {
    starts: AtomicUsize,
    drops: AtomicUsize,
}
struct TransportDrop<'a>(&'a AtomicUsize);
impl Drop for TransportDrop<'_> {
    fn drop(&mut self) {
        self.0.fetch_add(/*val*/ 1, Ordering::SeqCst);
    }
}
impl FederationTransportV2 for PendingTransport {
    fn send_once<'a>(&'a self, _query: &'a FederatedQueryV2) -> FederationTransportFuture<'a> {
        Box::pin(async move {
            self.starts.fetch_add(/*val*/ 1, Ordering::SeqCst);
            let _drop = TransportDrop(&self.drops);
            std::future::pending().await
        })
    }
}

#[tokio::test]
async fn product_control_interrupts_pending_transport_and_retains_one_receipt() {
    let (query, lease) = query_and_lease();
    let product = FederationProductControl::new();
    let transport = PendingTransport::default();
    let attempt = ProductAttemptControl {
        logical_start_ms: 1_000,
        started_at: Instant::now(),
        product: &product,
    };
    let mut read = Box::pin(async {
        let registration = product.register_query(&query).expect("register");
        let result = execute_once(
            &transport,
            &CurrentAuthority,
            &attempt,
            /*now_unix_ms*/ 1_000,
            query.clone(),
            &lease,
        )
        .await;
        drop(registration);
        result
    });
    assert!(matches!(futures::poll!(read.as_mut()), Poll::Pending));
    assert_eq!(transport.starts.load(Ordering::SeqCst), 1);
    product.cancel();
    let result = tokio::time::timeout(Duration::from_millis(100), read)
        .await
        .expect("explicit cancellation must not wait for deadline");
    assert_eq!(result, Err(FederationV2Error::AttemptCancelled));
    assert_eq!(transport.drops.load(Ordering::SeqCst), 1);
    let evidence = product.cancellation_evidence().expect("evidence");
    assert_eq!(evidence.receipts.len(), 1);
    assert_eq!(evidence.omitted_receipts, 0);
    assert_eq!(evidence.receipts[0].query_id, query.query_id);
    assert!(!evidence.receipts[0].terminal_observed);
    assert_eq!(
        evidence.receipts[0].authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    product.cancel();
    assert_eq!(
        product
            .cancellation_evidence()
            .expect("idempotent evidence"),
        evidence
    );
}

#[tokio::test]
async fn dropped_product_read_retains_interruption_without_remote_terminal_claim() {
    let (query, lease) = query_and_lease();
    let product = FederationProductControl::new();
    let transport = PendingTransport::default();
    let attempt = ProductAttemptControl {
        logical_start_ms: 1_000,
        started_at: Instant::now(),
        product: &product,
    };
    let mut read = Box::pin(async {
        let _registration = product.register_query(&query).expect("register");
        execute_once(
            &transport,
            &CurrentAuthority,
            &attempt,
            /*now_unix_ms*/ 1_000,
            query.clone(),
            &lease,
        )
        .await
    });
    assert!(matches!(futures::poll!(read.as_mut()), Poll::Pending));
    drop(read);
    assert_eq!(transport.starts.load(Ordering::SeqCst), 1);
    assert_eq!(transport.drops.load(Ordering::SeqCst), 1);
    let evidence = product.cancellation_evidence().expect("drop evidence");
    assert_eq!(evidence.receipts.len(), 1);
    assert!(!evidence.receipts[0].terminal_observed);
    assert!(!product.is_cancelled());
    assert!(
        product
            .inner
            .registry
            .lock()
            .expect("registry")
            .active
            .is_empty()
    );
}

#[tokio::test]
async fn explicit_cancellation_interrupts_pending_discovery_without_waiting_for_budget() {
    let product = FederationProductControl::new();
    let mut discovery = Box::pin(super::super::collect_discovery_outcomes(
        futures::stream::pending::<u8>(),
        /*expected_outcomes*/ 1,
        tokio::time::Instant::now() + Duration::from_secs(60),
        &product,
    ));
    assert!(matches!(futures::poll!(discovery.as_mut()), Poll::Pending));
    product.cancel();
    let observed = tokio::time::timeout(Duration::from_millis(100), discovery)
        .await
        .expect("cancelled discovery");
    assert_eq!(observed, (Vec::<u8>::new(), 1));
}

#[test]
fn completed_queries_do_not_emit_cancellation_and_registry_capacity_fails_closed() {
    let product = FederationProductControl::new();
    let (mut query, _) = query_and_lease();
    product
        .register_query(&query)
        .expect("complete registration")
        .complete()
        .expect("complete");
    assert_eq!(
        product.cancellation_evidence().expect("no cancellation"),
        FederationCancellationEvidenceV2::default()
    );
    let mut active = Vec::new();
    for index in 0..MAX_FEDERATION_CANCELLATION_RECEIPTS_V2 {
        query.query_id = StableId::new(format!("query:{index}")).expect("query id");
        active.push(
            product
                .register_query(&query)
                .expect("bounded registration"),
        );
    }
    assert!(product.register_query(&query).is_err());
    query.query_id = StableId::new("query:over-capacity".to_string()).expect("query id");
    assert!(product.register_query(&query).is_err());
    drop(active);
    drop(
        product
            .register_query(&query)
            .expect("capacity released by interruption"),
    );
    let evidence = product.cancellation_evidence().expect("bounded evidence");
    assert_eq!(
        evidence.receipts.len(),
        MAX_FEDERATION_CANCELLATION_RECEIPTS_V2
    );
    assert_eq!(evidence.omitted_receipts, 1);
    assert!(
        evidence
            .receipts
            .iter()
            .all(|receipt| !receipt.terminal_observed)
    );
}

#[tokio::test]
async fn cancellation_stops_pending_batch_before_queued_owner_starts() {
    use futures::StreamExt;
    let control = FederationProductControl::new();
    let starts = [AtomicUsize::new(0), AtomicUsize::new(0)];
    let (release, wait) = tokio::sync::oneshot::channel::<()>();
    let mut first_wait = Some(wait);
    let groups = futures::stream::iter(0..2)
        .map(|index| {
            let wait = if index == 0 { first_wait.take() } else { None };
            let starts = &starts;
            async move {
                starts[index].fetch_add(/*val*/ 1, Ordering::SeqCst);
                if let Some(wait) = wait {
                    let _ = wait.await;
                }
                index
            }
        })
        .buffer_unordered(/*n*/ 1);
    let mut batch =
        Box::pin(control.until_cancelled(async { Ok(groups.collect::<Vec<_>>().await) }));
    assert!(matches!(futures::poll!(batch.as_mut()), Poll::Pending));
    assert_eq!(
        starts.each_ref().map(|count| count.load(Ordering::SeqCst)),
        [1, 0]
    );
    control.cancel();
    let _ = release.send(());
    let result = tokio::time::timeout(Duration::from_millis(100), batch)
        .await
        .expect("cancelled owner batch");
    assert!(matches!(result, Err(CognitiveStoreError::Unavailable(_))));
    assert_eq!(
        starts.each_ref().map(|count| count.load(Ordering::SeqCst)),
        [1, 0]
    );
    assert_eq!(
        control.cancellation_evidence().unwrap(),
        FederationCancellationEvidenceV2::default()
    );
}

#[tokio::test]
async fn controlled_final_batch_rejects_cancellation_even_for_an_empty_attachment() {
    let temp = tempfile::TempDir::new().expect("temp dir");
    let consumer_id = crate::cognitive_test_support::agent_id(183);
    let consumer =
        crate::CognitiveStore::open(&crate::cognitive_test_support::layout(&temp, &consumer_id))
            .await
            .expect("consumer store");
    let owner_id = crate::cognitive_test_support::agent_id(/*suffix*/ 184);
    let owner_layout = crate::cognitive_test_support::layout(&temp, &owner_id);
    let _owner = crate::CognitiveStore::open(&owner_layout)
        .await
        .expect("owner store");
    let runtime = CognitiveRuntime::from_open_result(Ok(consumer))
        .with_federation_sources(consumer_id.clone(), vec![owner_layout]);
    assert!(runtime.has_product_federation());
    let access = FederationConsumerAccess::new(
        consumer_id,
        crate::cognitive_test_support::workspace("cancelled batch"),
    );
    let control = FederationProductControl::new();
    assert_eq!(
        runtime
            .revalidate_product_federated_batch_with_control(
                &access,
                &[],
                /*now_unix_seconds*/ 150,
                &control
            )
            .await
            .unwrap(),
        Vec::new()
    );
    control.cancel();
    assert!(matches!(
        runtime
            .revalidate_product_federated_batch_with_control(
                &access,
                &[],
                /*now_unix_seconds*/ 150,
                &control
            )
            .await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
}
