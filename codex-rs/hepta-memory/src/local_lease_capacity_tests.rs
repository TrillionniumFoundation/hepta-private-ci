use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::MAX_LEASE_ROWS;
use super::append_lease;
use super::load_lease_chain;
use crate::CognitiveStore;
use crate::LocalLease;
use crate::LocalLeaseAcquire;
use crate::LocalLeaseOutboxError;
use crate::LocalLeaseState;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

#[tokio::test]
async fn final_active_generation_keeps_its_terminal_row_and_reopens() {
    for terminal_state in [LocalLeaseState::Released, LocalLeaseState::RolledBack] {
        let temp = TempDir::new().expect("temporary store");
        let owner_number = 202;
        let owner = agent_id(owner_number);
        let store_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&store_layout)
            .await
            .expect("open store");
        let lease_id = "lease:terminal-capacity";
        let mut transaction = store
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("begin seed");
        let mut previous: Option<LocalLease> = None;
        // Construct one bounded, reader-valid history with the real append
        // codec. Exercise the final acquire and terminal operations publicly.
        for sequence in 1..=MAX_LEASE_ROWS - 3 {
            let generation =
                u64::try_from(sequence.div_ceil(/*rhs*/ 2)).expect("bounded generation");
            let token = format!("fence:capacity:{generation}");
            let state = if sequence % 2 == 1 {
                LocalLeaseState::Active
            } else {
                LocalLeaseState::Released
            };
            previous = Some(
                append_lease(
                    &mut transaction,
                    lease_id,
                    &owner,
                    generation,
                    &token,
                    state,
                    previous.as_ref(),
                    /*binding*/ None,
                )
                .await
                .expect("append valid historical lease"),
            );
        }
        let (verified, count) = load_lease_chain(&mut transaction, lease_id, &owner)
            .await
            .expect("verify complete seeded chain");
        assert_eq!(verified, previous);
        assert_eq!(count, MAX_LEASE_ROWS - 3);
        transaction.commit().await.expect("commit seed");
        let seed_head = previous.expect("active seeded head");
        let seed_handle = store
            .reopen_local_lease(lease_id, seed_head.generation, seed_head.fencing_token)
            .await
            .expect("reopen exact active seed");
        let retired_seed = seed_handle
            .release()
            .await
            .expect("retire seeded generation");
        assert_eq!(
            retired_seed.lease_sequence,
            u64::try_from(MAX_LEASE_ROWS - 2).expect("bounded penultimate terminal"),
        );
        let final_generation = retired_seed.generation + 1;
        let final_handle = match store
            .acquire_local_lease_after_head(
                lease_id,
                retired_seed,
                final_generation,
                "fence:capacity:final",
            )
            .await
            .expect("last generation retains one terminal slot")
        {
            LocalLeaseAcquire::Acquired(handle) => handle,
            LocalLeaseAcquire::Replay(_) => panic!("new generation must be acquired"),
        };
        let active = store
            .inspect_local_lease_head(lease_id)
            .await
            .expect("inspect final active head")
            .head
            .expect("final active head");
        assert_eq!(
            (active.lease_sequence, active.generation, active.state),
            (
                u64::try_from(MAX_LEASE_ROWS - 1).expect("bounded active head"),
                final_generation,
                LocalLeaseState::Active,
            ),
        );
        let terminal = match terminal_state {
            LocalLeaseState::Released => final_handle.release().await.expect("final release"),
            LocalLeaseState::RolledBack => {
                final_handle.rollback_lease().await.expect("final rollback")
            }
            LocalLeaseState::Active => unreachable!("terminal scenarios only"),
        };
        assert_eq!(
            (terminal.lease_sequence, terminal.generation, terminal.state),
            (
                u64::try_from(MAX_LEASE_ROWS).expect("bounded terminal head"),
                final_generation,
                terminal_state,
            ),
        );
        let result = store
            .acquire_local_lease_after_head(
                lease_id,
                terminal.clone(),
                final_generation + 1,
                "fence:capacity:beyond",
            )
            .await;
        assert!(matches!(
            result,
            Err(LocalLeaseOutboxError::CapacityExceeded {
                resource: "local lease journal",
                maximum: MAX_LEASE_ROWS,
            })
        ));
        assert_eq!(
            store
                .inspect_local_lease_head(lease_id)
                .await
                .expect("unchanged full chain")
                .head,
            Some(terminal.clone()),
        );
        drop(seed_handle);
        drop(final_handle);
        store.close().await;
        let reopened = CognitiveStore::open(&store_layout)
            .await
            .expect("reopen readable store");
        assert_eq!(
            reopened
                .inspect_local_lease_head(lease_id)
                .await
                .expect("read exact terminal")
                .head,
            Some(terminal),
        );
        reopened.close().await;
    }
}
