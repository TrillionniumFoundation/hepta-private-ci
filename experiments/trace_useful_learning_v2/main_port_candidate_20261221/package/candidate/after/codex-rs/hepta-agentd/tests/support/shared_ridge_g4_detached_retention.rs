//! Newly admitted zero-residual rows remain available after a NoActionChange fit.
use super::*;

pub(super) async fn zero_residual_setup() -> Setup {
    let mut r = Ready::new(60).await;
    let files = Files::new();
    let mut body = fixture::content();
    r.append_equal_decision("g4-zero-third", &mut body);
    body["observations"][2]["features_q24"] = serde_json::json!([0, fixture::Q, 0]);
    let (original3, _) = r.wrapper("g4-zero-original-three", &body).await;
    let dataset3 = freeze(&r.experiment.owner, "g4-zero-dataset-three");
    let mut parent = r.parent().await;
    let state = r
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&original3, dataset3.clone())],
            50,
        )
        .await
        .unwrap();
    let descendant = r
        .host
        .ridge_descendant_target_v2(&mut parent, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    let g3_source = grant(&r, &original3, &descendant).await;
    let input = descendant
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&g3_source, dataset3)],
            50,
        )
        .await
        .unwrap();
    let mut slot = r
        .host
        .open_ridge_readout_slot_v1(
            id("g3-publication-slot"),
            parent,
            files.handles(),
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let fitted = slot
        .fit_descendant_readout_v1(
            &slot.version().unwrap(),
            id("g3-zero-residual-parent"),
            &descendant,
            input,
            &r.experiment.owner,
            &r.owner,
            budget(),
            50,
        )
        .await
        .unwrap();
    assert!(fitted.has_action_change());
    let SharedRidgeReadoutBuildOutcomeV3::Candidate(mut candidate) = slot
        .build_descendant_readout_artifact_v3(
            &slot.version().unwrap(),
            fitted,
            &descendant,
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap()
    else {
        panic!("third row changes the actual g3 parent");
    };
    saved::staged(&files.root.path().join("g2.restore"), |file| {
        write_shared_ridge_restore_v1(file, &r.pin, &r.request).unwrap()
    });
    let publish = request(&r, &candidate);
    let identity = saved::staged(&files.root.path().join("g3.restore"), |file| {
        write_shared_ridge_readout_restore_v3(file, &candidate, &publish).unwrap()
    });
    slot.publish_descendant_readout_artifact_v3(
        &slot.version().unwrap(),
        &mut candidate,
        &descendant,
        &r.experiment.owner,
        &mut r.owner,
        publish.clone(),
    )
    .await
    .unwrap();
    r.append_equal_decision("g4-zero-fourth", &mut body);
    body["observations"][3]["features_q24"] = serde_json::json!([0, 2 * fixture::Q, 0]);
    // With lambda=1 and original rows (-1,0)->read, (1,0)->abstain,
    // the third read row (0,1) gives read coefficients (-1/3,2/7,3/7)
    // and abstain (1/3,-1/7,2/7), including the bias. Thus (0,2)->read
    // has zero exact residual. It still adds a nonzero Gram/bias contribution.
    let (original4, _) = r.wrapper("g4-zero-original-four", &body).await;
    let dataset4 = freeze(&r.experiment.owner, "g4-zero-dataset-four");
    Setup {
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

#[tokio::test]
async fn g4_no_action_change_retains_new_member_and_can_reprepare_an_actual_retry() {
    let mut s = zero_residual_setup().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let registration = owner.registration_identity().clone();
    let (input, _, _) = prepared(&s, &mut owner).await;
    let snapshot = input.snapshot().unwrap().clone();
    assert_eq!(input.summary().member_count, 4);
    assert_eq!(input.summary().additional_members_vs_g3, 1);
    let history = owner.history();
    let computed = owner
        .prepare_detached_readout_g4_fit_v1(
            &version,
            id("g4-no-change-four"),
            input,
            &s.r.owner,
            budget(),
            50,
        )
        .await
        .unwrap()
        .compute()
        .await
        .unwrap();
    let candidate = owner
        .complete_detached_readout_g4_fit_v1(&version, computed, &s.r.owner, 50)
        .await
        .unwrap();
    assert!(!candidate.has_action_change());
    assert_eq!(candidate.numerical().training_fit().sample_count, 4);
    let pending = candidate.into_fixed_anchor_state().unwrap();
    assert_eq!(pending.snapshot().unwrap(), &snapshot);
    assert_eq!(owner.history(), history);
    assert_eq!(owner.version().unwrap(), version);
    assert_eq!(s.r.owner.registry().records().len(), 3);
    drop(owner);
    let mut body = serde_json::from_str(s.original4.memory().content.as_str()).unwrap();
    s.r.append_equal_decision("g4-after-retained-fifth", &mut body);
    let (original5, _) = s.r.wrapper("g4-after-retained-five", &body).await;
    let dataset5 = freeze(&s.r.experiment.owner, "g4-after-retained-dataset-five");
    let mut owner = reopen(&s, &registration).await;
    let current = owner.version().unwrap();
    let target = owner
        .ridge_g4_target_v1(&current, &s.r.owner, 50)
        .await
        .unwrap();
    let source5 = grant_g4(&s.r, &original5, &target).await;
    let input5 = owner
        .prepare_ridge_g4_sources_v1(
            &current,
            &target,
            RidgeG4InputOriginV1::Pending(Box::new(pending)),
            &[s.r.batch(&original5, dataset5.clone())],
            &[s.r.batch(&source5, dataset5)],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    let after = input5.snapshot().unwrap().clone();
    assert_eq!(input5.summary().member_count, 5);
    assert_eq!(input5.summary().additional_members_vs_g3, 2);
    assert!(
        snapshot
            .members
            .iter()
            .all(|member| after.members.contains(member))
    );
    assert_ne!(
        snapshot.statistics.snapshot_binding().unwrap(),
        after.statistics.snapshot_binding().unwrap()
    );
    let next = owner
        .prepare_detached_readout_g4_fit_v1(
            &current,
            id("g4-after-retained-retry"),
            input5,
            &s.r.owner,
            budget(),
            50,
        )
        .await
        .unwrap()
        .compute()
        .await
        .unwrap();
    let retried = owner
        .complete_detached_readout_g4_fit_v1(&current, next, &s.r.owner, 50)
        .await
        .unwrap();
    assert!(retried.has_action_change());
    assert_eq!(
        retried.numerical().numeric_snapshot_digest(),
        after.statistics.snapshot_binding().unwrap().0
    );
    assert_eq!(
        retried
            .into_fixed_anchor_state()
            .unwrap()
            .snapshot()
            .unwrap(),
        &after
    );
    assert_eq!(owner.version().unwrap(), current);
    assert_eq!(s.r.owner.registry().records().len(), 3);
}

#[path = "shared_ridge_g4_publication.rs"]
mod publication_v4;
