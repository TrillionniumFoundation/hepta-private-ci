//! Explicit in-process adoption plus a second source-built original request.
//! Three top-level nextest cases use independent paired-turn fixtures. Each
//! process owns one immutable Codex home override. These are owner-transition
//! regressions, not held-out quality evaluations or a default CLI deployment.
use codex_hepta_agentd::CellHeadAdoptionErrorV1;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_neuron::CellStateOwnerV1;
use crate::{TestResult, adoption_controls, adoption_next_request, final_use, live};
use crate::adoption_fixture::AdoptionFixture;
use crate::cell_support::{digest, id};
use crate::q24_publication::milliseconds;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_head_adopts_same_owners_and_next_original_request_consumes_new_generation() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let mut live = live::Live::start_pair().await?;
        let result: TestResult<()> = async {
            let runtime = final_use::runtime()?;
            let mut case = AdoptionFixture::prepare(&live, &runtime).await?;
            adoption_controls::rejects_stale_preparation(&mut case, &live).await?;
            let adopted = adoption_controls::adopt(&mut case, &live).await?;
            let next = adoption_next_request::consume(&mut live, &mut case, &adopted, &runtime).await?;
            let mut current = adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection),
            );
            let mut wrong = next.request.clone();
            wrong.request_id = id("fixture:retagged-independent-request");
            assert!(matches!(current.predict(&wrong, next.observed.features()),
                Err(CellHeadAdoptionErrorV1::Binding(_))));
            wrong = next.request.clone();
            wrong.input_features_q24.push(/*value*/ 0);
            wrong.input_digest = codex_hepta_neuron::canonical_shared_encoder_input_digest_v1(
                &wrong.input_features_q24);
            assert!(matches!(current.predict(&wrong, next.observed.features()),
                Err(CellHeadAdoptionErrorV1::Binding(_))));
            // A failed request join does not invent a new feature generation or
            // destroy the valid actual-owner relation.
            next.observed.predict_adopted(&live.store, &live.control, &next.profile,
                &adopted, &mut current).await?;
            drop(current);

            let now = milliseconds()?;
            let expired = case.fixture.selector.sign(&case.fixture.artifacts,
                &case.published.manifest.manifest.artifact_id, now - 2, now - 1);
            assert!(adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &expired),
            ).revalidate().is_err());
            adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection),
            ).revalidate()?;

            let previous = case.state.owner.snapshot(&case.state.scope)?;
            case.state.owner.reset_at_frontier(&case.state.scope,
                digest("fixture:later-source-frontier"), previous.writer_epoch + 1)?;
            let later = case.state.owner.snapshot(&case.state.scope)?;
            let bundle = case.fixture.bundles.current().cloned();
            let bundle_head = case.fixture.bundles.head_digest();
            // The original state owner legitimately returns historical history;
            // the host must not turn that replay into reinstalling the old bundle.
            std::assert_eq!(case.state.owner.admit_successor_and_reset(&case.transition)?,
                *adopted.receipt().state_receipt());
            let mut owners = case.plan.bind_owners(&case.fixture.artifacts,
                (&mut case.fixture.bundles, &mut case.state.owner),
                (&mut case.predecessor, &mut case.published.head),
                (&case.fixture.selector.verifier, &case.selection), &case.transition);
            let rejected = case.proposal.adopt_published(&live.store, &mut owners).await;
            assert!(matches!(rejected, Err(NativeCellHeadAdoptionErrorV1::Adoption(_))));
            drop(owners);
            std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, later);
            std::assert_eq!(case.fixture.bundles.current(), bundle.as_ref());
            std::assert_eq!(case.fixture.bundles.head_digest(), bundle_head);
            std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
                &case.state.owner, &case.transition)?.as_ref(), Some(adopted.receipt()));
            assert!(adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection),
            ).revalidate().is_err());
            std::assert_eq!(live.server.received_requests().await.unwrap_or_default().iter()
                .filter(|request| request.url.path().ends_with("/responses")).count(), 2);
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}

#[derive(Clone, Copy)]
enum RevokedSource {
    Training,
    NextInput,
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn adopted_native_use_rechecks_training_source_and_actual_withdrawal_owner() -> TestResult<()> {
    revoked_source_case(RevokedSource::Training).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn adopted_native_use_rechecks_next_source_and_actual_withdrawal_owner() -> TestResult<()> {
    revoked_source_case(RevokedSource::NextInput).await
}

async fn revoked_source_case(revoked: RevokedSource) -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let runtime = final_use::runtime()?;
        // A fresh top-level nextest process owns the actual Native capture,
        // Memory grants, artifact publication and both original requests.
        let mut live = live::Live::start_pair().await?;
        let result: TestResult<()> = async {
            let mut case = AdoptionFixture::prepare(&live, &runtime).await?;
            let adopted = adoption_controls::adopt(&mut case, &live).await?;
            let next = adoption_next_request::consume(&mut live, &mut case, &adopted, &runtime).await?;
            let state = case.state.owner.snapshot(&case.state.scope)?;
            let bundle = case.fixture.bundles.current().cloned();
            match revoked {
                RevokedSource::Training => {
                    live.store.revoke_shared_experience(&live.owner, &case.original_grant).await?;
                    assert!(adopted.revalidate_source(&live.store).await.is_err());
                    next.observed.revalidate_source(&live.store).await?;
                }
                RevokedSource::NextInput => {
                    live.store.revoke_shared_experience(&live.owner, &next.grant).await?;
                    assert!(next.observed.revalidate_source(&live.store).await.is_err());
                    adopted.revalidate_source(&live.store).await?;
                }
            }
            let mut current = adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection),
            );
            let rejected = next.observed.predict_adopted(
                &live.store, &live.control, &next.profile, &adopted, &mut current,
            ).await.err().ok_or("the independently revoked source allowed use")?;
            assert!(matches!(&rejected, NativeCellHeadPredictionErrorV1::Source(_)));
            assert!(rejected.attempt().is_none());
            drop(current);
            // The other source remains authorized after the failed call;
            // this is not a double-revocation rejection.
            match revoked {
                RevokedSource::Training => next.observed.revalidate_source(&live.store).await?,
                RevokedSource::NextInput => adopted.revalidate_source(&live.store).await?,
            }
            std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, state);
            std::assert_eq!(case.fixture.bundles.current(), bundle.as_ref());

            // Memory revocation and Artifact withdrawal are distinct real
            // owner operations; neither simulates a cross-store rollback.
            case.fixture.withdraw(case.proposal.publication_source().dataset_digest)?;
            assert!(adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection),
            ).revalidate().is_err());
            std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
                &case.state.owner, &case.transition)?.as_ref(), Some(adopted.receipt()));
            std::assert_eq!(live.server.received_requests().await.unwrap_or_default().iter()
                .filter(|request| request.url.path().ends_with("/responses")).count(), 2);
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}
