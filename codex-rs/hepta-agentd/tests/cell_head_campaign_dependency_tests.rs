//! Real original owner, real campaign payloads and explicit synthetic rows.
//! This exercises same-kind version ancestry, not a production Circuit rollout.
use super::*;
use codex_hepta_types::StableId;

fn branch_b(case: &CampaignFixture) -> AnchoredCellHeadCampaignV1 {
    let initial = AnchoredCellHeadCampaignV1::new(
        id("campaign:publication"),
        case.first.anchor_head().clone(),
        case.first.anchor_declaration().clone(),
        Q,
        AnchoredHeadCampaignLimitsV1 {
            maximum_partitions: 2,
            maximum_anchor_delta_l2_q24: 8 * Q as u64,
            maximum_step_delta_l2_q24: 8 * Q as u64,
        },
    )
    .fixture();
    let partition = case
        .both
        .window()
        .partitions()
        .find(|part| part.partition_id() == &id("b"))
        .cloned()
        .fixture();
    let value = initial
        .revise(initial.digest(), &[], &[partition])
        .fixture();
    assert_eq!(value.head().generation().get(), 8);
    assert_eq!(value.parent_digest(), case.first.parent_digest());
    value
}

fn publish_revision(
    fixture: &PublicationFixture,
    owner: &mut LearningArtifactOwnerService,
    campaign: &AnchoredCellHeadCampaignV1,
    sources: &CellHeadCampaignPublicationSourcesV1,
    artifact: &str,
    parents: Vec<StableId>,
) -> (
    LearningArtifactPublishRequestV1,
    PreparedCellHeadPublicationV1,
) {
    let (mut sidecar, payload) = manifest(campaign, sources, /*now*/ 50);
    sidecar.artifact_id = id(artifact);
    sidecar.predecessor_ids = parents;
    let next = owner.registry().records().len() as u64 + 1;
    let request = fixture.request_payload_at(
        owner,
        sidecar,
        payload,
        PublicationAttempt {
            operation_id: id(&format!("publish:{artifact}")),
            registry_generation: Generation::new(next).fixture(),
            now: 50,
        },
    );
    let prepared =
        PreparedCellHeadPublicationV1::prepare_campaign(campaign, sources, request.clone())
            .fixture();
    prepared.publish(owner, /*now*/ 50).fixture();
    (request, prepared)
}

fn publish_parents(
    fixture: &PublicationFixture,
    owner: &mut LearningArtifactOwnerService,
    case: &CampaignFixture,
) -> LearningArtifactPublishRequestV1 {
    publish_revision(
        fixture,
        owner,
        &case.first,
        &case.first_sources,
        "artifact:dag-a",
        vec![],
    );
    let branch_b_sources = CellHeadCampaignPublicationSourcesV1 {
        anchor: source("anchor-a0"),
        partitions: BTreeMap::from([(id("b"), source("b"))]),
    };
    let (request, _) = publish_revision(
        fixture,
        owner,
        &branch_b(case),
        &branch_b_sources,
        "artifact:dag-b",
        vec![],
    );
    request
}

#[test]
fn campaign_full_multi_parent_cold_load_predicts_and_rebuilt_anchor_keeps_exact_sources() {
    let case = CampaignFixture::new();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    publish_parents(&fixture, &mut owner, &case);
    let (both, both_prepared) = publish_revision(
        &fixture,
        &mut owner,
        &case.both,
        &case.both_sources,
        "artifact:dag-both",
        vec![id("artifact:dag-a"), id("artifact:dag-b")],
    );
    owner = reopen(&fixture, owner, &both);
    let both_manifest = &both.admission.validated_manifest;
    let view = owner
        .current_artifact_view_v2(&both_manifest.manifest.artifact_id, /*now*/ 50)
        .fixture();
    assert_eq!(view.node_count(), 3);
    assert_eq!(view.manifest(), both_manifest);
    let mut loaded = load(
        &fixture,
        &owner,
        both_manifest,
        &case.both_sources,
        /*now*/ 50,
    )
    .fixture();
    let both_features = batch(case.both.head());
    assert_eq!(
        loaded.predict(&owner, &both_features, /*now*/ 50).fixture(),
        case.both.head().evaluate(&both_features).fixture()
    );
    let (restored, restored_prepared) = publish_revision(
        &fixture,
        &mut owner,
        &case.cleared,
        &case.anchor_sources,
        "artifact:dag-restored",
        vec![id("artifact:dag-both")],
    );
    let restored_manifest = &restored.admission.validated_manifest;
    assert_eq!(
        restored_manifest.manifest.source_dataset_digests,
        vec![source("anchor-a0").dataset_digest]
    );
    let decoded = LoadedAnchoredCellHeadPayloadV1::from_payload(
        &restored.payload,
        restored_manifest.manifest.bytes_digest,
    )
    .fixture();
    assert_eq!(decoded.statistics_digest(), None);
    assert_eq!(decoded.head().generation().get(), 10);
    withdraw_source(&mut owner, &source("b"), /*now*/ 51);
    assert!(loaded.predict(&owner, &both_features, /*now*/ 51).is_err());
    assert!(matches!(
        loaded.predict(&owner, &both_features, /*now*/ 51),
        Err(CellHeadPublicationErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(
        load(
            &fixture,
            &owner,
            both_manifest,
            &case.both_sources,
            /*now*/ 51
        )
        .is_err()
    );
    withdraw_source(&mut owner, &source("a"), /*now*/ 51);
    let mut config = fixture.config.clone();
    config.required_current_head = Some(restored.signed_current_head.clone());
    config.withdrawal_registry = owner.withdrawal_registry().clone();
    config.now = 51;
    drop(owner);
    owner = LearningArtifactOwnerService::open(config).fixture();
    let mut restored_model = load(
        &fixture,
        &owner,
        restored_manifest,
        &case.anchor_sources,
        /*now*/ 51,
    )
    .fixture();
    let features = batch(case.cleared.head());
    assert_eq!(
        restored_model
            .predict(&owner, &features, /*now*/ 51)
            .fixture(),
        case.cleared.head().evaluate(&features).fixture()
    );
    assert!(
        both_prepared
            .acknowledged_receipt(&owner)
            .fixture()
            .is_some()
    );
    assert!(
        restored_prepared
            .acknowledged_receipt(&owner)
            .fixture()
            .is_some()
    );
    withdraw_source(&mut owner, &source("anchor-a0"), /*now*/ 52);
    assert!(
        restored_model
            .predict(&owner, &features, /*now*/ 52)
            .is_err()
    );
}

#[test]
fn campaign_missing_or_tampered_target_and_parent_bodies_close_resident_use_until_reload() {
    let case = CampaignFixture::new();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let parent = publish_parents(&fixture, &mut owner, &case);
    let (target, prepared) = publish_revision(
        &fixture,
        &mut owner,
        &case.both,
        &case.both_sources,
        "artifact:dag-both",
        vec![id("artifact:dag-a"), id("artifact:dag-b")],
    );
    owner = reopen(&fixture, owner, &target);
    let manifest = &target.admission.validated_manifest;
    let features = batch(case.both.head());
    for request in [&parent, &target] {
        let digest = request.admission.validated_manifest.manifest_digest;
        let path = fixture
            .config
            .root
            .join("manifests")
            .join(format!("{digest}.manifest-v2"));
        let original = std::fs::read(&path).fixture();
        for damage in ["missing", "tampered"] {
            let mut loaded = load(
                &fixture,
                &owner,
                manifest,
                &case.both_sources,
                /*now*/ 50,
            )
            .fixture();
            let backup = fixture.directory.path().join("retained-original-body");
            match damage {
                "missing" => std::fs::rename(&path, &backup).fixture(),
                "tampered" => {
                    let mut bytes = original.clone();
                    *bytes.last_mut().fixture() ^= 1;
                    std::fs::write(&path, bytes).fixture();
                }
                _ => unreachable!(),
            }
            assert!(
                loaded.predict(&owner, &features, /*now*/ 50).is_err(),
                "{damage}"
            );
            assert!(
                load(
                    &fixture,
                    &owner,
                    manifest,
                    &case.both_sources,
                    /*now*/ 50
                )
                .is_err(),
                "{damage}"
            );
            assert!(prepared.acknowledged_receipt(&owner).fixture().is_some());
            match damage {
                "missing" => std::fs::rename(&backup, &path).fixture(),
                "tampered" => std::fs::write(&path, &original).fixture(),
                _ => unreachable!(),
            }
            assert!(matches!(
                loaded.predict(&owner, &features, /*now*/ 50),
                Err(CellHeadPublicationErrorV1::Pin(
                    PinnedCandidateLoadError::Unavailable
                ))
            ));
            let mut reloaded = load(
                &fixture,
                &owner,
                manifest,
                &case.both_sources,
                /*now*/ 50,
            )
            .fixture();
            assert_eq!(
                reloaded.predict(&owner, &features, /*now*/ 50).fixture(),
                case.both.head().evaluate(&features).fixture()
            );
        }
    }
}
