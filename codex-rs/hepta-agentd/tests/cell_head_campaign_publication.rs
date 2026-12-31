//! Real durable owner, fixture signing keys and synthetic fixed-anchor rows.
//! Source declarations exercise binding and withdrawal, not independent consent.

use std::collections::BTreeMap;

use codex_hepta_agentd::CellHeadCampaignPublicationSourcesV1;
use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::LoadedPublishedCellHeadV1;
use codex_hepta_agentd::PreparedCellHeadPublicationV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

#[allow(dead_code, reason = "shared original ridge fixture")]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(dead_code, reason = "shared durable owner fixture")]
#[path = "support/terminal_publication_owner.rs"]
mod support;
use cell_support::batch;
use cell_support::digest;
use cell_support::id;
use cell_support::learning_inputs;
use support::FixtureValue;
use support::PublicationAttempt;
use support::PublicationFixture;

const Q: i64 = 1 << 24;

fn source(label: &str) -> CellHeadPublicationSourceV1 {
    CellHeadPublicationSourceV1 {
        dataset_digest: digest(&format!("fixture:dataset:{label}")),
        source_use_digest: digest(&format!("fixture:source-use:{label}")),
    }
}

struct CampaignFixture {
    first: AnchoredCellHeadCampaignV1,
    both: AnchoredCellHeadCampaignV1,
    cleared: AnchoredCellHeadCampaignV1,
    first_sources: CellHeadCampaignPublicationSourcesV1,
    both_sources: CellHeadCampaignPublicationSourcesV1,
    anchor_sources: CellHeadCampaignPublicationSourcesV1,
}

impl CampaignFixture {
    fn new() -> Self {
        let (anchor, declaration, _) = learning_inputs();
        let initial = AnchoredCellHeadCampaignV1::new(
            id("campaign:publication"),
            anchor,
            declaration,
            Q,
            AnchoredHeadCampaignLimitsV1 {
                maximum_partitions: 2,
                maximum_anchor_delta_l2_q24: 8 * Q as u64,
                maximum_step_delta_l2_q24: 8 * Q as u64,
            },
        )
        .fixture();
        let partition = |label: &str, target| {
            let statistics = HeadStatisticsV1::from_rows(
                initial.window().contract().clone(),
                &[HeadTrainingRowV1 {
                    sample_id: digest(&format!("fixture:sample:{label}")),
                    features_q24: vec![0],
                    targets_q24: vec![target, 0],
                }],
            )
            .fixture();
            HeadStatisticsPartitionV1::new(id(label), source(label).binding_digest(), statistics)
                .fixture()
        };
        let a = partition("a", Q);
        let b = partition("b", Q / 4);
        let first = initial.revise(initial.digest(), &[], &[a]).fixture();
        let both = first.revise(first.digest(), &[], &[b]).fixture();
        let removals = both
            .window()
            .partitions()
            .map(|part| HeadStatisticsPartitionRemovalV1 {
                partition_id: part.partition_id().clone(),
                expected_partition_digest: part.digest(),
            })
            .collect::<Vec<_>>();
        let cleared = both.revise(both.digest(), &removals, &[]).fixture();
        let anchor_sources = CellHeadCampaignPublicationSourcesV1 {
            anchor: source("anchor-a0"),
            partitions: BTreeMap::new(),
        };
        let first_sources = CellHeadCampaignPublicationSourcesV1 {
            partitions: BTreeMap::from([(id("a"), source("a"))]),
            ..anchor_sources.clone()
        };
        let both_sources = CellHeadCampaignPublicationSourcesV1 {
            partitions: BTreeMap::from([(id("a"), source("a")), (id("b"), source("b"))]),
            ..anchor_sources.clone()
        };
        assert_eq!(
            (
                initial.head().generation().get(),
                first.head().generation().get(),
                both.head().generation().get(),
                cleared.head().generation().get()
            ),
            (7, 8, 9, 10)
        );
        Self {
            first,
            both,
            cleared,
            first_sources,
            both_sources,
            anchor_sources,
        }
    }
}

fn manifest(
    campaign: &AnchoredCellHeadCampaignV1,
    sources: &CellHeadCampaignPublicationSourcesV1,
    now: u64,
) -> (LearningArtifactManifestV2, Vec<u8>) {
    let payload = encode_cell_head_campaign_payload_v1(campaign).fixture();
    let declaration = campaign.anchor_declaration();
    let contract = &declaration.contract;
    let generation = campaign.head().generation().get();
    let mut lineage_digests = vec![
        campaign.digest(),
        campaign.parent_digest(),
        campaign.window().digest(),
        campaign.head().head_digest(),
        campaign.anchor_head().head_digest(),
        declaration.semantic_owner_record_digest,
        declaration.source_head_digest,
        contract.encoder_digest,
        contract.digest().fixture(),
        sources.anchor.binding_digest(),
    ];
    if let Some(solution) = campaign.solution() {
        lineage_digests.push(solution.statistics_digest);
    }
    lineage_digests.extend(
        sources
            .partitions
            .values()
            .map(CellHeadPublicationSourceV1::binding_digest),
    );
    lineage_digests.sort_unstable();
    lineage_digests.dedup();
    let mut datasets = std::iter::once(&sources.anchor)
        .chain(sources.partitions.values())
        .map(|source| source.dataset_digest)
        .collect::<Vec<_>>();
    datasets.sort_unstable();
    datasets.dedup();
    (
        LearningArtifactManifestV2 {
            artifact_id: id(&format!("artifact:campaign-generation-{generation}")),
            kind: ArtifactKind::Policy,
            generation: campaign.head().generation(),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: datasets,
            lineage_digests,
            predecessor_ids: if generation == 8 {
                Vec::new()
            } else {
                vec![id(&format!(
                    "artifact:campaign-generation-{}",
                    generation - 1
                ))]
            },
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload),
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("fixture:campaign-code"),
            runtime_tuple_digest: digest("fixture:campaign-runtime"),
            device_profile_digest: digest("fixture:host"),
            objective_class_digest: contract.objective_digest,
            compatibility_digest: contract.digest().fixture(),
            schema_profile_digest: cell_head_campaign_payload_schema_v1(),
            normalization_digest: contract.normalization_digest,
            producer_id: id("fixture:producer"),
            created_at: now,
            expires_at: 500,
        },
        payload,
    )
}

fn attempt(generation: Generation, now: u64) -> PublicationAttempt {
    PublicationAttempt {
        operation_id: id(&format!("publish:campaign-generation-{}", generation.get())),
        registry_generation: Generation::new(generation.get() - 7).fixture(),
        now,
    }
}

fn request(
    fixture: &PublicationFixture,
    owner: &LearningArtifactOwnerService,
    campaign: &AnchoredCellHeadCampaignV1,
    sources: &CellHeadCampaignPublicationSourcesV1,
    now: u64,
) -> LearningArtifactPublishRequestV1 {
    let (manifest, payload) = manifest(campaign, sources, now);
    fixture.request_payload_at(
        owner,
        manifest,
        payload,
        attempt(campaign.head().generation(), now),
    )
}

fn reopen(
    fixture: &PublicationFixture,
    owner: LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
) -> LearningArtifactOwnerService {
    let mut config = fixture.config.clone();
    config.required_current_head = Some(request.signed_current_head.clone());
    // Withdrawal authentication and durable distribution remain host duties.
    config.withdrawal_registry = owner.withdrawal_registry().clone();
    config.now = request.now;
    drop(owner);
    LearningArtifactOwnerService::open(config).fixture()
}

fn load(
    fixture: &PublicationFixture,
    owner: &LearningArtifactOwnerService,
    manifest: &ValidatedArtifactManifestV2,
    sources: &CellHeadCampaignPublicationSourcesV1,
    now: u64,
) -> Result<LoadedPublishedCellHeadV1, CellHeadPublicationErrorV1> {
    let (snapshot, payload) = fixture.files_for_payload_at(
        owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
        now,
    );
    LoadedPublishedCellHeadV1::load_campaign(
        owner,
        snapshot,
        payload,
        manifest.clone(),
        sources,
        now,
    )
}

fn withdraw_source(
    owner: &mut LearningArtifactOwnerService,
    source: &CellHeadPublicationSourceV1,
    now: u64,
) {
    let mut frontier = owner.withdrawal_registry().clone();
    frontier
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id(&format!("withdraw:{}", source.dataset_digest)),
            dataset_digest: source.dataset_digest,
            source_tombstone_digest: digest("fixture:tombstone"),
            authority_id: id("fixture:source-owner"),
            credential_chain_digest: digest("fixture:credential"),
            signing_key_digest: digest("fixture:key"),
            authority_epoch: 1,
            issued_at: now,
        })
        .fixture();
    owner.install_withdrawal_frontier(frontier).fixture();
}

#[test]
fn campaign_successors_cold_load_and_withdrawal_restores_only_anchor_provenance() {
    let case = CampaignFixture::new();
    let first_head = case.first.head().clone();
    let both_head = case.both.head().clone();
    let anchor_head = case.cleared.anchor_head().clone();
    let restored_head = case.cleared.head().clone();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let first = request(
        &fixture,
        &owner,
        &case.first,
        &case.first_sources,
        /*now*/ 50,
    );
    let first_manifest = first.admission.validated_manifest.clone();
    let prepared_first = PreparedCellHeadPublicationV1::prepare_campaign(
        &case.first,
        &case.first_sources,
        first.clone(),
    )
    .fixture();
    let first_ack = prepared_first.publish(&mut owner, /*now*/ 50).fixture();
    assert_eq!(
        prepared_first.publish(&mut owner, /*now*/ 50).fixture(),
        first_ack
    );
    owner = reopen(&fixture, owner, &first);
    let mut first_loaded = load(
        &fixture,
        &owner,
        &first_manifest,
        &case.first_sources,
        /*now*/ 50,
    )
    .fixture();
    let first_features = batch(&first_head);
    assert_eq!(
        first_loaded
            .predict(&owner, &first_features, /*now*/ 50)
            .fixture(),
        first_head.evaluate(&first_features).fixture()
    );

    let both = request(
        &fixture,
        &owner,
        &case.both,
        &case.both_sources,
        /*now*/ 51,
    );
    let both_manifest = both.admission.validated_manifest.clone();
    let prepared_both = PreparedCellHeadPublicationV1::prepare_campaign(
        &case.both,
        &case.both_sources,
        both.clone(),
    )
    .fixture();
    let both_ack = prepared_both.publish(&mut owner, /*now*/ 51).fixture();
    drop(case.first);
    drop(case.both);
    owner = reopen(&fixture, owner, &both);
    let mut both_loaded = load(
        &fixture,
        &owner,
        &both_manifest,
        &case.both_sources,
        /*now*/ 51,
    )
    .fixture();
    let both_features = batch(&both_head);
    assert_eq!(
        both_loaded
            .predict(&owner, &both_features, /*now*/ 51)
            .fixture(),
        both_head.evaluate(&both_features).fixture()
    );
    assert_eq!(both_loaded.declaration().contract.generation.get(), 7);
    for source in case.both_sources.partitions.values() {
        withdraw_source(&mut owner, source, /*now*/ 52);
    }
    assert!(
        first_loaded
            .predict(&owner, &first_features, /*now*/ 52)
            .is_err()
    );
    assert!(
        both_loaded
            .predict(&owner, &both_features, /*now*/ 52)
            .is_err()
    );
    assert!(matches!(
        both_loaded.predict(&owner, &both_features, /*now*/ 53),
        Err(CellHeadPublicationErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(
        load(
            &fixture,
            &owner,
            &first_manifest,
            &case.first_sources,
            /*now*/ 52
        )
        .is_err()
    );
    assert!(
        load(
            &fixture,
            &owner,
            &both_manifest,
            &case.both_sources,
            /*now*/ 52
        )
        .is_err()
    );

    let (mut independent, payload) = manifest(&case.cleared, &case.anchor_sources, /*now*/ 53);
    independent.provenance_mode = ProvenanceModeV1::DatasetIndependent;
    independent.source_dataset_digests.clear();
    let invalid = fixture.request_payload_at(
        &owner,
        independent,
        payload,
        attempt(case.cleared.head().generation(), /*now*/ 53),
    );
    assert!(
        PreparedCellHeadPublicationV1::prepare_campaign(
            &case.cleared,
            &case.anchor_sources,
            invalid,
        )
        .is_err()
    );

    let restored = request(
        &fixture,
        &owner,
        &case.cleared,
        &case.anchor_sources,
        /*now*/ 53,
    );
    let restored_manifest = restored.admission.validated_manifest.clone();
    let decoded = LoadedAnchoredCellHeadPayloadV1::from_payload(
        &restored.payload,
        restored_manifest.manifest.bytes_digest,
    )
    .fixture();
    assert_eq!(decoded.statistics_digest(), None);
    assert_eq!(decoded.partition_source_bindings().len(), 0);
    assert_eq!(
        restored_manifest.manifest.source_dataset_digests,
        vec![source("anchor-a0").dataset_digest]
    );
    assert_eq!(
        (restored_head.weights_q24(), restored_head.bias_q24()),
        (anchor_head.weights_q24(), anchor_head.bias_q24())
    );
    let prepared_restore = PreparedCellHeadPublicationV1::prepare_campaign(
        &case.cleared,
        &case.anchor_sources,
        restored.clone(),
    )
    .fixture();
    drop(case.cleared);
    let restored_ack = prepared_restore.publish(&mut owner, /*now*/ 53).fixture();
    owner = reopen(&fixture, owner, &restored);
    let mut loaded = load(
        &fixture,
        &owner,
        &restored_manifest,
        &case.anchor_sources,
        /*now*/ 53,
    )
    .fixture();
    let features = batch(&restored_head);
    assert_eq!(
        loaded.predict(&owner, &features, /*now*/ 53).fixture(),
        restored_head.evaluate(&features).fixture()
    );
    assert!(
        load(
            &fixture,
            &owner,
            &both_manifest,
            &case.both_sources,
            /*now*/ 53
        )
        .is_err()
    );
    assert_eq!(
        prepared_first.acknowledged_receipt(&owner).fixture(),
        Some(first_ack)
    );
    assert_eq!(
        prepared_both.acknowledged_receipt(&owner).fixture(),
        Some(both_ack)
    );
    assert_eq!(owner.registry().records().len(), 3);
    withdraw_source(&mut owner, &case.anchor_sources.anchor, /*now*/ 54);
    assert!(loaded.predict(&owner, &features, /*now*/ 54).is_err());
    assert!(
        load(
            &fixture,
            &owner,
            &restored_manifest,
            &case.anchor_sources,
            /*now*/ 54
        )
        .is_err()
    );
    assert_eq!(
        prepared_restore.acknowledged_receipt(&owner).fixture(),
        Some(restored_ack)
    );
}

#[test]
fn campaign_source_coverage_is_checked_again_on_real_cold_load() {
    let case = CampaignFixture::new();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let publish = request(
        &fixture,
        &owner,
        &case.first,
        &case.first_sources,
        /*now*/ 50,
    );
    let manifest = publish.admission.validated_manifest.clone();
    let mut missing = case.first_sources.clone();
    missing.partitions.clear();
    let mut extra = case.first_sources.clone();
    extra.partitions.insert(id("unretained"), source("b"));
    let mut rebound = case.first_sources.clone();
    rebound.partitions.insert(id("a"), source("b"));
    let mut wrong_anchor = case.first_sources.clone();
    wrong_anchor.anchor = source("other-anchor");
    let invalid = [missing, extra, rebound, wrong_anchor];
    for sources in &invalid {
        assert!(
            PreparedCellHeadPublicationV1::prepare_campaign(&case.first, sources, publish.clone(),)
                .is_err()
        );
    }
    assert!(owner.registry().records().is_empty());
    PreparedCellHeadPublicationV1::prepare_campaign(
        &case.first,
        &case.first_sources,
        publish.clone(),
    )
    .fixture()
    .publish(&mut owner, /*now*/ 50)
    .fixture();
    owner = reopen(&fixture, owner, &publish);
    for sources in &invalid {
        assert!(load(&fixture, &owner, &manifest, sources, /*now*/ 50).is_err());
    }
    let (snapshot, payload) = fixture.files_for_payload_at(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
        /*now*/ 50,
    );
    assert!(
        LoadedPublishedCellHeadV1::load(
            &owner,
            snapshot,
            payload,
            manifest.clone(),
            &case.first_sources.anchor,
            /*now*/ 50,
        )
        .is_err()
    );
    assert!(
        load(
            &fixture,
            &owner,
            &manifest,
            &case.first_sources,
            /*now*/ 50
        )
        .is_ok()
    );
}

#[test]
fn campaign_manifest_requires_real_datasets_and_complete_revision_lineage() {
    let case = CampaignFixture::new();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let (original, payload) = manifest(&case.first, &case.first_sources, /*now*/ 50);
    let mut candidates = Vec::new();
    let mut omitted = original.clone();
    omitted
        .source_dataset_digests
        .retain(|pin| *pin != source("anchor-a0").dataset_digest);
    candidates.push(omitted);
    let mut extra = original.clone();
    extra
        .source_dataset_digests
        .push(source("unretained").dataset_digest);
    candidates.push(extra);
    let mut wrong_schema = original.clone();
    wrong_schema.schema_profile_digest = cell_head_ridge_payload_schema_v1();
    candidates.push(wrong_schema);
    for pin in [
        case.first.digest(),
        case.first.parent_digest(),
        case.first.window().digest(),
        case.first.solution().fixture().statistics_digest,
        source("a").binding_digest(),
        source("anchor-a0").binding_digest(),
    ] {
        let mut missing = original.clone();
        missing.lineage_digests.retain(|actual| *actual != pin);
        candidates.push(missing);
    }
    for candidate in candidates {
        let altered = fixture.request_payload_at(
            &owner,
            candidate,
            payload.clone(),
            attempt(case.first.head().generation(), /*now*/ 50),
        );
        assert!(
            PreparedCellHeadPublicationV1::prepare_campaign(
                &case.first,
                &case.first_sources,
                altered,
            )
            .is_err()
        );
    }
    assert!(owner.registry().records().is_empty());
}

#[test]
fn campaign_cold_load_refuses_missing_multi_parent_bodies_while_retaining_all_source_datasets() {
    let case = CampaignFixture::new();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let (mut sidecar, payload) = manifest(&case.both, &case.both_sources, /*now*/ 50);
    let datasets = sidecar.source_dataset_digests.clone();
    assert_eq!(datasets.len(), 3);
    let parents = vec![
        id("artifact:declared-parent-a"),
        id("artifact:declared-parent-b"),
    ];
    sidecar.predecessor_ids = parents.clone();
    let publish = fixture.request_payload_at(
        &owner,
        sidecar,
        payload,
        attempt(case.both.head().generation(), /*now*/ 50),
    );
    let manifest = publish.admission.validated_manifest.clone();
    let prepared = PreparedCellHeadPublicationV1::prepare_campaign(
        &case.both,
        &case.both_sources,
        publish.clone(),
    )
    .fixture();
    let ack = prepared.publish(&mut owner, /*now*/ 50).fixture();
    assert_eq!(manifest.manifest.predecessor_ids, parents);
    assert_eq!(manifest.manifest.source_dataset_digests, datasets);
    assert_eq!(
        owner
            .registry()
            .manifest(&manifest.manifest.artifact_id)
            .fixture()
            .predecessor_id,
        None
    );
    owner = reopen(&fixture, owner, &publish);
    assert!(matches!(
        load(
            &fixture,
            &owner,
            &manifest,
            &case.both_sources,
            /*now*/ 50
        ),
        Err(CellHeadPublicationErrorV1::Owner(
            codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError::Dependency(
                codex_hepta_learning_artifacts::ArtifactDependencyErrorV2::MissingArtifact(_)
            )
        ))
    ));
    assert_eq!(prepared.acknowledged_receipt(&owner).fixture(), Some(ack));
    assert_eq!(owner.registry().records().len(), 1);
}

#[path = "support/cell_head_campaign_dependency_tests.rs"]
mod dependency;
