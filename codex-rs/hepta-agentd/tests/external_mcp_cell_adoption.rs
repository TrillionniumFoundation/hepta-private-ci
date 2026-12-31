#![cfg(target_os = "linux")]
//! Actual external source -> candidate publication/adoption -> a second original
//! request. Numeric tensors, teacher SSE and calibration remain explicit fixtures.
type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[allow(dead_code)]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(dead_code)]
#[path = "support/terminal_publication_owner.rs"]
mod support;
#[allow(dead_code)]
#[path = "support/cell_head_semantic_selection.rs"]
mod selection_support;
#[allow(dead_code)]
#[path = "support/native_q24_publication_fixture.rs"]
mod q24_publication;
#[allow(dead_code)]
#[path = "support/native_q24_artifact_fixture.rs"]
mod q24_artifacts;
#[allow(dead_code)]
#[path = "support/native_cell_artifact_fixture.rs"]
mod artifact_support;
#[allow(dead_code)]
#[path = "support/native_cell_owner_fixture.rs"]
mod state_support;
#[path = "support/native_q24_learning_fixture.rs"]
mod q24_learning;
#[allow(dead_code)]
#[path = "support/native_q24_final_use_fixture.rs"]
mod final_use;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[allow(dead_code)]
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[allow(dead_code)]
#[path = "support/native_capture_observer.rs"]
mod observer;
#[allow(dead_code)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[allow(dead_code)]
#[path = "support/native_public_mcp_fixture.rs"]
mod mcp_support;
#[allow(dead_code)]
#[path = "support/external_mcp_live_fixture.rs"]
mod external_live;
#[path = "support/external_mcp_adoption_publication.rs"]
mod external_publication;
#[path = "support/external_mcp_adoption_fixture.rs"]
mod external_adoption;
#[path = "support/external_mcp_adoption_controls.rs"]
mod adoption_controls;
#[path = "support/external_mcp_adoption_next.rs"]
mod adoption_next;

use codex_hepta_infer_worker_host::{ExternalMcpCellAdoptionErrorV1, ExternalMcpCellPredictionErrorV1};
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_types::AuthorityPosture;
use cell_support::{digest, id};
use external_adoption::AdoptionFixture;
use external_live::{ExternalLive, Scenario};
use state_support::PARAMETER_SCOPE;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_adoption_changes_second_original_request_and_preserves_history() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let mut live = ExternalLive::start(Scenario::Pair).await?;
        let result: TestResult<()> = async {
            let mut case = AdoptionFixture::prepare(&mut live).await?;
            adoption_controls::reject_stale(&mut case, &live).await?;
            let other = adoption_controls::other_registered_store(&live).await?;
            adoption_controls::reject_wrong_source_owner(&mut case, &live, &other).await?;
            let adopted = adoption_controls::adopt(&mut case, &live).await?;
            let next = adoption_next::observe(&mut live, &mut case, &adopted, PARAMETER_SCOPE).await?;
            let mut current = adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection));
            // Exercise the two real source-owner parameters separately. A live
            // proposal, published artifact and ACK cannot replace either owner.
            for (next_owner, training_owner) in [(&other, &live.store), (&live.store, &other)] {
                let rejected = next.observed.predict_adopted(next_owner, training_owner,
                    &adopted, &mut current).await.err()
                    .ok_or("a substituted Memory owner allowed adopted-head use")?;
                assert!(matches!(&rejected, ExternalMcpCellPredictionErrorV1::Source(_)));
                assert!(rejected.attempt().is_none());
                current.revalidate()?;
            }
            next.observed.revalidate_source(&live.store).await?;
            adopted.revalidate_source(&live.store).await?;
            let output = next.observed.predict_adopted(&live.store, &live.store, &adopted, &mut current).await?;
            std::assert_eq!(output.output(), &next.expected);
            std::assert_eq!(output.request_id(), &next.request.request_id);
            std::assert_eq!(output.input_digest(), next.request.input_digest);
            std::assert_eq!(output.source_binding_digest(), next.source_binding);
            std::assert_eq!(output.attempt().owner_calls(), 1);
            assert!(output.attempt().output_returned_before_final_source_admission());
            std::assert_eq!(output.authority(), AuthorityPosture::DENY_ALL);
            let mut wrong = next.request.clone();
            wrong.request_id = id("fixture:retagged-external-next-request");
            assert!(current.predict(&wrong, next.observed.features()).is_err());
            next.observed.predict_adopted(&live.store, &live.store, &adopted, &mut current).await?;
            drop(current);

            let before = case.state.owner.snapshot(&case.state.scope)?;
            case.state.owner.reset_at_frontier(&case.state.scope,
                digest("fixture:external-later-frontier"), before.writer_epoch + 1)?;
            let later = case.state.owner.snapshot(&case.state.scope)?;
            let bundle = case.fixture.bundles.current().cloned();
            let bundle_head = case.fixture.bundles.head_digest();
            std::assert_eq!(case.state.owner.admit_successor_and_reset(&case.transition)?,
                *adopted.receipt().state_receipt());
            let mut owners = case.plan.bind_owners(&case.fixture.artifacts,
                (&mut case.fixture.bundles, &mut case.state.owner),
                (&mut case.predecessor, &mut case.published.head),
                (&case.fixture.selector.verifier, &case.selection), &case.transition);
            let error = case.proposal.adopt_published(&live.store, &mut owners).await
                .err().ok_or("historical external adoption reinstalled old owners")?;
            assert!(matches!(error, ExternalMcpCellAdoptionErrorV1::Adoption(_)));
            drop(owners);
            std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, later);
            std::assert_eq!(case.fixture.bundles.current(), bundle.as_ref());
            std::assert_eq!(case.fixture.bundles.head_digest(), bundle_head);
            std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
                &case.state.owner, &case.transition)?.as_ref(), Some(adopted.receipt()));
            assert!(adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection)).revalidate().is_err());
            std::assert_eq!((live.service.calls().len(), live.response.requests().len()), (2, 4));
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}

#[derive(Clone, Copy)]
enum RevokedSource { Training, NextRequest }

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_adopted_use_refuses_training_source_revocation() -> TestResult<()> {
    revoked_source(RevokedSource::Training).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_adopted_use_refuses_next_source_revocation() -> TestResult<()> {
    revoked_source(RevokedSource::NextRequest).await
}

async fn revoked_source(which: RevokedSource) -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let mut live = ExternalLive::start(Scenario::Pair).await?;
        let result: TestResult<()> = async {
            let mut case = AdoptionFixture::prepare(&mut live).await?;
            let adopted = adoption_controls::adopt(&mut case, &live).await?;
            let next = adoption_next::observe(&mut live, &mut case, &adopted, PARAMETER_SCOPE).await?;
            let mut current = adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection));
            next.observed.predict_adopted(&live.store, &live.store, &adopted, &mut current).await?;
            drop(current);
            let state = case.state.owner.snapshot(&case.state.scope)?;
            let bundle = case.fixture.bundles.current().cloned();
            match which {
                RevokedSource::Training => {
                    live.store.revoke_shared_experience(&live.owner, &case.original_grant).await?;
                    assert!(adopted.revalidate_source(&live.store).await.is_err());
                    next.observed.revalidate_source(&live.store).await?;
                }
                RevokedSource::NextRequest => {
                    live.store.revoke_shared_experience(&live.owner, &next.grant).await?;
                    assert!(next.observed.revalidate_source(&live.store).await.is_err());
                    adopted.revalidate_source(&live.store).await?;
                }
            }
            let mut current = adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection));
            let rejected = next.observed.predict_adopted(&live.store, &live.store, &adopted, &mut current).await
                .err().ok_or("one revoked original source still allowed external adopted use")?;
            assert!(matches!(&rejected, ExternalMcpCellPredictionErrorV1::Source(_)));
            assert!(rejected.attempt().is_none());
            drop(current);
            match which {
                RevokedSource::Training => next.observed.revalidate_source(&live.store).await?,
                RevokedSource::NextRequest => adopted.revalidate_source(&live.store).await?,
            }
            std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, state);
            std::assert_eq!(case.fixture.bundles.current(), bundle.as_ref());
            // Separate real Artifact withdrawal, never a simulated rollback of
            // the committed local owner history or deletion of learned weights.
            case.fixture.withdraw(case.proposal.publication_source().dataset_digest)?;
            assert!(adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection)).revalidate().is_err());
            std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
                &case.state.owner, &case.transition)?.as_ref(), Some(adopted.receipt()));
            std::assert_eq!((live.service.calls().len(), live.response.requests().len()), (2, 4));
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_next_source_for_other_scope_cannot_use_adopted_head() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let mut live = ExternalLive::start(Scenario::Pair).await?;
        let result: TestResult<()> = async {
            let mut case = AdoptionFixture::prepare(&mut live).await?;
            let adopted = adoption_controls::adopt(&mut case, &live).await?;
            let next = adoption_next::observe(&mut live, &mut case, &adopted, "external.other.parameter-scope").await?;
            next.observed.revalidate_source(&live.store).await?;
            adopted.revalidate_source(&live.store).await?;
            let before = case.state.owner.snapshot(&case.state.scope)?;
            let bundle = case.fixture.bundles.current().cloned();
            let mut current = adopted.receipt().current_use(
                (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
                &mut case.published.head, (&case.fixture.selector.verifier, &case.selection));
            let error = next.observed.predict_adopted(&live.store, &live.store, &adopted, &mut current).await
                .err().ok_or("a different actual Replay parameter scope was accepted")?;
            assert!(matches!(&error, ExternalMcpCellPredictionErrorV1::Source(_)));
            assert!(error.attempt().is_none());
            current.revalidate()?;
            drop(current);
            std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, before);
            std::assert_eq!(case.fixture.bundles.current(), bundle.as_ref());
            std::assert_eq!((live.service.calls().len(), live.response.requests().len()), (2, 4));
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}
