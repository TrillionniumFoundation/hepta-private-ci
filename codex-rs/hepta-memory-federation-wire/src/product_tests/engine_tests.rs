//! The selected wire adapter is consumed by the existing V2 execution engine.
//! Channel keys, authority observations and the stop source are explicit test
//! fixtures; this does not qualify an installed network or authority service.

use std::sync::atomic::AtomicUsize;

use codex_hepta_memory_federation::FederatedLeaseV2;
use codex_hepta_memory_federation::FederatedValidityV2;
use codex_hepta_memory_federation::FederationAttemptControlV2;
use codex_hepta_memory_federation::FederationAuthorityFuture;
use codex_hepta_memory_federation::FederationAuthorityObservationV2;
use codex_hepta_memory_federation::FederationAuthorityStateV2;
use codex_hepta_memory_federation::FederationAuthorityV2;
use codex_hepta_memory_federation::FederationStopFuture;
use codex_hepta_memory_federation::FederationV2Error;
use codex_hepta_memory_federation::execute_once;

use super::*;

#[derive(Clone, Copy)]
enum PostIoAuthority {
    Current,
    Revoked,
    ChangedEpoch,
}

struct AuthorityFixture {
    calls: AtomicUsize,
    after_io: PostIoAuthority,
}

impl FederationAuthorityV2 for AuthorityFixture {
    fn revalidate<'a>(
        &'a self,
        query: &'a FederatedQueryV2,
        lease: &'a FederatedLeaseV2,
    ) -> FederationAuthorityFuture<'a> {
        let call = self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        let (state, lease_epoch) = if call == 0 {
            (FederationAuthorityStateV2::Current, lease.lease_epoch)
        } else {
            match self.after_io {
                PostIoAuthority::Current => {
                    (FederationAuthorityStateV2::Current, lease.lease_epoch)
                }
                PostIoAuthority::Revoked => {
                    (FederationAuthorityStateV2::Revoked, lease.lease_epoch)
                }
                PostIoAuthority::ChangedEpoch => {
                    (FederationAuthorityStateV2::Current, lease.lease_epoch + 1)
                }
            }
        };
        Box::pin(std::future::ready(Ok(FederationAuthorityObservationV2 {
            query_binding_digest: query.binding_digest(),
            lease_epoch,
            observed_unix_ms: if call == 0 { NOW } else { NOW + 20 },
            authority_expires_unix_ms: lease.expires_unix_ms + 100,
            state,
        })))
    }
}

struct ActiveControlFixture;

impl FederationAttemptControlV2 for ActiveControlFixture {
    fn wait_for_stop<'a>(
        &'a self,
        _query: &'a FederatedQueryV2,
        _lease: &'a FederatedLeaseV2,
    ) -> FederationStopFuture<'a> {
        Box::pin(std::future::pending())
    }
}

fn lease(query: &FederatedQueryV2) -> FederatedLeaseV2 {
    FederatedLeaseV2 {
        lease_id: id("engine-fixture-lease"),
        query_id: query.query_id.clone(),
        peer_id: query.peer_id.clone(),
        principal_id: query.principal_id.clone(),
        scope_digest: query.scope_digest,
        purpose_digest: query.purpose_digest,
        generation_vector_digest: query.generation_vector_digest,
        query_binding_digest: query.binding_digest(),
        lease_epoch: query.lease_epoch,
        expires_unix_ms: query.deadline_unix_ms,
        revoked: false,
    }
}

fn adapter()
-> FederationWireTransportV2<InMemoryFederationRecoveryStoreV1, LoopbackExchange, SequenceClock> {
    FederationWireTransportV2::with_clock(
        client(),
        LoopbackExchange {
            profile_id: id("authenticated-channel-v1"),
            server: Mutex::new(server()),
        },
        SequenceClock::new(NOW + 1),
    )
}

#[test]
fn existing_engine_consumes_wire_evidence_only_after_current_post_io_authority() {
    for after_io in [PostIoAuthority::Current, PostIoAuthority::Revoked] {
        let authority = AuthorityFixture {
            calls: AtomicUsize::new(/*v*/ 0),
            after_io,
        };
        let query = query();
        let remote = response(&query);
        let result = block_on(execute_once(
            &adapter(),
            &authority,
            &ActiveControlFixture,
            NOW,
            query.clone(),
            &lease(&query),
        ))
        .expect("actual packet bridge and V2 owner observations");
        result.validate().expect("complete V2 result contract");
        assert_eq!(authority.calls.load(Ordering::SeqCst), 2);
        assert_eq!(result.query_binding_digest, query.binding_digest());
        assert_eq!(result.remote_response_digest, Some(remote.response_digest));
        assert_eq!(result.expires_unix_ms, remote.expires_unix_ms);
        assert!(!result.authority.grants_any());
        match after_io {
            PostIoAuthority::Current => {
                assert_eq!(result.validity, FederatedValidityV2::Valid);
                assert_eq!(result.items, remote.items);
            }
            PostIoAuthority::Revoked => {
                assert_eq!(result.validity, FederatedValidityV2::Revoked);
                assert!(result.items.is_empty());
            }
            PostIoAuthority::ChangedEpoch => unreachable!("separate refusal regression"),
        }
    }
}

#[test]
fn completed_wire_exchange_cannot_override_changed_lease_epoch() {
    let authority = AuthorityFixture {
        calls: AtomicUsize::new(/*v*/ 0),
        after_io: PostIoAuthority::ChangedEpoch,
    };
    let query = query();
    assert_eq!(
        block_on(execute_once(
            &adapter(),
            &authority,
            &ActiveControlFixture,
            NOW,
            query.clone(),
            &lease(&query),
        )),
        Err(FederationV2Error::LeaseEpochMismatch),
    );
    assert_eq!(authority.calls.load(Ordering::SeqCst), 2);
}
