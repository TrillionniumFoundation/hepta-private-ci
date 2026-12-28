use super::final_use_dispatch_tests::FinalUseVerifier;
use super::final_use_dispatch_tests::production_authority;
use super::final_use_dispatch_tests::signed_final_use;
use super::final_use_dispatch_tests::store;
use super::final_use_dispatch_tests::test_nonce;
use super::*;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_operations::OperationIntentV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tempfile::TempDir;
use tokio::sync::Notify;

struct SuspendedTarget {
    entered: Notify,
    resume: Notify,
    entries: AtomicUsize,
}

impl ProductionOutboxTarget for SuspendedTarget {
    fn dispatch<'a>(&'a self, _request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        Box::pin(async move {
            self.entries.fetch_add(/*val*/ 1, Ordering::SeqCst);
            self.entered.notify_one();
            self.resume.notified().await;
            ProductionTargetOutcome::Committed {
                receipt: "completed-original-async-effect".to_owned(),
            }
        })
    }
}

impl FinalUseProductionOutboxTarget for SuspendedTarget {
    fn destination_id(&self) -> &str {
        "memory:unmanaged-effect-guard"
    }
}

enum Finish {
    Complete,
    Cancel,
}

#[tokio::test]
async fn unmanaged_default_retains_effect_fence_until_completion_or_cancellation()
-> Result<(), Box<dyn std::error::Error>> {
    for finish in [Finish::Complete, Finish::Cancel] {
        let temp = TempDir::new()?;
        let store = store(&temp).await?;
        assert!(!store.commit_gate.is_managed());
        let owner = store.owner_agent_id().clone();
        let writer = ProductionDurableWriter::open(
            store,
            production_authority(owner.clone())?,
            &FinalUseVerifier,
            "production:h4:unmanaged-effect-guard",
            /*generation*/ 1,
        )
        .await?;
        let directory = temp.path().join("final-use-authority");
        std::fs::create_dir(&directory)?;
        std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let issuer = SigningKey::from_bytes(&[84; 32]);
        let authority = FinalUseAuthority::open_state_dir(
            &directory,
            "final-use-owner".to_owned(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 71,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )?;
        let target = Arc::new(SuspendedTarget {
            entered: Notify::new(),
            resume: Notify::new(),
            entries: AtomicUsize::new(/*v*/ 0),
        });
        let dispatcher =
            ProductionFinalUseOutboxDispatcher::attach(authority.clone(), target.clone());
        let operation_id = "unmanaged-effect-guard";
        let payload = r#"{"fact":"pending-original-async-effect"}"#;
        let operation = OperationIntentV1::new(
            StableId::new(operation_id)?,
            StableId::new(owner.as_str())?,
            StableId::new(target.destination_id())?,
            Digest32::of_bytes(payload.as_bytes()),
            Digest32::of_bytes(b"scope:production-test"),
            codex_hepta_types::Generation::new(/*value*/ 1)?,
            /*expected_predecessor*/ None,
        )?;
        let queued = writer
            .prepare_operation(operation, "memory.write", payload)
            .await?;
        let binding = writer
            .final_use_binding(&queued, target.destination_id())
            .await?;
        let signed = signed_final_use(
            &issuer,
            binding.clone(),
            operation_id,
            test_nonce(operation_id)?,
        )?;
        let mut delivery = Box::pin(dispatcher.dispatch(&writer, &signed, &binding, queued));
        tokio::select! {
            result = &mut delivery => panic!("target completed before its release: {result:?}"),
            () = target.entered.notified() => {}
        }
        assert_eq!(target.entries.load(Ordering::SeqCst), 1);
        let next_head = FinalUseRevocations {
            authority_epoch: 71,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([operation_id.to_owned()]),
        };
        assert_eq!(
            authority.update_revocations(next_head.clone()),
            Err(FinalUseError::DispatchInProgress)
        );

        match finish {
            Finish::Complete => {
                target.resume.notify_one();
                let delivered = delivery.await?;
                assert_eq!(delivered.state, LocalOutcomeState::Committed);
                assert_eq!(
                    writer.status(operation_id).await?,
                    LocalOutcomeState::Committed
                );
            }
            Finish::Cancel => {
                drop(delivery);
                assert_eq!(
                    writer.status(operation_id).await?,
                    LocalOutcomeState::Indeterminate
                );
            }
        }
        assert_eq!(authority.update_revocations(next_head), Ok(()));
        assert_eq!(target.entries.load(Ordering::SeqCst), 1);
    }
    Ok(())
}
