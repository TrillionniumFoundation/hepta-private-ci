//! Synthetic native and MCP observations composed through the real learning,
//! durable publication and cold-prediction interfaces. Fixture keys and declared
//! teacher identities do not establish independent users or production adoption.

use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::LoadedPublishedCellHeadV1;
use codex_hepta_agentd::PreparedCellHeadPublicationV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;

#[allow(dead_code, reason = "shared fixture also supports numeric publication")]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(
    dead_code,
    reason = "shared fixture also supports terminal-owner integration tests"
)]
#[path = "support/terminal_publication_owner.rs"]
mod support;
#[path = "support/trajectory_head_fixture.rs"]
mod trajectory_fixture;
use cell_support::*;
use support::FixtureValue;
use support::PublicationFixture;

#[test]
fn cell_head_trajectory_publication_reopens_predicts_and_rejects_retired_sources() {
    for withdraw_dataset in [false, true] {
        let (candidate, batches) = trajectory_fixture::trajectory_candidate();
        assert_eq!(batches.len(), 2);
        let merged = batches[0]
            .statistics()
            .merge_exact(batches[1].statistics())
            .fixture();
        assert_eq!(
            merged.digest().fixture(),
            candidate.solution().statistics_digest
        );
        assert_eq!(merged.sample_count(), 2);
        let lineage = batches
            .iter()
            .map(codex_hepta_neuron::TrajectoryHeadBatchV1::digest)
            .collect::<Vec<_>>();
        let expected_head = candidate.head().clone();
        let fixture = PublicationFixture::new(id("fixture:producer"));
        let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
        let request = request(&fixture, &owner, &candidate, &lineage);
        let manifest = request.admission.validated_manifest.clone();
        let mut restart = fixture.config.clone();
        restart.required_current_head = Some(request.signed_current_head.clone());
        let prepared = PreparedCellHeadPublicationV1::prepare_trajectories(
            &candidate,
            &batches,
            &source(),
            request,
        )
        .fixture();
        let acknowledgement = prepared.publish(&mut owner, 50).fixture();
        drop(owner);
        drop(candidate);
        drop(batches);
        let mut owner = LearningArtifactOwnerService::open(restart).fixture();
        let (snapshot, payload) = fixture.files_for_payload(
            &owner,
            &manifest.manifest.artifact_id,
            manifest.manifest.bytes_digest,
        );
        let mut loaded = LoadedPublishedCellHeadV1::load(
            &owner,
            snapshot,
            payload,
            manifest.clone(),
            &source(),
            50,
        )
        .fixture();
        let features = batch(&expected_head);
        assert_eq!(
            loaded.predict(&owner, &features, 50).fixture(),
            expected_head.evaluate(&features).fixture()
        );
        let retired_at = if withdraw_dataset {
            withdraw(&mut owner);
            51
        } else {
            501
        };
        assert!(loaded.predict(&owner, &features, retired_at).is_err());
        assert!(matches!(
            loaded.predict(&owner, &features, retired_at + 1),
            Err(CellHeadPublicationErrorV1::Pin(
                PinnedCandidateLoadError::Unavailable
            ))
        ));
        assert_eq!(
            prepared.acknowledged_receipt(&owner).fixture(),
            Some(acknowledgement)
        );
        let (snapshot, payload) = fixture.files_for_payload(
            &owner,
            &manifest.manifest.artifact_id,
            manifest.manifest.bytes_digest,
        );
        assert!(
            LoadedPublishedCellHeadV1::load(
                &owner,
                snapshot,
                payload,
                manifest,
                &source(),
                retired_at
            )
            .is_err()
        );
    }
}

#[test]
fn cell_head_trajectory_publication_requires_full_provenance_and_exact_merged_statistics() {
    let (candidate, batches) = trajectory_fixture::trajectory_candidate();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let missing = request(&fixture, &owner, &candidate, &[]);
    assert!(matches!(
        PreparedCellHeadPublicationV1::prepare_trajectories(
            &candidate,
            &batches,
            &source(),
            missing
        ),
        Err(CellHeadPublicationErrorV1::Binding("trajectory provenance"))
    ));
    let lineage = batches
        .iter()
        .map(codex_hepta_neuron::TrajectoryHeadBatchV1::digest)
        .collect::<Vec<_>>();
    let complete = request(&fixture, &owner, &candidate, &lineage);
    let duplicate_batches = [batches[0].clone(), batches[0].clone()];
    assert!(matches!(
        PreparedCellHeadPublicationV1::prepare_trajectories(
            &candidate,
            &duplicate_batches,
            &source(),
            complete.clone()
        ),
        Err(CellHeadPublicationErrorV1::Statistics(
            codex_hepta_neuron::HeadLearningErrorV1::DuplicateSample
        ))
    ));
    assert!(matches!(
        PreparedCellHeadPublicationV1::prepare_trajectories(
            &candidate,
            &batches[..1],
            &source(),
            complete.clone()
        ),
        Err(CellHeadPublicationErrorV1::Binding("trajectory statistics"))
    ));
    assert!(
        PreparedCellHeadPublicationV1::prepare_trajectories(
            &candidate,
            &[],
            &source(),
            complete.clone()
        )
        .is_err()
    );
    assert!(
        PreparedCellHeadPublicationV1::prepare_trajectories(
            &candidate,
            &batches,
            &source(),
            complete
        )
        .is_ok()
    );
    assert!(owner.registry().records().is_empty());
}
