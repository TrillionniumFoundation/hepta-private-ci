//! Real three-scope source admission against an actually adopted g3 owner.
use super::*;
use codex_hepta_agentd::FixedAnchorRidgeTargetV3;
use codex_hepta_agentd::PreparedRidgeG4InputV1;
use codex_hepta_agentd::RidgeG4InputOriginV1;
use codex_hepta_agentd::SharedRidgeSourceBatchV2;

struct Setup {
    r: Ready,
    files: Files,
    slot: Option<RidgeReadoutSlotV1>,
    identity: SharedRidgeReadoutRestoreIdentityV3,
    publish: LearningArtifactPublishRequestV1,
    g3_source: SharedExperienceUseV1,
    original4: SharedExperienceUseV1,
    dataset4: DatasetSnapshotReceiptV3,
}
impl Setup {
    async fn new() -> Self {
        let mut r = Ready::new(60).await;
        let files = Files::new();
        let (slot, identity, publish, g3_source) = published(&mut r, &files).await;
        let mut body = serde_json::from_str(g3_source.memory().content.as_str()).unwrap();
        // This new Decision is appended after g3 publication and before the
        // registered owner immutably borrows the actual LedgerWriter.
        r.append_equal_decision("g4-fourth", &mut body);
        let (original4, _) = r.wrapper("g4-original-four", &body).await;
        let dataset4 = freeze(&r.experiment.owner, "g4-dataset-four");
        Self {
            r,
            files,
            slot: Some(slot),
            identity,
            publish,
            g3_source,
            original4,
            dataset4,
        }
    }
    async fn registered(&self, slot: RidgeReadoutSlotV1) -> RegisteredRidgeReadoutOwnerV1<'_> {
        let mut owner = register(&self.r, slot).await;
        adopt(
            &self.r,
            &self.files,
            &self.identity,
            &self.publish,
            &mut owner,
        )
        .await;
        owner
    }
    fn original_batch(&self) -> SharedRidgeSourceBatchV2 {
        self.r.batch(&self.original4, self.dataset4.clone())
    }
}
async fn grant_g4(
    r: &Ready,
    source: &SharedExperienceUseV1,
    target: &FixedAnchorRidgeTargetV3,
) -> SharedExperienceUseV1 {
    r.store
        .grant_shared_experience(
            &r.memory_owner,
            &SharedExperienceGrantV1 {
                memory_id: source.memory().id.memory_id.clone(),
                memory_revision: source.memory().id.revision,
                consumer: source.consumer().clone(),
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: target.parameter_scope().to_owned(),
                    artifact_consumer: source.consumer().agent_id().clone(),
                },
                expires_at_unix_seconds: source.expires_at_unix_seconds(),
            },
            0,
        )
        .await
        .unwrap()
}
async fn prepared(
    s: &Setup,
    owner: &mut RegisteredRidgeReadoutOwnerV1<'_>,
) -> (
    PreparedRidgeG4InputV1,
    SharedExperienceUseV1,
    FixedAnchorRidgeTargetV3,
) {
    let version = owner.version().unwrap();
    let target = owner
        .ridge_g4_target_v1(&version, &s.r.owner, 50)
        .await
        .unwrap();
    let source = grant_g4(&s.r, &s.original4, &target).await;
    let input = owner
        .prepare_ridge_g4_sources_v1(
            &version,
            &target,
            RidgeG4InputOriginV1::CurrentG3Members,
            &[s.original_batch()],
            &[s.r.batch(&source, s.dataset4.clone())],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    (input, source, target)
}

#[tokio::test]
async fn g4_three_scopes_preserve_g1_moments_and_continue_after_reclaim() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let registration = owner.registration_identity().clone();
    let history = owner.history();
    let registry = s.r.owner.registry().snapshot();
    let ledger = s.r.experiment.owner.witness_frontier().unwrap();
    let (mut input, source, target) = prepared(&s, &mut owner).await;
    assert_eq!(input.summary().member_count, 4);
    assert_eq!(input.summary().additional_members_vs_g3, 1);
    let mut parent = s.r.parent().await;
    let whole =
        s.r.host
            .prepare_fixed_anchor_ridge_state_v1(
                &mut parent,
                &s.r.experiment.owner,
                &s.r.owner,
                &[s.original_batch()],
                50,
            )
            .await
            .unwrap();
    assert_eq!(
        input.snapshot().unwrap().statistics,
        whole.snapshot().unwrap().statistics
    );
    assert_eq!(
        input.snapshot().unwrap().members,
        whole.snapshot().unwrap().members
    );
    assert_eq!(
        input.snapshot().unwrap().member_index_digest,
        whole.snapshot().unwrap().member_index_digest
    );
    assert_eq!(input.snapshot().unwrap().anchor.generation().get(), 1);
    assert_eq!(owner.history(), history);
    assert_eq!(owner.version().unwrap(), version);
    assert_eq!(s.r.owner.registry().snapshot(), registry);
    assert_eq!(s.r.experiment.owner.witness_frontier().unwrap(), ledger);
    owner
        .execute_v1(
            &version,
            id("g4-input-tail"),
            id("g4-input-query"),
            &[0, 0, 0],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    let after_inference = owner.history();
    let snapshot = input.snapshot().unwrap().clone();
    owner
        .revalidate_ridge_g4_sources_v1(&version, &mut input, &s.r.owner, 50)
        .await
        .unwrap();
    assert_eq!(input.snapshot().unwrap(), &snapshot);
    assert_eq!(owner.history(), after_inference);
    let pending = input.into_fixed_anchor_state().unwrap();
    let body: serde_json::Value =
        serde_json::from_str(s.original4.memory().content.as_str()).unwrap();
    let (wrapper, _) = s.r.wrapper("g4-authorized-wrapper", &body).await;
    let wrapper = grant_g4(&s.r, &wrapper, &target).await;
    let input = owner
        .prepare_ridge_g4_sources_v1(
            &version,
            &target,
            RidgeG4InputOriginV1::Pending(Box::new(pending)),
            &[s.original_batch()],
            &[
                s.r.batch(&source, s.dataset4.clone()),
                s.r.batch(&wrapper, s.dataset4.clone()),
            ],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(input.summary().new_authorization_count, 2);
    assert_eq!(
        input.snapshot().unwrap(),
        &snapshot,
        "same semantic members are not counted twice"
    );
    let pending = input.into_fixed_anchor_state().unwrap();
    drop(owner);
    let mut body = serde_json::from_str(s.original4.memory().content.as_str()).unwrap();
    s.r.append_equal_decision("g4-fifth", &mut body);
    let (original5, _) = s.r.wrapper("g4-original-five", &body).await;
    let dataset5 = freeze(&s.r.experiment.owner, "g4-dataset-five");
    let mut owner =
        s.r.host
            .reopen_registered_ridge_readout_g3_v1(
                &registration,
                cold(&s.r, &s.files, &s.identity, &s.publish).await,
                s.files.handles(),
                &s.r.experiment.owner,
                native::selector(&s.r.publication.config.trust, native::selector_key()),
                &s.r.owner,
                50,
            )
            .await
            .unwrap();
    let version5 = owner.version().unwrap();
    assert!(version5.epoch() > version.epoch());
    let target5 = owner
        .ridge_g4_target_v1(&version5, &s.r.owner, 50)
        .await
        .unwrap();
    assert_eq!(target5, target);
    let source5 = grant_g4(&s.r, &original5, &target5).await;
    let input5 = owner
        .prepare_ridge_g4_sources_v1(
            &version5,
            &target5,
            RidgeG4InputOriginV1::Pending(Box::new(pending)),
            &[s.r.batch(&original5, dataset5.clone())],
            &[s.r.batch(&source5, dataset5)],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(input5.summary().member_count, 5);
    assert_eq!(input5.summary().additional_members_vs_g3, 2);
    assert_eq!(owner.version().unwrap(), version5);
    assert_eq!(
        s.r.owner.registry().records().len(),
        3,
        "no g4 fit or publication"
    );
}

#[path = "shared_ridge_g4_source_cancellation.rs"]
mod cancellation;
#[path = "shared_ridge_g4_source_failures.rs"]
mod failures;

#[path = "shared_ridge_g4_detached_fit.rs"]
mod detached_fit;
