use pretty_assertions::assert_eq;

use super::checkpoint_fault::CheckpointStage;
use crate::AuthBusAuthorityError;
use crate::AuthBusMutationDisposition;
use crate::AuthorityCheckpoint;
use crate::IssuerPurpose;
use crate::ownership_test_support::Fixture;
use crate::ownership_test_support::epoch;
use crate::ownership_test_support::id;
use crate::ownership_test_support::issuer;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[derive(Clone, Copy)]
enum PublicationBoundary {
    BeforeExternalPublication,
    AfterExternalPublication,
}

async fn reopen_without_explicit_checkpoint_sync(boundary: PublicationBoundary) -> TestResult {
    let fixture = Fixture::new();
    let owner = fixture.bootstrap().await;
    let before = owner.host.checkpoint.read()?;
    match boundary {
        PublicationBoundary::BeforeExternalPublication => owner
            .host
            .set_checkpoint_failpoint(CheckpointStage::FileSynced),
        PublicationBoundary::AfterExternalPublication => {
            owner.host.fail_after_external_replace_once();
        }
    }

    let observation = owner.mutation_observation();
    let result = observation
        .scope(owner.admin().enroll_issuer(
            IssuerPurpose::Message,
            issuer("issuer:cold-reopen", /*generation*/ 1),
        ))
        .await;
    assert!(matches!(result, Err(AuthBusAuthorityError::Storage(_))));
    assert_eq!(
        observation.snapshot().disposition,
        Some(AuthBusMutationDisposition::Committed)
    );
    let record = owner
        .read()
        .issuer_record(
            IssuerPurpose::Message,
            &id("issuer:cold-reopen"),
            epoch(/*value*/ 1),
        )
        .await?;
    let next = AuthorityCheckpoint {
        generation: before
            .generation
            .checked_add(/*rhs*/ 1)
            .ok_or("checkpoint generation overflow")?,
        digest: owner.host.store.authority_frontier_digest().await?,
    };
    assert_eq!(owner.host.store.authority_checkpoint().await?, Some(before));
    assert_eq!(
        owner.host.checkpoint.read()?,
        match boundary {
            PublicationBoundary::BeforeExternalPublication => before,
            PublicationBoundary::AfterExternalPublication => next,
        }
    );

    // Closing the private pool performs no checkpoint synchronization. Keep
    // the original pending state for the new owner to reconcile; orderly
    // owner.close() would repair it before reopen and miss this crash window.
    owner.host.close().await;
    drop(owner);
    let reopened = fixture.reopen().await;
    assert_eq!(reopened.host.checkpoint.read()?, next);
    assert_eq!(
        reopened.host.store.authority_checkpoint().await?,
        Some(next)
    );
    assert_eq!(
        reopened.host.store.authority_frontier_digest().await?,
        next.digest
    );
    assert_eq!(
        reopened
            .read()
            .issuer_record(
                IssuerPurpose::Message,
                &id("issuer:cold-reopen"),
                epoch(/*value*/ 1),
            )
            .await?,
        record
    );
    assert!(
        !reopened
            .read()
            .message_issuer(&id("issuer:cold-reopen"), epoch(/*value*/ 1))
            .await?
            .revoked
    );
    assert_eq!(reopened.host.checkpoint.read()?, next);
    reopened.close().await?;
    Ok(())
}

#[tokio::test]
async fn reopen_finishes_a_crash_before_external_publication() -> TestResult {
    reopen_without_explicit_checkpoint_sync(PublicationBoundary::BeforeExternalPublication).await
}

#[tokio::test]
async fn reopen_finishes_a_crash_after_external_publication() -> TestResult {
    reopen_without_explicit_checkpoint_sync(PublicationBoundary::AfterExternalPublication).await
}
