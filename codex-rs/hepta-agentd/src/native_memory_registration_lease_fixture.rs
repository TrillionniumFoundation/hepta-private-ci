#![cfg(test)]

//! Real lease history for the independently registered source fixture.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionDurableWriter;
use std::sync::Arc;

use crate::native_memory_test_support::Verifier;

pub(super) async fn authority_with_released_predecessors(
    store: &CognitiveStore,
    owner: AgentId,
    lease_generation: u64,
    verifier: Arc<Verifier>,
) -> Result<ProductionAuthorityLease, String> {
    let expires_at =
        crate::authbus_ingress::now_ms().map_err(|error| error.to_string())? / 1000 + 3600;
    let authority = |owner_epoch, token: Vec<u8>| {
        ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"registered-source-test"),
            /*authority_epoch*/ 1,
            owner_epoch,
            expires_at,
            ProductionAuthorityToken::from_verified_bytes(token)
                .map_err(|error| error.to_string())?,
        )
        .map_err(|error| error.to_string())
    };
    // The production CAS requires genesis 1, exact released predecessors,
    // strictly newer owner epochs and a token never used by an earlier lease.
    for generation in 1..lease_generation {
        let predecessor = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority(
                generation,
                format!("registered-source-test-predecessor-{generation}").into_bytes(),
            )?,
            verifier.clone(),
            "registered-source-test",
            generation,
        )
        .await
        .map_err(|error| error.to_string())?;
        predecessor
            .release()
            .await
            .map_err(|error| error.to_string())?;
        drop(predecessor);
    }
    authority(lease_generation, b"registered-source-test".to_vec())
}
